<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:363e52c61b77f8df27898f34ec63c7ab1e2df28d6f7452e0a07034412536c61c -->

# Sonic 3 A.I.R. for iOS

This port builds Sonic 3 A.I.R. for arm64 iPhones and iPads and adds direct online co-op for two players. It applies the [iOS patch](patches/ios-online-coop.patch) to a pinned [upstream Sonic 3 A.I.R. revision](https://github.com/Eukaryot/sonic3air/tree/e2891d639a31daaee2381102b18c8c9964ef3f10). The IPA does not include a ROM.

## Install and play

1. Download the **Sonic3AIR-Online-unsigned** artifact from a successful **Build iOS IPA** run in GitHub Actions and extract the IPA.
2. Sign and install the IPA using your iOS sideloading tool. On a Mac you can also configure your development team and bundle identifier in Xcode, then run the iOS target on your connected device.
3. Launch the app once. In **Files → On My iPhone / On My iPad → Sonic 3 AIR**, place your own compatible **Sonic_Knuckles_wSonic3.bin** ROM. Close and reopen the app.

## Play together

- On both devices, launch the same IPA build with the same ROM. Disable developer mode and all active mods.
- The first player selects **Online Co-op → Host** and shares their reachable IPv4 address. They play as Sonic.
- The second player selects **Online Co-op**, enters that address, and taps **Join**. They play as Tails. The game starts both players in Angel Island Act 1 without loading save slots.
- On the same Wi-Fi, allow Local Network access when iOS asks. Across networks, use an existing private VPN or other trusted network route to the host on **UDP 28840**. The game does not supply matchmaking, a relay, or automatic NAT traversal.
- Press **B** to cancel while waiting. Press **Start** during play to leave the session.

## Build the IPA

The [GitHub Actions workflow](.github/workflows/ios-ipa.yml) prepares the source and packs game data on Linux, then archives the app on a macOS runner. The artifact is unsigned. The build includes original audio data and omits the optional remastered soundtrack.

To build locally, run `scripts/prepare-source.sh` on Linux, then follow the workflow's **Build and run the upstream game data packer** step. On a Mac with full Xcode and the iOS SDK, run `scripts/prepare-source.sh` and copy the resulting Linux build's `Oxygen/sonic3air/build/_xcode/data/` contents into the matching source directory on the Mac. Run:

```bash
scripts/build-ios-ipa.sh .build/sonic3air .build/Sonic3AIR-Online-unsigned.ipa
```

For a device smoke test, confirm that a missing ROM displays import instructions, that each player can move and jump independently, and that either device can leave and host again. Make a second connection across separate networks using your VPN to verify the remote route.

See the [upstream project](https://github.com/Eukaryot/sonic3air) for credits and third-party notices. The port is distributed under [GPLv3](LICENSE).

<!-- /coderabbit-ai-generated:v1 -->