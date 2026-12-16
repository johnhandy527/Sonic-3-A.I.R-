<!-- coderabbit-ai-generated:v1 -->

# Host the leaderboard on Wasmer Edge

This deployment serves the same Time Attack API as the Python service and keeps scores and ghosts in Wasmer's managed PostgreSQL. Use the managed database rather than a SQLite file on an app volume: Wasmer's shared volumes can have multiple writers.

1. Install the [Wasmer CLI](https://docs.wasmer.io/edge/) and sign in with `wasmer login`.
2. From the repository root run:

   ```sh
   cd leaderboard/wasmer
   cp app.yaml.example app.yaml
   ```

3. Set `name` and `owner` in `app.yaml` to your app name and Wasmer namespace. The example requests a PostgreSQL database in `fr-roub1`; provision it on an account with access to [managed databases](https://docs.wasmer.io/edge/learn/databases/).
4. Run `wasmer deploy`. The app creates its tables using the database variables injected by Wasmer. Leave the database credentials in Wasmer; the IPA only needs the public HTTPS URL.
5. Verify `/health` on the reported HTTPS URL returns `{"status":"ok"}`. Put that base URL, without `/health`, in `timeattack-leaderboard.txt` in each player's Sonic 3 AIR folder in Files. Then open or refresh **Time Attack → Online Leaderboard**.

The service requires TLS for database connections. By default it follows Wasmer's guidance for its private database endpoint and requires encryption without checking the certificate chain. If you have a trusted CA file for the database, mount it and set `DB_CA_FILE` to use hostname and certificate verification. Configure public request limits for your deployment. Submitted times are community records; the service checks file format and compatibility but does not verify gameplay.
