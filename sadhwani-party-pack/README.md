# Sadhwani Party Pack

A phone-controlled multiplayer party pack with a separate TV presentation, 4-digit room codes, and reconnectable player seats.

## Play
1. Open the site on the TV/laptop, choose a game card, and create a TV room.
2. On each phone, choose the same game, enter the room code and nickname, and join. Pick one of the seven character portraits and confirm to join the lobby. The first player is host. Each portrait is exclusive; taken portraits are dimmed and locked until the host removes the player. Rooms support up to seven players.
3. Once all players have confirmed a character (at least two players), the host chooses Start Game. The TV plays lobby sounds, a three-second countdown, and a kickoff sound. The TV also plays a four-minute, compressed loop of the supplied Latin cafe lounge instrumental, at a low volume with sound-effect ducking. Music and Sound are separate toggles. After refreshing, the browser may require clicking Enable music or Enable sound. Phone sound effects are optional; phones remain music-free.
4. Keep the original browser's local storage to reconnect with the same character. Disconnects don't remove a player from submission or voting requirements. Host duties pass to the earliest joined connected player when the host is offline; that host can explicitly remove a player using the Players button.

Picture This: 10 rounds, automatic 5-second photo reveal slots (with a short image preloading stage), automatic voting completion (or host early close), round winner and +1 point animation, automatic next round after a five-second recap. Tied winners each gain one point. No self-voting.

No Repeats: the host selects 1–10 starting lives in the lobby (default 3); red hearts represent remaining lives and black hearts represent lost lives; case/punctuation-insensitive duplicate checking, 2-second answer reveals, host confirmation and manual correction, then a five-second survival recap before the next round. Eliminated players keep submitting; simultaneous elimination of the last survivors is prevented.

There are over 2,000 distinct prompts in each bank, assembled from curated categories and scenario templates. Regenerate using `python generate_prompts.py`. Some combinations are necessarily more challenging than others.

## Run locally
Python 3.9+; no third-party dependencies. Run `python server.py` inside this directory. Open http://localhost:8080 on a laptop; phones can use the laptop's local network IP.

## Render deployment
Use the repository's `sadhwani-party-pack` folder as the service root, Python runtime, build command `pip install -r requirements.txt`, and start command `python server.py`. The HTTP server binds to Render's PORT. Use a single instance: rooms live in server memory and reset when the service restarts. This small-party app is not intended for large-scale public traffic.
