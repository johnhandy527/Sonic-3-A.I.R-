<!-- coderabbit-ai-generated:v1 -->

# Host Quick Match on Gameye

Gameye hosts the included Quick Match server in a container. The server pairs compatible players; Gameye does not itself provide the queue. Players exchange addresses and then connect directly, so restrictive NATs can still prevent play. No gameplay relay is included.

A Gameye account, an image registry and a running Gameye session are required. The public queue is not deployed. Keep Gameye API tokens on a trusted backend or in a secret manager, never in the IPA. Long-running sessions incur Gameye charges; check the account's limits and pricing.

## Deploy the queue

1. Build an amd64 image from the repository root and push it to a registry available to your Gameye account:

   ```sh
   docker build --platform linux/amd64 -t YOUR_REGISTRY/sonic3air-matchmaker:VERSION matchmaking
   docker push YOUR_REGISTRY/sonic3air-matchmaker:VERSION
   ```

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:3164575436cfa4f4f8dd7c84fefae707715eb720fb0721605ef701039906a9fd -->

2. In the Gameye Admin Panel, create an application for that image using **host** networking, and configure one **UDP 28841** container port. Enable the intended image tag and select an available location.
3. Start one session using your account's [Session API](https://gameye.com/docs/api-v2/session-management/), with the session environment variable `GAMEYE_NETWORK_MODE=host`. The entrypoint listens on the port supplied in `GAMEYE_PORT_UDP_28841`. Keep the session alive while the queue is in use; `restart: true` can restart it after a container failure.

<!-- /coderabbit-ai-generated:v1 -->
4. From the response, select the host address and the host port mapped to container UDP 28841. Share `host:port` with players. In the app, both players enter that address under **Online Co-op** and select **Quick Match**. A custom build can preset the same address with the `SONIC_MATCHMAKER` GitHub Actions variable.
5. Stop the Gameye session when it is no longer needed. A new session can receive a different address or port, so update the address shared with players. The in-memory queue is lost on restart.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:545a16ded2207ed1e940a2b4dfdb52903441415589231403bb3c0b5beca462f2 -->

The matchmaker must see each player’s original public IP address and UDP port. Some bridge proxies replace the source endpoint, which produces unusable match results; a local Docker bridge test reproduced this. Host networking avoids that local proxy, but verify that the Gameye deployment preserves source endpoints across real networks. The entrypoint also supports bridge mode when `GAMEYE_NETWORK_MODE` is unset, for networks that preserve the source endpoint.

<!-- /coderabbit-ai-generated:v1 -->

Gameye's [container networking guide](https://gameye.com/docs/getting-started/2-docker-file/) describes port assignment, and its [long-lived session guidance](https://gameye.com/docs/faqs/long-lived-sessions/) describes operational limits. The container has been tested locally; a Gameye deployment and iOS device-to-device game have not been tested.
