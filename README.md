<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:363e52c61b77f8df27898f34ec63c7ab1e2df28d6f7452e0a07034412536c61c -->

# Sonic 3 A.I.R. for iOS

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:4de152fcab4b51a05c9bf4c33abbff75df9bcaeb587283dad1fb4247fa33735c -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:a289f38ebf2f225a56eb224da0a3e2431c7f27c0b1d647829abce27dabb774bb -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:a9b240363c42526a951141c5bb63dd1d4489e6f0dcfc09d71af5c6d6e328b04f -->

This port builds Sonic 3 A.I.R. for arm64 iPhones and iPads. It adds online co-op and two-player Competition races, with rooms listed in the RetroArch lobby. The build applies the [iOS co-op patch](patches/ios-online-coop.patch), [Competition patch](patches/ios-online-competition.patch), and [Join Match patch](patches/ios-join-match.patch) to a pinned [upstream Sonic 3 A.I.R. revision](https://github.com/Eukaryot/sonic3air/tree/e2891d639a31daaee2381102b18c8c9964ef3f10). The IPA does not include a ROM.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

## Install and play

1. Download the **Sonic3AIR-Online-unsigned** artifact from a successful **Build iOS IPA** run in GitHub Actions and extract the IPA.
2. Sign and install the IPA using your iOS sideloading tool. On a Mac you can also configure your development team and bundle identifier in Xcode, then run the iOS target on your connected device.
3. Launch the app once. In **Files → On My iPhone / On My iPad → Sonic 3 AIR**, place your own compatible **Sonic_Knuckles_wSonic3.bin** ROM. Close and reopen the app.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:6f393d3b18a46828735106900872f872385d13545c8b47b019fa859c34e4de85 -->

## Play together

On both devices, use the same IPA and compatible ROM. Disable developer mode and active mods.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:70a2ed76a3eafd6a39d4bfa73615cce7f0ea044b86b1f05b2f79109d479aa80c -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:cc3f8d6b62a5b8e013920acb5e68a470996df3150ee2a7ded177d87071e0f7b4 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:84c7495bda3fe8859e854c416026618dd42f271d2bdd32db7b92759206c599eb -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:b1dfb79767d807a91e13b2d80b535f77e354dc3f953f56b39efccf6e9e7a4377 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:244d1b04bc33360db8642dbd13d9fe9e77e05da452af7a31900c9f6fac8b18c7 -->

- **RetroArch lobby:** Open **Online Co-op** and choose **Find Match** to find a compatible room automatically. If none is available, the game waits for another player for up to one minute. You can also choose **Host public room** or **Join Match** to select a room manually. Use **Refresh** to check for newly listed rooms. This uses UDP hole punching without router port forwarding or address entry. Some networks block direct connections. The Sonic 3 A.I.R. server discovers each UDP address, and the public lobby publishes both players’ IP addresses and ports over unencrypted HTTP. Rooms may remain visible for up to 45 seconds after hosting stops. Pick **Manual connection** for the following options.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->
- **Quick Match:** Enter the same reachable matchmaker address on both devices and tap **Quick Match**. The player who queues first plays Sonic; the other plays Tails.
- **Direct co-op:** One player taps **Host** and shares a reachable IPv4 address. The other enters it and taps **Join**. Direct hosting listens on UDP 28840. On the same Wi-Fi, allow Local Network access when iOS asks.
- Press **B** to cancel while waiting or **Start** to leave during play.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:a0aa91297238d3d06193e5e31391688d72741affe185d94bb9f9c4eeca24c494 -->

### Race online in Competition Mode

1. Both players open **Online Competition** from the main menu. This opens the RetroArch lobby automatically.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:43dc7399a19ee27635cd87e33d6eec2b4a02e6c49c50b258a19211583b6f8069 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c46101fd25b0c9327fe10b46809b6850cf7773cc67eb1d43d983cef955fccec9 -->

2. Both players can tap **Find Match** to pair automatically. To select a room yourself, one player taps **Host public room** and the other taps **Join Match**. Tap **Refresh** to check for new rooms. No address entry, relay, or router port forwarding is required.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->
3. Pick **Grand Prix** or **Match Race**. Each player uses their own controls, and both see the split screen. Press **A** to confirm choices and **Start** to leave.

Competition rooms are separate from co-op rooms. Competition Time Attack is available from the local mode. The public lobby lists each player’s IP address and UDP port. Some networks block direct connections.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:912b42056bd70a76d0f060d02dceffe2a847afb5d0da4649a87b9b62ca3ff073 -->

### Manage mods on iOS

Open **Mods → Import Mod ZIP** to select a Sonic 3 A.I.R. add-on from Files. The manager copies the ZIP into the app’s mods folder and opens the installed list. Enable the add-on there when you’re ready. Existing ZIPs with the same name are kept.

**Manage Installed Mods** opens the list directly. For unpacked add-ons, place the folder containing `mod.json` under **Files → On My iPhone / iPad → Sonic 3 AIR → mods**, then reopen the Mods menu. Disable active mods before joining online play.

### Put a Quick Match queue online

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:d4d9b6e9bae92d8414271648b2a1ebffacb69f4e6aa7f9b8f84d8d0175861cc3 -->

The separate **Quick Match** option under **Manual connection** needs a custom server. Put the included service on a host that can receive public IPv4 traffic on **UDP 28841**, and share its hostname with the players:

<!-- /coderabbit-ai-generated:v1 -->

```bash
python3 matchmaking/matchmaker.py
# Or run in Docker:
docker build -t sonic3air-matchmaker matchmaking
docker run --rm -p 28841:28841/udp sonic3air-matchmaker
```

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e578f1a878547602417723c9bfb1d5c03f9dbb6fc240f17e28a52710f01db8f4 -->

Players may enter `hostname:port` to use a different UDP port. A custom build can preset the address by putting it in `Oxygen/sonic3air/build/_xcode/data/matchmaking-host.txt` before archiving. In GitHub Actions, use the repository variable `SONIC_MATCHMAKER` for the same setting. For Gameye hosting, see the [deployment guide](matchmaking/GAMEYE.md).

<!-- /coderabbit-ai-generated:v1 -->

The service introduces the two peers by exchanging their observed IPv4 addresses and UDP ports. Both games then try to open a direct connection; no gameplay travels through the matchmaker. Restrictive NATs or firewalls can prevent the direct connection. Try a different network or use direct host/join with a reachable endpoint. The matchmaker stores the queue in memory and does not require accounts.

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e3d496ec2f9808569078b3d4ffd9893225650185d7c9cac5b88608819291b704 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:011894e1bf625d3d87111bd7e43f279006be7adfaefc5961e159ed9b273f19d2 -->

## Orientation, controllers, and Time Attack

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:0eebd5f12819dcb7c151cd21950bb6cf23227142f718a4a3e2f5e712b9bd0a8d -->

The iPhone and iPad app supports portrait and landscape. Pair a compatible Bluetooth controller in iOS Settings, then use its directional pad or left stick and buttons in the game. On-screen controls remain available and can be adjusted in the game settings.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:aaffc298a09369848a72c269886c818c08ec3fb74a29863632ceec4d1ad60583 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:16245ae73382448736ea875c4adcabaa5641c634228d88ecf15620179b201da5 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c8446c60bef6cdd01b2311aa7d9449ea0cb9017cb0b99e98d92c1979862548a2 -->

In **Time Attack**, choose an act and character, then select **Replay** and use left or right to choose a saved run or **Staff Replay**. Staff Replays play in red, including compatible Staff Ghosts imported through Files. Press Start to leave playback. Replays use the original build and game settings; use the same mods as the recording. Playback stops if the recorded position goes out of sync. Watching a replay does not save a new time.

<!-- /coderabbit-ai-generated:v1 -->

Choose **Online Leaderboard** to browse community times and download a ghost to race. See the [leaderboard setup guide](leaderboard/README.md) to connect the app to a shared server.


<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:6b4a97c613da6ff6b2df7f0ff12a34200b06dea5a031f5bd68cd5f810dedb387 -->

To **make a Staff Ghost**, finish a Time Attack and choose **Save Staff Ghost** on the results screen. That saves the completed run as the reference for that act and character category, replacing the previous saved Staff Ghost for that selection. You can share the resulting `.s3rec` file from **Files → On My iPhone / iPad → Sonic 3 AIR → staff-ghosts**.

To import a compatible replay, place it in the same folder using the game's replay prefix with the numbered run suffix removed. Examples for Angel Island Act 1:

| Time Attack category | Staff Ghost filename |
| --- | --- |
| Sonic | `zone01_aiz1_sonic.s3rec` |
| Sonic, Max Control | `zone01_aiz1_sonic_max.s3rec` |
| Tails | `zone01_aiz1_tails.s3rec` |
| Knuckles | `zone01_aiz1_knuckles.s3rec` |

Time Attack shows the ghost's target time when a replay matches the selected act and category. <!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:8c1fa27122fb6d78364402d7945dde6b6e21ad5590f4d72527e38a492616fe79 -->

With **Time Attack Ghosts** enabled in Options, one ghost slot is used for the red Staff Ghost.

<!-- /coderabbit-ai-generated:v1 --> The results screen compares your time with its target separately from personal records.

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f9795fa8e9554c78cc502ea57d1192748e165f17c4c2a7a4d2ee28841b3107eb -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:8af51a052bf1345477be64d24b743a5a7c6b49b79aaa6aeb3420d002ed922930 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:7172bd0c9a9fbfb61c4f385ae265f60dc9842d02339bf4fade25a5f48f0e2877 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:27600f18e723a652530a5f363247fa9778efca8f469b8dd582cf97498dabde5c -->

This build includes two prerecorded red Staff Ghosts for Angel Island Act 1: Tails (1:44.42) and Knuckles (1:31.39). Other acts and characters can use recordings you save or import. To bundle more authorized recordings, add the named `.s3rec` files to `staff-ghosts/` before building. A compatible file in the app's Files folder takes precedence.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

## Build the IPA

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:14be501c9745a5a5565549db7e7806166d5f138310133a5cf5ec2b0ae5ad39f9 -->

The [GitHub Actions workflow](.github/workflows/ios-ipa.yml) builds the unsigned IPA on macOS. It includes original audio data and omits the optional remastered soundtrack.

To build locally, use a Mac with Python 3.9+, Xcode, and the iOS SDK:

```bash
scripts/prepare-source.sh
python3 scripts/prepare-ios-data.py .build/sonic3air
scripts/build-ios-ipa.sh .build/sonic3air .build/Sonic3AIR-Online-unsigned.ipa
```

<!-- /coderabbit-ai-generated:v1 -->

For a device smoke test, confirm that a missing ROM displays import instructions, that each player can move and jump independently, and that either device can leave and host again. Make a second connection across separate networks using your VPN to verify the remote route.

See the [upstream project](https://github.com/Eukaryot/sonic3air) for credits and third-party notices. The port is distributed under [GPLv3](LICENSE).

<!-- /coderabbit-ai-generated:v1 -->