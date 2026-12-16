<!-- coderabbit-ai-generated:v1 -->

# Netlify Time Attack API

This is a standalone Netlify Functions implementation of the iOS game's Time Attack leaderboard protocol. It stores ranked times and their ghost files in a site-scoped Netlify Blobs store. It does not include a ROM.

## Deploy

Create a Netlify site from this repository and set its base directory to `leaderboard/netlify`. Netlify installs the pinned dependency and bundles the function using `netlify.toml`. The `public` directory is deliberately empty. Alternatively, from this directory use the Netlify CLI to link a site and run `netlify deploy --build --prod`.

To add this function to an existing Netlify website, merge its function and dependency into the website's source and preserve its existing build configuration. Do not replace the website's publish directory with this package's empty `public` directory. This API maintains its own Blob data; it does **not** read or update the existing website's leaderboard database. Connecting the website and game to the same records requires changes to that website's source and data layer.

After deployment, check `https://YOUR-SITE/health` returns `{"status":"ok"}`, then check `/v1/boards/638063872/0/32` returns `{"runs":[]}` for a new board. Put the same HTTPS base URL in `timeattack-leaderboard.txt` in each player's Sonic 3 AIR folder in Files. No per-match address entry is needed. Alternatively, set the `SONIC_TIMEATTACK_LEADERBOARD` repository variable before building the IPA. The app reads the URL when opening the board.

## API

- `GET /v1/boards/<build>/<zone>/<category>` returns the 25 fastest entries as `{"runs":[{"id":"…","runner":"…","frames":6265}]}`.
- `GET /v1/boards/<build>/<zone>/<category>/<id>` downloads that entry's exact `.s3rec` bytes.
- `POST /v1/boards/<build>/<zone>/<category>` accepts binary `.s3rec` data with `Content-Type: application/octet-stream` and an `X-Runner-Token` of 32 lowercase hexadecimal characters. It returns `{"listed":true}` or `{"listed":false}`; each runner keeps their best time per board.
- `GET /health` reports that the function is running; it does not check Blob storage.

The service validates the recording's format, build, act, character, default settings, frame count and size. It does not verify gameplay, so rankings are community submissions. Ghosts and times are public; private runner tokens are hashed before storage. Configure rate limits and usage monitoring on the site.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:8471b9a523d7f0190fa33258b3dd9f74962d46c747b8a63603453325578573a3 -->

Each board is stored as one snapshot so ranks and ghost files change together. A full board of 25 maximum-sized recordings can occupy about 31 MB; large boards require more storage, transfer and function execution time. Netlify's strongly consistent conditional writes and bounded, randomized retries protect concurrent updates. A production test of 16 simultaneous submissions succeeded, with all rankings and ghost bytes intact. Netlify Dev's local Blob emulator did lose updates during concurrent writes in testing; do not treat the local emulator as proof of production behavior. Higher loads and maximum-size boards remain unverified.

<!-- /coderabbit-ai-generated:v1 -->

## Local checks

Run `npm ci` and `npm test` in this directory. To exercise Netlify's local runtime:

```sh
npx netlify-cli@27.29.0 dev --offline --no-open --skip-gitignore --port 18888
python3 test/netlify-dev-contract.py http://localhost:18888
```

The second command uses synthetic local data and refuses non-local URLs. Use a fresh Netlify Dev Blob store before rerunning it. Its optional `--concurrent` mode checks concurrent writes and currently exposes the local emulator limitation above.
