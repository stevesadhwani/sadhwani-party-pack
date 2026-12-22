# Sadhwani Party Pack

A phone-controlled multiplayer party pack with a separate TV presentation, 4-digit room codes, and reconnectable player seats.

## Play
1. Open the site on the TV/laptop, select Host Game, then tap a game card to create a TV room.
2. On each phone, select Join Game and enter the room code and nickname. The room code automatically determines the game. Tap one of the nine character portraits to join the lobby immediately, with a whoosh on the TV. The first player is host. Each portrait is exclusive; taken portraits are dimmed and locked until the host removes the player. Rooms support up to nine players.
3. Once all players have chosen a character (at least two players), the host chooses Start Game. The TV plays lobby sounds, a three-second countdown, and a kickoff sound (or Good Answer!'s narrated host intro). The TV also plays a four-minute, compressed loop of the supplied Latin cafe lounge instrumental, at a low volume with sound-effect ducking. Music and Sound are separate toggles. After refreshing, the browser may require clicking Enable music or Enable sound. Phone sound effects are optional; phones remain music-free.
4. When the game ends, the host can choose Run it back to start a new countdown in the same room with the same players, characters and settings. Scores and lives reset, but the prompt deck and audio sequences continue.
5. Keep the original browser's local storage to reconnect with the same character. Disconnects don't remove a player from submission or voting requirements. Host duties pass to the earliest joined connected player when the host is offline; that host can explicitly remove a player using the Players button.

Picture This: the host chooses 1–20 rounds (default 5) in the lobby, automatic 5-second photo reveal slots (with a short image preloading stage), automatic voting completion (or host early close), round winner and +1 point animation, automatic next round after a five-second recap. Only the player with the most votes gains one point; tied leaders each gain one point. No self-voting; players see only other players’ entries on their ballots.

Good Answer!: the same configurable round count (default 5), with written answers of up to 240 characters instead of photos. The TV introduces the game with a transition whoosh, a narrated host and waveform-driven talking sprite, then waits two seconds after narration. Once submissions are in, one of five voting announcements plays in sequence (cycling after the fifth) with another one-second pause; players tap anonymous answer cards to vote directly, without their own answer appearing on their ballot. Player cards turn green when their submission or vote is received; submission indicators reset when voting opens. When voting closes, the TV immediately announces “All votes are in!”, shows “Revealing answers...” for two seconds, and reveals each answer, author and vote count in automatic four-second slots with a whoosh and recoil animation. One second into the reveal, highest-voted answers with at least one vote receive the good-answer sound; zero-vote answers receive the bad-answer sound. Tied leaders each receive the good-answer sound. The highest-voted answer(s) earn one point only after the full reveal, followed by the next round-winner announcement in a repeating sequence of five supplied recordings. The round advances two seconds after the announcement ends (a five-second recap if nobody wins). The overall champion slide plays one of five randomly selected champion recordings on the TV. Timing bars are hidden in Good Answer!. No duplicate-answer penalties.

All games have an individual submission whoosh and bouncing player-card indicator on the TV; both voting games also indicate individual votes. Audio cues are compressed MP3 copies of the provided recordings; a subsecond dispatch lead gives the TV time to schedule the complete audio before each timed stage. Phones remain silent unless their optional Sound control is enabled; the narrated show uses the TV only.

No Repeats: the host selects 1–10 starting lives in the lobby (default 3); red hearts represent remaining lives and black hearts represent lost lives; case/punctuation-insensitive duplicate checking, 2-second answer reveals, host confirmation and manual correction, then a five-second survival recap before the next round. Eliminated players keep submitting; simultaneous elimination of the last survivors is prevented.

The server loads the deterministic prompt banks from `generate_prompts.py`: 2,530 Picture This prompts, 3,022 Good Answer! prompts, and 2,263 No Repeats prompts. Run `python generate_prompts.py` to export all banks to JSON if desired. Some combinations are necessarily more challenging than others.

## Run locally
Python 3.9+; no third-party dependencies. Run `python server.py` inside this directory. Open http://localhost:8080 on a laptop; phones can use the laptop's local network IP.

Run server regression tests with `python -m unittest -v test_game.py` and the frontend rendering/audio-scheduling checks with `node test_cinematic_render.cjs` (Node.js required only for the optional tests).

## Render deployment
Use the repository's `sadhwani-party-pack` folder as the service root, Python runtime, build command `pip install -r requirements.txt`, and start command `python server.py`. The HTTP server binds to Render's PORT. Use a single instance: rooms live in server memory and reset when the service restarts. This small-party app is not intended for large-scale public traffic.
