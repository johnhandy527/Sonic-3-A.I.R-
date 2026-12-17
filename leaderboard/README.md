<!-- coderabbit-ai-generated:v1 -->

# Time Attack online leaderboard

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:86f745034336ab297eea0156ef1372675e97fbb2ae5d2888fbeb8aa6f1ee5417 -->

Choose **Time Attack → Online Leaderboard** after selecting the act and character. The board shows up to 25 community times for that selection. Choose a row to download its ghost, then choose **Race Online Ghost** to start the act. <!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:5064928c1e269fbd79765bddd559ee72c427267c7f6dcc698b1069177eebab08 -->

The blue ghost stays on the device until replaced or removed from the leaderboard menu.

<!-- /coderabbit-ai-generated:v1 --> Racing from the leaderboard displays the online ghost even if recorded ghosts are disabled; normal starts continue to use the configured ghost limit.

<!-- /coderabbit-ai-generated:v1 -->

To submit a run, finish Time Attack using default rules, with mods and developer mode disabled, and choose **Publish Time + Ghost**. This shares the run's time, inputs, and ghost positions. A random token saved on the device identifies its best run on each board. A public runner code derived from that token appears next to the time. The server does not verify gameplay, so the board is for community comparisons. Local records and Staff Ghosts are separate.

## Set up a shared board

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:8b1c8bd3daa2609dd2ca96e6187a5b914f724433febb2dd72e92427eab17f0ee -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:b321fa4b92715e828efdaddbee977f58af900e14d36747a6a67517c246fbfdf2 -->

The IPA has no default server. Use the [Netlify API](netlify/README.md), the [Wasmer Edge deployment](wasmer/README.md), or run the included service on a host with Python 3.10 or newer:

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

```sh
python3 leaderboard/server.py --database /path/to/persistent/time-attack.sqlite3
```

The service listens on localhost:28842. Put it behind an HTTPS reverse proxy with request buffering, a 1 MiB request body limit, rate limits, and timeouts. Forward the `/v1/boards/` routes and the `/health` health check. Keep the SQLite file on persistent storage. One service process owns the database; the pinned build keeps at most 25 ghost files per board. The app does not send your ROM.

Put the same HTTPS base URL in a plain text file named `timeattack-leaderboard.txt` in each player's Sonic 3 AIR folder in Files. Alternatively, set the `SONIC_TIMEATTACK_LEADERBOARD` repository variable before running the iOS build to bundle the URL. The app reads the file when it opens or refreshes the board. No account or address entry is required during play.

Run the service checks with `python3 -m unittest discover -s tests -p test_timeattack_leaderboard.py`.
