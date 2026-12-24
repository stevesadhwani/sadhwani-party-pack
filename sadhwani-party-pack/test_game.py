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
        players = [self.request('join', code=tv['code'], name=f'Player {i}')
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
        s = self.request('state', tv)
        if s['game'] in server.HOST_INTRO_CUES:
            self.assertEqual(s['phase'], 'host_intro')
            cue = server.HOST_INTRO_CUES[s['game']]
            self.assertAlmostEqual(s['stage_duration_ms']/1000, server.AUDIO_LEAD_SECONDS + server.CUE_SECONDS['woosh-big'] + server.CUE_SECONDS[cue] + 2, places=3)
            self.assertEqual(s['prompt'], '')
            self.fast_forward(tv, 'stage_started', server.stage_duration(server.rooms[tv['code']]) + .1)
            s = self.request('state', tv)
        return s

    def reveal_and_judge(self, tv, players, game, identical=False):
        before = self.request('state', tv)
        for i, p in enumerate(players):
            answer = PNG if game == 'picture' else 'A funny answer' if identical else f'Answer {i}'
            s = self.request('submit', p, value=answer)
        self.assertEqual(s['round'], before['round'])
        self.assertEqual(s['prompt'], before['prompt'])
        submissions = [e for e in s['events'] if e['kind']=='submit' and e['prompt_id']==s['prompt_id']]
        self.assertEqual(len(submissions), len(players))
        if game in server.VOTING_GAMES:
            self.assertEqual(s['phase'], 'vote_intro')
            self.assertEqual(s['answers'], {})
            self.assertNotIn('photo_assets',s)
            if game=='picture':self.assertEqual(s['vote_cue'],'picture-this-time2vote')
            self.assertAlmostEqual(s['stage_duration_ms']/1000, server.AUDIO_LEAD_SECONDS + server.CUE_SECONDS[s['vote_cue']] + 1, places=3)
            self.fast_forward(tv, 'stage_started', server.stage_duration(server.rooms[tv['code']]) + .1)
            s = self.request('state', tv)
            self.assertEqual(s['phase'], 'judge')
            self.assertEqual(len(s['answers']), len(players))
            return s
        self.assertEqual(s['phase'], 'reveal')
        self.fast_forward(tv, 'reveal_started', .1)
        s = self.request('state', tv)
        self.assertEqual(len(s['answers']), 1)
        self.assertEqual(s['index'], 0)
        duration = server.reveal_seconds(server.rooms[tv['code']])
        self.assertEqual(duration,4)
        self.assertEqual(s['reveal_interval_ms'],4000)
        self.fast_forward(tv,'reveal_started',duration-.2)
        self.assertEqual(self.request('state',tv)['index'],0)
        self.fast_forward(tv, 'reveal_started', duration + .1)
        s = self.request('state', tv)
        self.assertEqual(s['index'], 1)
        self.assertEqual(len(s['answers']), 1)
        self.fast_forward(tv, 'reveal_started', duration * len(players) + .1)
        s = self.request('state', tv)
        self.assertEqual(s['phase'], 'judge')
        self.assertEqual(len(s['answers']), len(players))
        return s

    def finish_cinematic_voting(self, tv, s, expected_early=False):
        picture=s['game']=='picture'
        self.assertEqual(s['phase'], 'revealing_answers' if picture else 'votes_in')
        self.assertEqual(s['closed_early'], expected_early)
        self.assertEqual(s['answers'], {})
        self.assertAlmostEqual(s['stage_duration_ms']/1000, 2 if picture else server.AUDIO_LEAD_SECONDS + server.CUE_SECONDS['votes-are-in'], places=3)
        self.assertEqual(s['winners'], [])
        old_scores = {k: v['score'] for k, v in s['players'].items()}
        order = s['order'][:]
        stages=[] if picture else [('votes_in','revealing_answers')]
        if picture:self.assertEqual(set(s['photo_assets']),set(order))
        for phase, next_phase in stages+[('revealing_answers', 'answer_reveal' if order else 'results')]:
            self.fast_forward(tv,'stage_started',server.TIMED_ANSWER_STAGES[phase]+.1)
            s=self.request('state',tv)
            self.assertEqual(s['phase'], next_phase)
            if phase=='votes_in':
                self.assertEqual(s['stage_duration_ms'],2000)
        if order:
            for i,k in enumerate(order):
                self.fast_forward(tv,'reveal_started',i*server.ANSWER_REVEAL_SECONDS+.1)
                s=self.request('state',tv)
                self.assertEqual(s['phase'],'answer_reveal')
                self.assertEqual(s['index'],i)
                self.assertEqual(list(s['answers']),[k])
                counts=server.count_votes(server.rooms[tv['code']])
                count=counts[k]
                self.assertEqual(s['revealed_vote_count'],count)
                expected='bad-answer1' if count==0 else 'good-answer' if count==max(counts.values()) else None
                self.assertEqual(s['reveal_reaction'],expected)
                if picture:
                    self.assertEqual(s['photo_reveals'][k],{'votes':count,'reaction':expected})
                    with urlopen(self.base+s['answers'][k],timeout=3) as image:
                        self.assertEqual(image.headers['Content-Type'],'image/png')
                        self.assertEqual(image.read(),base64.b64decode(PNG.split(',')[1]))
                self.assertEqual(s['reveal_reaction_delay_ms'],1000)
                self.assertEqual({k: v['score'] for k,v in s['players'].items()},old_scores)
                self.assertEqual(s['winners'],[])
            self.fast_forward(tv,'reveal_started',len(order)*server.ANSWER_REVEAL_SECONDS+.1)
            s=self.request('state',tv)
        self.assertEqual(s['phase'],'results')
        if picture or s['winners']:
            cue=s['winner_cue']
            self.assertIn(cue,server.PHOTO_ROUND_CUES if picture else server.WINNER_CUES)
            self.assertAlmostEqual(s['results_duration_ms']/1000,server.AUDIO_LEAD_SECONDS+server.CUE_SECONDS[cue]+2,places=3)
            self.fast_forward(tv,'results_started',server.AUDIO_LEAD_SECONDS+server.CUE_SECONDS[cue]+1.5)
            pending=self.request('state',tv)
            self.assertEqual(pending['phase'],'results')
            self.assertEqual(pending['winner_cue'],cue)
        else:
            self.assertNotIn('winner_cue',s)
            self.assertEqual(s['results_duration_ms'],5000)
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
        events=[e for e in s['events'] if e['kind']=='character_join']
        self.assertEqual(len(events),10)
        s=self.request('choose_character',p,character=saved)
        self.assertEqual(len([e for e in s['events'] if e['kind']=='character_join']),10)

    def test_voting_games_unique_leader_then_tie_and_ten_rounds(self):
        self.assertEqual(server.PHOTO_REVEAL_SECONDS, 4)
        self.assertEqual(server.REPEAT_REVEAL_SECONDS, 4)
        self.assertEqual(server.ANSWER_REVEAL_SECONDS, 4)
        for game in ('picture', 'answer'):
            with self.subTest(game=game):
                tv, players = self.room(game, 4)
                self.assertEqual(self.request('state', tv)['total_rounds'], 5)
                self.request('set_rounds', players[0], rounds=10)
                s = self.start(tv, players)
                self.assertEqual(s['total_rounds'], 10)
                self.assertEqual(s['phase'], 'submit')
                self.assertEqual(s['round'], 1)
                old_prompt = s['prompt_id']
                s = self.request('skip', players[0])
                self.assertNotEqual(s['prompt_id'], old_prompt)
                self.assertEqual(s['round'], 1)
                if game == 'answer':
                    self.request('submit', players[0], value='x' * 241, error='Invalid submission')
                ids = self.player_ids(players)
                ballot=self.reveal_and_judge(tv, players, game, identical=game == 'answer')
                if game=='answer':self.assertEqual(ballot['vote_cue'],server.VOTE_CUES[0])
                self.request('vote', players[0], target=ids[0], error='another player')
                self.request('vote', players[0], target=ids[1])
                self.request('vote', players[0], target=ids[2], error='already locked')
                for p in players[1:]:
                    s = self.request('vote', p, target=ids[0])
                s = self.finish_cinematic_voting(tv, s)
                self.assertEqual(s['phase'], 'results')
                self.assertEqual(s['winners'], [ids[0]])
                self.assertEqual(s['winner_cue'],(server.PHOTO_ROUND_CUES if game=='picture' else server.WINNER_CUES)[0])
                self.assertEqual([s['players'][k]['score'] for k in ids], [1, 0, 0, 0])
                self.fast_forward(tv, 'results_started', server.results_duration(server.rooms[tv['code']]) + .1)
                self.assertEqual(self.request('state', tv)['round'], 2)
                ballot=self.reveal_and_judge(tv, players, game)
                if game=='answer':self.assertEqual(ballot['vote_cue'],server.VOTE_CUES[1])
                for p, k in zip(players, (ids[1], ids[0], ids[1], ids[0])):
                    s = self.request('vote', p, target=k)
                s = self.finish_cinematic_voting(tv, s)
                self.assertEqual(set(s['winners']), set(ids[:2]))
                self.assertEqual(s['winner_cue'],(server.PHOTO_ROUND_CUES if game=='picture' else server.WINNER_CUES)[1])
                self.assertEqual([s['players'][k]['score'] for k in ids], [2, 1, 0, 0])
                # Verify each remaining round advances automatically and the game ends at ten.
                for round_no in range(3, 11):
                    self.fast_forward(tv, 'results_started', server.results_duration(server.rooms[tv['code']]) + .1)
                    self.assertEqual(self.request('state', tv)['round'], round_no)
                    ballot=self.reveal_and_judge(tv, players, game)
                    if game=='answer':self.assertEqual(ballot['vote_cue'],server.VOTE_CUES[(round_no-1)%5])
                    for p, k in zip(players, (ids[1], ids[0], ids[0], ids[0])):
                        s = self.request('vote', p, target=k)
                    s = self.finish_cinematic_voting(tv, s)
                    self.assertEqual(s['phase'], 'results')
                    cues=server.PHOTO_ROUND_CUES if game=='picture' else server.WINNER_CUES
                    self.assertEqual(s['winner_cue'],cues[(round_no-1)%len(cues)])
                self.fast_forward(tv, 'results_started', server.results_duration(server.rooms[tv['code']]) + .1)
                s = self.request('state', tv)
                self.assertEqual(s['phase'], 'end')
                self.assertEqual(s['round'], 10)
                self.assertEqual(s['winners'], [ids[0]])
                self.assertEqual(s['players'][ids[0]]['score'], 10)
                if game=='picture':self.assertEqual(s['champion_cue'],'winner-photo')
                if game=='answer':
                    self.assertIn(s['champion_cue'],server.CHAMPION_CUES)
                    self.assertEqual(self.request('state',tv)['champion_cue'],s['champion_cue'])
                    self.assertGreaterEqual(s['champion_elapsed_ms'],0)

    def test_join_uses_room_code_not_game_selection(self):
        for game in ('picture','answer','repeat'):
            tv=self.request('create',game=game)
            player=self.request('join',code=tv['code'],name='Phone player')
            self.assertEqual(self.request('state',player)['game'],game)
            # Cached versions of the old entry screen may still send a game;
            # the actual room, rather than that stale selection, is authoritative.
            other=self.request('join',code=tv['code'],name='Legacy player',game='picture' if game!='picture' else 'repeat')
            self.assertEqual(self.request('state',other)['game'],game)
            self.request('join',code='not-a-room',name='Wrong code',error='Room not found')

    def test_configurable_rounds_permissions_and_length(self):
        for game in ('picture', 'answer'):
            for selected in (1, 5):
                with self.subTest(game=game, rounds=selected):
                    tv, players = self.room(game, 2)
                    self.assertEqual(self.request('state', tv)['total_rounds'], 5)
                    self.request('set_rounds', players[1], rounds=8, error='Only the host')
                    self.request('set_rounds', tv, rounds=8, error='Only the host')
                    for invalid in (0, 21, 2.5, True, '3'):
                        self.request('set_rounds', players[0], rounds=invalid, error='between 1 and 20')
                    self.request('set_rounds', players[0], rounds=20)
                    self.request('set_rounds', players[0], rounds=selected)
                    for client in [tv, *players]:
                        self.assertEqual(self.request('state', client)['total_rounds'], selected)
                    self.start(tv, players)
                    self.request('set_rounds', players[0], rounds=10, error='Only the host')
                    ids = self.player_ids(players)
                    for round_no in range(1, selected+1):
                        s = self.request('state', tv)
                        self.assertEqual(s['round'], round_no)
                        self.assertEqual(s['total_rounds'], selected)
                        self.reveal_and_judge(tv, players, game)
                        self.request('vote', players[0], target=ids[1])
                        s = self.request('vote', players[1], target=ids[0])
                        s = self.finish_cinematic_voting(tv, s)
                        self.fast_forward(tv, 'results_started', server.results_duration(server.rooms[tv['code']]) + .1)
                    s = self.request('state', tv)
                    self.assertEqual(s['phase'], 'end')
                    self.assertEqual(s['round'], selected)
                    self.assertEqual(set(s['winners']), set(ids))
        tv, players = self.room('repeat', 2)
        self.request('set_rounds', players[0], rounds=5, error='Only the host')

    def test_rematch_reuses_seats_settings_and_continues_cue_sequence(self):
        for game in ('picture','answer','repeat'):
            with self.subTest(game=game):
                tv, players=self.room(game,3)
                if game=='repeat':
                    self.request('set_lives',players[0],lives=1)
                else:
                    self.request('set_rounds',players[0],rounds=1)
                initial=self.start(tv,players)
                ids=self.player_ids(players)
                self.request('rematch',players[0],error='after the game ends')
                if game=='repeat':
                    for p,value in zip(players,('Canada','Canada','Mexico')):
                        self.request('submit',p,value=value)
                    self.fast_forward(tv,'reveal_started',3*server.REPEAT_REVEAL_SECONDS+.1)
                    self.request('state',tv)
                    self.request('finish',players[0])
                else:
                    self.reveal_and_judge(tv,players,game)
                    for p,k in zip(players,(ids[1],ids[0],ids[0])):
                        s=self.request('vote',p,target=k)
                    s=self.finish_cinematic_voting(tv,s)
                    self.assertEqual(s['winner_cue'],(server.PHOTO_ROUND_CUES if game=='picture' else server.WINNER_CUES)[0])
                self.fast_forward(tv,'results_started',server.results_duration(server.rooms[tv['code']])+.1)
                s=self.request('state',tv)
                self.assertEqual(s['phase'],'end')
                self.request('rematch',players[1],error='Only the host')
                self.request('rematch',tv,error='Only the host')
                # Capture old identities, room timings and sequence before replay.
                old_players={k:(v['name'],v['character']) for k,v in s['players'].items()}
                self.request('leave',players[2])
                old_prompt=s['prompt']
                original_seq=s['event_seq']
                rematch=self.request('rematch',players[0])
                self.assertEqual(rematch['phase'],'countdown')
                self.assertEqual(rematch['round'],1)
                self.assertEqual(rematch['code'],tv['code'])
                self.assertNotEqual(rematch['match_id'],initial['match_id'])
                self.assertEqual(rematch['host'],ids[0])
                self.assertEqual(rematch['event_seq'],original_seq)
                self.assertEqual(rematch['prompt'],'')
                self.assertEqual(rematch['answers'],{})
                self.assertEqual(rematch['submitted'],[])
                self.assertEqual(rematch['voted'],[])
                self.assertNotIn('champion_cue',rematch)
                self.assertEqual({k:(v['name'],v['character']) for k,v in rematch['players'].items()},old_players)
                self.assertEqual(rematch['total_rounds'],s['total_rounds'])
                self.assertTrue(all(v['score']==0 and v['lives']==s['starting_lives'] for v in rematch['players'].values()))
                self.assertFalse(rematch['players'][ids[2]]['online'])
                self.assertEqual(self.player_ids(players),ids)
                self.fast_forward(tv,'countdown_started',server.COUNTDOWN_SECONDS+.1)
                s=self.request('state',tv)
                if game in server.HOST_INTRO_CUES:
                    self.assertEqual(s['phase'],'host_intro')
                    self.fast_forward(tv,'stage_started',server.stage_duration(server.rooms[tv['code']])+.1)
                    s=self.request('state',tv)
                self.assertEqual(s['phase'],'submit')
                self.assertNotEqual(s['prompt'],old_prompt)
                if game in server.VOTING_GAMES:
                    ballot=self.reveal_and_judge(tv,players,game)
                    self.assertEqual(ballot['vote_cue'],'picture-this-time2vote' if game=='picture' else server.VOTE_CUES[1])
                    for p,k in zip(players,(ids[1],ids[0],ids[0])):
                        s=self.request('vote',p,target=k)
                    s=self.finish_cinematic_voting(tv,s)
                    self.assertEqual(s['winner_cue'],(server.PHOTO_ROUND_CUES if game=='picture' else server.WINNER_CUES)[1])

    def test_good_answer_closes_early_and_emits_single_activity_events(self):
        tv, players = self.room('answer', 3)
        self.start(tv, players)
        ids = self.player_ids(players)
        self.request('submit', players[0], value='First answer')
        self.request('submit', players[0], value='Overwrite', error='already locked')
        self.request('submit', players[1], value='Second answer')
        self.request('submit', players[2], value='Third answer')
        self.fast_forward(tv, 'stage_started', server.stage_duration(server.rooms[tv['code']])+.1)
        s=self.request('state',tv)
        self.request('vote',players[0],target=ids[1])
        self.request('vote',players[0],target=ids[2],error='already locked')
        s=self.request('finish',players[0])
        self.assertEqual(len([e for e in s['events'] if e['kind']=='vote']),1)
        self.assertEqual(len([e for e in s['events'] if e['kind']=='submit']),3)
        self.request('vote',players[2],target=ids[1],error='Action not allowed')
        s=self.finish_cinematic_voting(tv,s,expected_early=True)
        self.assertEqual(s['winners'],[ids[1]])
        self.assertEqual(s['players'][ids[1]]['score'],1)

    def test_good_answer_no_entries_skips_reveals_safely(self):
        tv, players=self.room('answer',2)
        self.start(tv,players)
        self.request('force',players[0])
        self.fast_forward(tv,'stage_started',server.stage_duration(server.rooms[tv['code']])+.1)
        s=self.request('state',tv)
        self.assertEqual(s['phase'],'votes_in')
        s=self.finish_cinematic_voting(tv,s)
        self.assertEqual(s['winners'],[])
        self.assertTrue(all(p['score']==0 for p in s['players'].values()))

    def test_repeat_reveal_reactions_and_timing(self):
        tv, players=self.room('repeat',3)
        self.start(tv,players)
        ids=self.player_ids(players)
        for p,answer in zip(players,('Canada','canada','Mexico')):
            self.request('submit',p,value=answer)
        s=self.request('state',tv)
        self.assertEqual(s['phase'],'reveal')
        order=s['order']
        for i,k in enumerate(order):
            self.fast_forward(tv,'reveal_started',i*4+.1)
            s=self.request('state',tv)
            self.assertEqual(s['phase'],'reveal')
            self.assertEqual(s['index'],i)
            self.assertEqual(list(s['answers']),[k])
            self.assertEqual(s['reveal_interval_ms'],4000)
            self.assertEqual(s['reveal_reaction'],'bad-answer1' if k in ids[:2] else 'good-answer')
            self.assertEqual(s['reveal_reaction_delay_ms'],1000)
            self.assertTrue(all(v['lives']==3 for v in s['players'].values()))
        self.fast_forward(tv,'reveal_started',12.1)
        self.assertEqual(self.request('state',tv)['phase'],'judge')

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

    def test_repeat_recap_audio_sequence_actual_losses_and_rematch(self):
        tv,players=self.room('repeat',3)
        self.request('set_lives',players[0],lives=1)
        self.start(tv,players)
        ids=self.player_ids(players)
        room=server.rooms[tv['code']]
        def recap(values,expected,losses=(),tie=False):
            for p,value in zip(players,values):self.request('submit',p,value=value)
            self.fast_forward(tv,'reveal_started',3*server.REPEAT_REVEAL_SECONDS+.1)
            self.assertEqual(self.request('state',tv)['phase'],'judge')
            s=self.request('finish',players[0])
            self.assertEqual(s['phase'],'results')
            self.assertEqual(s['winner_cue'],expected)
            self.assertEqual(s['life_losses'],list(losses))
            self.assertEqual(s['tie'],tie)
            duration=server.AUDIO_LEAD_SECONDS+server.CUE_SECONDS[expected]+2
            self.assertAlmostEqual(s['results_duration_ms']/1000,max(5,duration),places=3)
            self.fast_forward(tv,'results_started',duration-.25)
            pending=self.request('state',tv)
            self.assertEqual(pending['phase'],'results')
            self.assertEqual(pending['winner_cue'],expected)
            self.fast_forward(tv,'results_started',duration+.1)
            return self.request('state',tv)
        self.assertEqual(recap(('one','two','three'),'survived')['phase'],'submit')
        self.assertEqual(recap(('same','same','same'),'survived2',tie=True)['phase'],'submit')
        # Two players lose their last life: the loss audio plays before the champion.
        self.assertEqual(recap(('same','same','different'),'lost-life1',ids[:2])['phase'],'end')
        self.request('rematch',players[0])
        self.fast_forward(tv,'countdown_started',server.COUNTDOWN_SECONDS+.1)
        self.assertEqual(self.request('state',tv)['phase'],'host_intro')
        self.fast_forward(tv,'stage_started',server.stage_duration(room)+.1)
        self.assertEqual(self.request('state',tv)['phase'],'submit')
        self.assertEqual(recap(('one','two','three'),'survived3')['phase'],'submit')
        self.assertEqual(recap(('one','two','three'),'survived')['phase'],'submit')
        self.assertEqual(recap(('same','same','different'),'lost-life2',ids[:2])['phase'],'end')

    def test_lost_life_cues_rotate_independently_and_wrap(self):
        tv,players=self.room('repeat',3)
        self.request('set_lives',players[0],lives=10)
        self.start(tv,players)
        ids=self.player_ids(players)
        rounds=[('lost-life1',True),('survived',False),
                ('lost-life2',True),('lost-life3',True),('survived2',False),
                ('lost-life4',True),('lost-life5',True),('lost-life1',True)]
        for cue,loss in rounds:
            with self.subTest(cue=cue):
                for p,value in zip(players,('one','one' if loss else 'two','three')):
                    self.request('submit',p,value=value)
                self.fast_forward(tv,'reveal_started',3*server.REPEAT_REVEAL_SECONDS+.1)
                self.assertEqual(self.request('state',tv)['phase'],'judge')
                s=self.request('finish',players[0])
                self.assertEqual(s['phase'],'results')
                self.assertEqual(s['winner_cue'],cue)
                self.assertEqual(s['life_losses'],ids[:2] if loss else [])
                duration=max(server.RESULTS_SECONDS,server.AUDIO_LEAD_SECONDS+server.CUE_SECONDS[cue]+2)
                self.assertAlmostEqual(s['results_duration_ms']/1000,duration,places=3)
                self.fast_forward(tv,'results_started',duration-.25)
                self.assertEqual(self.request('state',tv)['winner_cue'],cue)
                self.fast_forward(tv,'results_started',duration+.1)
                self.assertEqual(self.request('state',tv)['phase'],'submit')

    def test_repeat_champion_clips_cycle_across_rematches(self):
        tv,players=self.room('repeat',3)
        self.request('set_lives',players[0],lives=1)
        self.start(tv,players)
        ids=self.player_ids(players)
        for game_no in range(5):
            if game_no:
                self.request('rematch',players[0])
                self.fast_forward(tv,'countdown_started',server.COUNTDOWN_SECONDS+.1)
                self.assertEqual(self.request('state',tv)['phase'],'host_intro')
                self.fast_forward(tv,'stage_started',server.stage_duration(server.rooms[tv['code']])+.1)
                self.assertEqual(self.request('state',tv)['phase'],'submit')
            for p,value in zip(players,('same','same','different')):
                self.request('submit',p,value=value)
            self.fast_forward(tv,'reveal_started',3*server.REPEAT_REVEAL_SECONDS+.1)
            self.assertEqual(self.request('state',tv)['phase'],'judge')
            recap=self.request('finish',players[0])
            self.assertEqual(recap['phase'],'results')
            self.assertNotIn('champion_cue',recap)
            self.assertEqual(recap['winner_cue'],server.LOSS_CUES[game_no])
            self.fast_forward(tv,'results_started',server.results_duration(server.rooms[tv['code']])+.1)
            champ=self.request('state',tv)
            self.assertEqual(champ['phase'],'end')
            self.assertEqual(champ['winners'],[ids[2]])
            expected=server.REPEAT_CHAMPION_CUES[game_no%4]
            self.assertEqual(champ['champion_cue'],expected)
            self.assertIn('champion_elapsed_ms',champ)
            self.assertEqual(champ['cue_seconds'][expected],server.CUE_SECONDS[expected])
            self.assertEqual(self.request('state',tv)['champion_cue'],expected)
            self.assertEqual(self.request('state',players[0])['champion_cue'],expected)

    def bj_forward(self,tv,seconds):
        with server.lock:
            server.rooms[tv['code']]['blackjack']['stage_started']=time.monotonic()-seconds
        return self.request('state',tv)

    def bj_finish_dealing(self,tv):
        s=self.request('state',tv)
        for _ in range(20):
            if s['phase'] not in ('bj_deal','bj_split','bj_dealer_wait'):return s
            s=self.bj_forward(tv,server.BJ.DEAL_SECONDS+.1)
        self.fail('Dealing did not complete')

    def bj_shoe(self,tv,cards):
        with server.lock:
            server.rooms[tv['code']]['blackjack']['shoe']=list(reversed(cards))

    def test_stale_photo_submission_does_not_leak_into_new_prompt(self):
        tv,players=self.room('picture',2)
        first=self.start(tv,players)
        new=self.request('skip',players[0])
        self.assertNotEqual(first['prompt_id'],new['prompt_id'])
        self.request('submit',players[1],prompt_id=first['prompt_id'],value=PNG,error='prompt has changed')
        self.assertEqual(self.request('state',tv)['submitted'],[])
        accepted=self.request('submit',players[1],prompt_id=new['prompt_id'],value=PNG)
        self.assertEqual(len(accepted['submitted']),1)

    def test_blackjack_all_in_accepts_entire_balance_including_odd_and_small_amounts(self):
        for balance in (1000,1005,5,1):
            with self.subTest(balance=balance):
                tv,players=self.room('blackjack',2)
                started=self.start(tv,players)
                ids=self.player_ids(players)
                with server.lock:
                    room=server.rooms[tv['code']]
                    room['blackjack']['seats'][ids[0]]['chips']=balance
                    server.BJ.start_hand(room)
                    hand=room['blackjack']['hand_id']
                self.assertEqual(self.request('state',players[0])['blackjack']['seats'][ids[0]]['status'],'pending')
                self.request('bj_bet',players[0],amount=balance+1,hand_id=hand,error='valid chip')
                if balance>20:
                    self.request('bj_bet',players[0],amount=11,hand_id=hand,error='valid chip')
                response=self.request('bj_bet',players[0],amount=balance,hand_id=hand)
                seat=response['blackjack']['seats'][ids[0]]
                self.assertEqual(seat['chips'],0)
                self.assertEqual(seat['status'],'ready')
                self.assertEqual(seat['hands'][0]['bet'],balance)
                self.request('bj_bet',players[0],amount=balance,hand_id=hand,error='already locked')

    def test_blackjack_private_seats_split_double_dealer_and_payouts(self):
        tv,players=self.room('blackjack',3)
        self.assertIsNone(self.request('state',tv)['total_rounds'])
        self.request('set_rounds',players[1],rounds=1,error='Only the host')
        self.request('set_rounds',players[0],rounds=1,error='round-based game')
        s=self.start(tv,players);self.assertEqual(s['phase'],'bj_bet')
        ids=self.player_ids(players);b=s['blackjack'];hid=b['hand_id']
        self.assertEqual(set(b['seats']),set(ids))
        self.assertNotIn('shoe',b)
        self.assertEqual(set(self.request('state',players[1])['blackjack']['seats']),{ids[1]})
        self.bj_shoe(tv,['8S','AS','9D','6C','8H','KS','7D','10C','3D','2C','KC','QH','5C'])
        self.request('bj_bet',tv,amount=50,hand_id=hid,error='Players place')
        for invalid in (-10,11,1001,True,5,'50'):
            self.request('bj_bet',players[0],amount=invalid,hand_id=hid,error='valid chip')
        self.request('bj_bet',players[0],amount=50,hand_id='old',error='ended')
        self.request('bj_bet',players[0],amount=50,hand_id=hid)
        self.request('bj_bet',players[0],amount=50,hand_id=hid,error='already locked')
        self.request('bj_bet',players[1],amount=50,hand_id=hid)
        self.request('bj_bet',players[2],amount=50,hand_id=hid)
        s=self.request('state',tv);b=s['blackjack'];self.assertEqual(s['phase'],'bj_deal')
        self.assertEqual(b['dealer'],[])
        self.assertEqual(b['seats'][ids[0]]['hands'][0]['cards'],['8S'])
        self.assertEqual(b['seats'][ids[0]]['chips'],950)
        s=self.bj_forward(tv,server.BJ.DEAL_SECONDS+.1)
        self.assertEqual(s['blackjack']['seats'][ids[1]]['hands'][0]['cards'],['AS'])
        self.assertEqual(sum(e['kind']=='bj_card' for e in s['events']),2)
        s=self.bj_finish_dealing(tv);b=s['blackjack'];self.assertEqual(s['phase'],'bj_play')
        self.assertEqual(b['dealer'],['6C',None])
        self.assertEqual(b['seats'][ids[0]]['hands'][0]['cards'],['8S','8H'])
        self.assertEqual(b['seats'][ids[1]]['hands'][0]['status'],'blackjack')
        self.assertEqual(b['turn'],ids[0])
        self.request('bj_move',players[1],move='hit',hand_id=hid,version=b['version'],error='not available')
        self.request('bj_move',tv,move='stand',hand_id=hid,version=b['version'],error='Players control')
        a=self.request('state',players[0])['blackjack'];self.assertEqual(set(a['moves']),{'hit','stand','double','split'})
        version=a['version']
        s=self.request('bj_move',players[0],move='split',hand_id=hid,version=version)
        self.assertEqual(s['phase'],'bj_split')
        s=self.bj_finish_dealing(tv);s=self.request('state',players[0]);a=s['blackjack'];seat=a['seats'][ids[0]]
        self.assertEqual([h['cards'] for h in seat['hands']],[['8S','3D'],['8H','2C']])
        self.assertEqual(seat['chips'],900)
        self.request('bj_move',players[0],move='hit',hand_id=hid,version=version,error='table has changed')
        self.assertNotIn('split',a['moves'])
        self.request('leave',players[0]);a=self.request('state',players[0])['blackjack']
        self.assertEqual(a['turn'],ids[0])
        s=self.request('bj_move',players[0],move='double',hand_id=hid,version=a['version'])
        a=s['blackjack'];seat=a['seats'][ids[0]]
        self.assertEqual(seat['hands'][0]['total'],21);self.assertEqual(seat['hands'][0]['bet'],100)
        self.assertEqual(a['turn_hand'],1);self.assertEqual(seat['chips'],850)
        s=self.request('bj_move',players[0],move='hit',hand_id=hid,version=a['version'])
        a=s['blackjack'];self.assertEqual(a['seats'][ids[0]]['hands'][1]['total'],20)
        s=self.request('bj_move',players[0],move='stand',hand_id=hid,version=a['version'])
        self.assertEqual(s['blackjack']['turn'],ids[2])
        s=self.request('state',players[2]);self.assertEqual(set(s['blackjack']['seats']),{ids[2]})
        self.request('bj_move',players[2],move='stand',hand_id=hid,version=s['blackjack']['version'])
        s=self.bj_finish_dealing(tv);self.assertEqual(s['phase'],'bj_dealer');self.assertEqual(s['blackjack']['dealer'],['6C','10C'])
        s=self.bj_forward(tv,server.BJ.DEALER_SECONDS+.1)
        self.assertEqual(s['blackjack']['dealer'],['6C','10C','5C'])
        s=self.bj_forward(tv,server.BJ.DEALER_SECONDS+.1);self.assertEqual(s['phase'],'bj_results')
        seats=s['blackjack']['seats']
        self.assertEqual([seats[k]['chips'] for k in ids],[950,1075,950])
        self.assertEqual([h['outcome'] for h in seats[ids[0]]['hands']],['Push','Loss'])
        self.assertEqual(seats[ids[1]]['hands'][0]['outcome'],'Blackjack')
        self.assertEqual(self.request('state',tv)['blackjack']['seats'][ids[1]]['chips'],1075,'Payout must occur only once')
        self.assertEqual(sum(e['kind']=='bj_win' for e in s['events']),1)
        s=self.bj_forward(tv,server.BJ.RESULT_SECONDS+.1);self.assertEqual(s['phase'],'bj_bet')
        self.assertEqual(s['round'],2)
        self.assertEqual([s['blackjack']['seats'][k]['chips'] for k in ids],[950,1075,950])
        self.assertNotEqual(s['blackjack']['hand_id'],hid)
        # Explicitly leaving removes a seat; a temporary disconnect does not.
        self.request('bj_quit',players[0]);s=self.request('state',tv)
        self.assertNotIn(ids[0],s['players']);self.assertNotIn(ids[0],s['blackjack']['seats'])
        self.assertIn(s['host'],ids[1:])

    def test_blackjack_five_seats_early_deal_kick_and_dealer_natural(self):
        tv,players=self.room('blackjack',5)
        self.request('join',code=tv['code'],name='Sixth',error='Room is full (5 players maximum)')
        s=self.start(tv,players);ids=self.player_ids(players);hid=s['blackjack']['hand_id']
        self.request('bj_deal',players[0],hand_id=hid,error='At least one')
        self.bj_shoe(tv,['AS','10D','AH','KS','9D','KC'])
        self.request('bj_bet',players[0],amount=50,hand_id=hid)
        self.request('bj_bet',players[1],amount=50,hand_id=hid)
        self.request('bj_deal',players[1],hand_id=hid,error='Only the host')
        self.request('bj_deal',players[0],hand_id=hid)
        s=self.request('state',tv);self.assertEqual(s['phase'],'bj_deal')
        self.assertEqual(s['max_players'],5)
        self.assertEqual(len(s['blackjack']['seats']),5)
        self.assertTrue(all(s['blackjack']['seats'][k]['status']=='sitting' for k in ids[2:]))
        s=self.bj_finish_dealing(tv);self.assertEqual(s['phase'],'bj_dealer')
        self.assertEqual(s['blackjack']['dealer'],['AH','KC'])
        s=self.bj_forward(tv,server.BJ.DEALER_SECONDS+.1);self.assertEqual(s['phase'],'bj_results')
        self.assertEqual(s['blackjack']['seats'][ids[0]]['chips'],1000)
        self.assertEqual(s['blackjack']['seats'][ids[1]]['chips'],950)
        self.assertEqual(s['blackjack']['seats'][ids[0]]['hands'][0]['outcome'],'Push')
        s=self.bj_forward(tv,server.BJ.RESULT_SECONDS+.1);self.assertEqual(s['phase'],'bj_bet');self.assertEqual(s['round'],2)
        self.assertNotEqual(s['blackjack']['hand_id'],hid)
        self.request('kick',players[0],target=ids[4])
        self.assertNotIn(ids[4],self.request('state',tv)['blackjack']['seats'])
        self.request('state',players[4],error='removed')
        hid=s['blackjack']['hand_id']
        for pl in players[:4]:self.request('bj_bet',pl,amount=0,hand_id=hid)
        self.assertEqual(self.request('state',tv)['phase'],'bj_results')
        self.assertEqual(self.bj_forward(tv,server.BJ.RESULT_SECONDS+.1)['phase'],'bj_bet')

    def test_blackjack_solo_split_aces_soft_17(self):
        tv,players=self.room('blackjack',1)
        s=self.start(tv,players);self.assertEqual(s['phase'],'bj_bet')
        hid=s['blackjack']['hand_id'];pid=self.player_ids(players)[0]
        self.bj_shoe(tv,['AS','AH','AD','6D','KS','9C'])
        self.request('bj_bet',players[0],amount=50,hand_id=hid)
        s=self.bj_finish_dealing(tv)
        self.assertEqual(s['phase'],'bj_play')
        s=self.request('bj_move',players[0],move='split',hand_id=hid,version=s['blackjack']['version'])
        self.assertEqual(s['phase'],'bj_split')
        s=self.bj_finish_dealing(tv);self.assertEqual(s['phase'],'bj_dealer')
        s=self.bj_forward(tv,server.BJ.DEALER_SECONDS+.1)
        self.assertEqual(s['phase'],'bj_results')
        self.assertEqual(s['blackjack']['dealer'],['AH','6D'])
        self.assertEqual([h['outcome'] for h in s['blackjack']['seats'][pid]['hands']],['Win','Win'])
        self.assertEqual(s['blackjack']['seats'][pid]['chips'],1100,'Split 21 is a normal win, not a natural')
        self.assertEqual(server.BJ.hand_value(['AS','AH','9C']),(21,True))
        self.assertEqual(server.BJ.hand_value(['AS','AH','KC']),(12,False))

    def test_blackjack_timeout_bust_immediate_and_continuous(self):
        tv,players=self.room('blackjack',2)
        s=self.start(tv,players);ids=self.player_ids(players);hid=s['blackjack']['hand_id']
        self.assertEqual(server.BJ.BET_SECONDS,15)
        self.assertGreater(s['blackjack']['next_in_ms'],14000)
        self.assertLessEqual(s['blackjack']['next_in_ms'],15000)
        self.bj_shoe(tv,['10S','8D','9H','9C','KS'])
        self.request('bj_bet',players[0],amount=50,hand_id=hid)
        before_timeout=self.bj_forward(tv,12)
        self.assertEqual(before_timeout['phase'],'bj_bet')
        self.assertEqual(before_timeout['blackjack']['seats'][ids[1]]['status'],'pending')
        s=self.bj_forward(tv,server.BJ.BET_SECONDS+.1)
        self.assertEqual(s['phase'],'bj_deal')
        self.assertEqual(s['blackjack']['seats'][ids[1]]['status'],'sitting')
        s=self.bj_finish_dealing(tv)
        s=self.request('bj_move',players[0],move='hit',hand_id=hid,version=s['blackjack']['version'])
        seat=s['blackjack']['seats'][ids[0]]
        self.assertEqual(seat['hands'][0]['outcome'],'Bust')
        self.assertEqual(seat['hands'][0]['net'],-50)
        self.assertEqual(seat['chips'],950)
        self.assertEqual(s['phase'],'bj_dealer_wait')
        self.assertEqual(s['blackjack']['dealer'],['8D',None])
        s=self.bj_finish_dealing(tv)
        self.assertEqual(s['blackjack']['dealer'],['8D','9C'])
        self.assertEqual(sum(e['kind']=='bj_card' for e in s['events']),6)
        s=self.bj_forward(tv,server.BJ.DEALER_SECONDS+.1)
        self.assertEqual(s['blackjack']['seats'][ids[0]]['chips'],950)
        self.assertEqual(s['blackjack']['seats'][ids[0]]['hands'][0]['outcome'],'Bust')
        s=self.bj_forward(tv,server.BJ.RESULT_SECONDS+.1)
        self.assertEqual(s['round'],2)
        self.assertEqual(s['blackjack']['seats'][ids[1]]['status'],'pending')
        # Even a hand where everyone misses the timer loops into another hand.
        s=self.bj_forward(tv,server.BJ.BET_SECONDS+.1)
        self.assertEqual(s['phase'],'bj_results')
        s=self.bj_forward(tv,server.BJ.RESULT_SECONDS+.1)
        self.assertEqual(s['phase'],'bj_bet')
        self.request('bj_quit',players[0]);self.request('bj_quit',players[1])
        self.assertEqual(self.request('state',tv)['phase'],'end')

    def test_assets_and_prompts(self):
        for game in ('picture', 'answer', 'repeat'):
            self.assertGreaterEqual(len(set(server.BANK[game])), 2000)
        for path in ['/art/answer.webp','/art/answer-host.webp','/art/picture-host.webp','/art/repeat-host.webp','/art/party-night.webp','/art/blackjack.webp','/art/blackjack-tv-curve.webp','/art/blackjack-mobile.webp'] + list(server.CHARACTER_ART):
            with urlopen(self.base + path, timeout=3) as r:
                self.assertEqual(r.headers['Content-Type'], 'image/webp')
                self.assertGreater(len(r.read()), 1000)
        for reaction in ('good-answer','bad-answer1'):
            self.assertLess(server.REVEAL_REACTION_DELAY_SECONDS+server.CUE_SECONDS[reaction],server.ANSWER_REVEAL_SECONDS)
        for path in server.AUDIO_CUES:
            with urlopen(self.base+path,timeout=3) as r:
                self.assertEqual(r.headers['Content-Type'],'audio/mpeg')
                self.assertGreater(len(r.read()),1000)
        # Verify the complete casino track is separately available to the TV,
        # including HTTP range support for seeking/looping in the browser.
        for path, data in (('/audio/background.mp3',server.MUSIC_BYTES),
                           ('/audio/casino-background.mp3',server.CASINO_MUSIC_BYTES)):
            self.assertGreater(len(data),1_000_000)
            with urlopen(Request(self.base+path,method='HEAD'),timeout=3) as r:
                self.assertEqual(r.headers['Content-Type'],'audio/mpeg')
                self.assertEqual(int(r.headers['Content-Length']),len(data))
                self.assertEqual(r.headers['Accept-Ranges'],'bytes')
            with urlopen(Request(self.base+path,headers={'Range':'bytes=0-1023'}),timeout=3) as r:
                self.assertEqual(r.status,206)
                self.assertEqual(r.read(),data[:1024])
        self.assertNotEqual(server.MUSIC_BYTES,server.CASINO_MUSIC_BYTES)


if __name__ == '__main__':
    unittest.main()
