"""Regression tests for the party-game server; standard library only."""
import base64
import concurrent.futures
import json
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server

PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a5F0AAAAASUVORK5CYII='


class QuietHandler(server.Handler):
    def log_message(self, *args):
        pass


class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
        cls.base = f'http://127.0.0.1:{cls.httpd.server_port}'
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        with server.lock:
            server.rooms.clear()

    def request(self, action, session=None, error=None, **data):
        payload = {**(session or {}), **data}
        req = Request(self.base + '/api/' + action,
                      data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
        try:
            with urlopen(req, timeout=3) as r:
                result = json.load(r)
        except HTTPError as e:
            result = json.load(e)
            self.assertIsNotNone(error, result)
            self.assertIn(error, result['error'])
            return result
        self.assertIsNone(error, result)
        return result

    def room(self, game, count):
        tv = self.request('create', game=game)
        players = [self.request('join', code=tv['code'], game=game, name=f'Player {i}')
                   for i in range(count)]
        return tv, players

    def ready(self, players):
        for p, char in zip(players, server.CHARACTERS):
            self.request('choose_character', p, character=char)

    def fast_forward(self, tv, field, seconds):
        # Move the server's real phase clock instead of changing production intervals.
        with server.lock:
            room = server.rooms[tv['code']]
            room[field] = time.monotonic() - seconds

    def start(self, tv, players):
        self.ready(players)
        self.request('start', players[0])
        self.fast_forward(tv, 'countdown_started', server.COUNTDOWN_SECONDS + .1)
        return self.request('state', tv)

    def reveal_and_judge(self, tv, players, game, identical=False):
        before = self.request('state', tv)
        for i, p in enumerate(players):
            answer = PNG if game == 'picture' else 'A funny answer' if identical else f'Answer {i}'
            s = self.request('submit', p, value=answer)
        self.assertEqual(s['phase'], 'reveal')
        self.assertEqual(s['round'], before['round'])
        self.assertEqual(s['prompt'], before['prompt'])
        self.fast_forward(tv, 'reveal_started', .1)
        s = self.request('state', tv)
        self.assertEqual(len(s['answers']), 1)
        self.assertEqual(s['index'], 0)
        duration = server.reveal_seconds(server.rooms[tv['code']])
        self.fast_forward(tv, 'reveal_started', duration + .1)
        s = self.request('state', tv)
        self.assertEqual(s['index'], 1)
        self.assertEqual(len(s['answers']), 1)
        self.fast_forward(tv, 'reveal_started', duration * len(players) + .1)
        s = self.request('state', tv)
        self.assertEqual(s['phase'], 'judge')
        self.assertEqual(len(s['answers']), len(players))
        return s

    def player_ids(self, players):
        return [self.request('state', p)['me'] for p in players]

    def test_nine_character_seats_and_reconnect(self):
        tv, players = self.room('answer', 9)
        self.request('join', code=tv['code'], game='answer', name='Tenth', error='9 players')
        self.request('start', players[0], error='Everyone must choose')
        with concurrent.futures.ThreadPoolExecutor() as ex:
            def claim(p):
                try:
                    return self.request('choose_character', p, character='bette')
                except AssertionError:
                    return None
            results = list(ex.map(claim, players[:2]))
        self.assertEqual(sum(x is not None for x in results), 1)
        winner = next(i for i, v in enumerate(results) if v is not None)
        loser = 1 - winner
        self.request('choose_character', players[loser], character='mole')
        for p, char in zip(players[2:], server.CHARACTERS[:7]):
            self.request('choose_character', p, character=char)
        s = self.request('leave', players[8])
        saved = s['players'][s['me']]['character']
        s = self.request('state', players[8])
        self.assertEqual(s['players'][s['me']]['character'], saved)
        target = s['me']
        self.request('kick', players[0], target=target)
        p = self.request('join', code=tv['code'], game='answer', name='Replacement')
        s = self.request('choose_character', p, character=saved)
        self.assertEqual(len({v['character'] for v in s['players'].values()}), 9)

    def test_voting_games_unique_leader_then_tie_and_ten_rounds(self):
        self.assertEqual(server.PHOTO_REVEAL_SECONDS, 5)
        self.assertEqual(server.ANSWER_REVEAL_SECONDS, 5)
        for game in ('picture', 'answer'):
            with self.subTest(game=game):
                tv, players = self.room(game, 4)
                s = self.start(tv, players)
                self.assertEqual(s['phase'], 'submit')
                self.assertEqual(s['round'], 1)
                old_prompt = s['prompt_id']
                s = self.request('skip', players[0])
                self.assertNotEqual(s['prompt_id'], old_prompt)
                self.assertEqual(s['round'], 1)
                if game == 'answer':
                    self.request('submit', players[0], value='x' * 241, error='Invalid submission')
                ids = self.player_ids(players)
                self.reveal_and_judge(tv, players, game, identical=game == 'answer')
                self.request('vote', players[0], target=ids[0], error='another player')
                self.request('vote', players[0], target=ids[1])
                self.request('vote', players[0], target=ids[2], error='already locked')
                for p in players[1:]:
                    s = self.request('vote', p, target=ids[0])
                self.assertEqual(s['phase'], 'results')
                self.assertEqual(s['winners'], [ids[0]])
                self.assertEqual([s['players'][k]['score'] for k in ids], [1, 0, 0, 0])
                self.fast_forward(tv, 'results_started', server.RESULTS_SECONDS + .1)
                self.assertEqual(self.request('state', tv)['round'], 2)
                self.reveal_and_judge(tv, players, game)
                for p, k in zip(players, (ids[1], ids[0], ids[1], ids[0])):
                    s = self.request('vote', p, target=k)
                self.assertEqual(set(s['winners']), set(ids[:2]))
                self.assertEqual([s['players'][k]['score'] for k in ids], [2, 1, 0, 0])
                # Verify each remaining round advances automatically and the game ends at ten.
                for round_no in range(3, 11):
                    self.fast_forward(tv, 'results_started', server.RESULTS_SECONDS + .1)
                    self.assertEqual(self.request('state', tv)['round'], round_no)
                    self.reveal_and_judge(tv, players, game)
                    for p, k in zip(players, (ids[1], ids[0], ids[0], ids[0])):
                        s = self.request('vote', p, target=k)
                    self.assertEqual(s['phase'], 'results')
                self.fast_forward(tv, 'results_started', server.RESULTS_SECONDS + .1)
                s = self.request('state', tv)
                self.assertEqual(s['phase'], 'end')
                self.assertEqual(s['round'], 10)
                self.assertEqual(s['winners'], [ids[0]])
                self.assertEqual(s['players'][ids[0]]['score'], 10)

    def test_no_repeats_remains_a_survival_game(self):
        tv, players = self.room('repeat', 3)
        self.start(tv, players)
        ids = self.player_ids(players)
        for p, ans in zip(players, ('Canada', 'canada', 'Mexico')):
            self.request('submit', p, value=ans)
        self.fast_forward(tv, 'reveal_started', 3 * server.REPEAT_REVEAL_SECONDS + .1)
        s = self.request('state', tv)
        self.assertEqual(s['phase'], 'judge')
        self.assertEqual(set(s['marked']), set(ids[:2]))
        s = self.request('finish', players[0])
        self.assertEqual([s['players'][k]['lives'] for k in ids], [2, 2, 3])
        self.assertEqual([s['players'][k]['score'] for k in ids], [0, 0, 0])

    def test_assets_and_prompts(self):
        for game in ('picture', 'answer', 'repeat'):
            self.assertGreaterEqual(len(set(server.BANK[game])), 2000)
        for path in ['/art/answer.webp'] + list(server.CHARACTER_ART):
            with urlopen(self.base + path, timeout=3) as r:
                self.assertEqual(r.headers['Content-Type'], 'image/webp')
                self.assertGreater(len(r.read()), 1000)


if __name__ == '__main__':
    unittest.main()
