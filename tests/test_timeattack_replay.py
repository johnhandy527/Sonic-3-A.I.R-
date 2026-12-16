#!/usr/bin/env python3
"""Exercise replay viewing with a user-supplied ROM and a native Linux build.

Usage: python3 tests/test_timeattack_replay.py <prepared-source> <executable> <rom>
Requires Xvfb and xdotool. The ROM stays in a private temporary directory.
"""

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time


def main(source, executable, rom):
    replay = Path(__file__).resolve().parents[1] / "staff-ghosts/zone01_aiz1_tails.s3rec"
    data = replay.read_bytes()
    settings = struct.unpack_from("<H", data, 14)[0]
    offset = 16 + settings * 5
    assert struct.unpack_from("<HBI", data, offset) == (0, 0x20, 6265)
    with tempfile.TemporaryDirectory(prefix="sonic-replay-test-") as directory:
        root = Path(directory)
        game = root / "game"
        game.mkdir(mode=0o700)
        (game / "data").mkdir()
        assets = source / "Oxygen/sonic3air/build/_xcode/data"
        for name in ("enginedata.bin", "gamedata.bin", "audiodata.bin"):
            shutil.copyfile(assets / name, game / "data" / name)
        (game / "scripts").symlink_to(source / "Oxygen/sonic3air/scripts")
        (game / "sonic3air_linux").symlink_to(executable)
        shutil.copyfile(rom, game / "Sonic_Knuckles_wSonic3.bin")
        (game / "config.json").write_text(json.dumps({"StartPhase": 2, "RenderMethod": "software", "RomPath": "Sonic_Knuckles_wSonic3.bin"}))
        record_dir = game / "share/Sonic3AIR/timeattack/zone01_aiz1_tails"
        record_dir.mkdir(parents=True)
        record = record_dir / "zone01_aiz1_tails_00000001.s3rec"
        record.write_bytes(data)
        unranked = record_dir / "zone01_aiz1_tails_00000002.s3rec"
        unranked.write_bytes(data)
        (record_dir / "records.json").write_text(json.dumps({"Records": [{"File": record.name, "Time": "01:44.42"}]}))

        def manifest():
            return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in record_dir.iterdir() if p.is_file()}

        original = manifest()
        read_fd, write_fd = os.pipe()
        server = subprocess.Popen(["Xvfb", "-displayfd", str(write_fd), "-screen", "0", "1024x768x24", "-nolisten", "tcp"], pass_fds=(write_fd,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(write_fd)
        process = None
        try:
            display = os.read(read_fd, 32).decode().strip()
            os.close(read_fd)
            if not display:
                raise RuntimeError("Xvfb did not start")
            env = os.environ.copy()
            for name in ("S3_STAFF_BOT", "S3_STAFF_REPLAY", "S3_TEST_RECORD_INPUT", "S3_INET_HOST", "S3_GHOST_TRACE"):
                env.pop(name, None)
            env.update(DISPLAY=":" + display, XDG_CONFIG_HOME=str(game / "config"), XDG_DATA_HOME=str(game / "share"), SDL_AUDIODRIVER="dummy")
            log = root / "game.log"
            with log.open("w") as output:
                process = subprocess.Popen([str(game / "sonic3air_linux")], cwd=game, env=env, stdout=output, stderr=subprocess.STDOUT)

                def wait_for(text, timeout):
                    deadline = time.monotonic() + timeout
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            raise RuntimeError("Game exited before " + text)
                        if text in log.read_text(errors="replace"):
                            return
                        time.sleep(0.2)
                    raise RuntimeError("Timed out waiting for " + text)

                def keys(*values):
                    for value in values:
                        subprocess.run(["xdotool", "key", value], env=env, check=True, stdout=subprocess.DEVNULL)
                        time.sleep(0.25)

                def select_replay(second=False):
                    keys("Down", "Down", "Down")
                    if second:
                        keys("Right")
                    keys("Return")

                def dismiss_dialog(title):
                    found = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", title], env=env, capture_output=True)
                    if found.returncode == 0:
                        keys("Return")

                wait_for("Ready to go", 60)
                time.sleep(1)
                keys("Down", "Down", "Return")
                time.sleep(2)
                keys("Down", "Down", "Right", "Down", "Return")
                time.sleep(5)
                keys("Return")
                wait_for("Time Attack replay exited", 15)
                assert manifest() == original, "Exit changed saved records"
                time.sleep(1)

                # A well-formed file with a wrong recorded position must stop.
                modified = bytearray(data)
                frame_x = offset + 7 + 120 * 14 + 2
                struct.pack_into("<I", modified, frame_x, struct.unpack_from("<I", modified, frame_x)[0] + 32)
                unranked.write_bytes(modified)
                changed = manifest()
                select_replay(second=True)
                wait_for("Time Attack replay stopped: out of sync", 20)
                assert manifest() == changed, "A failed replay changed saved records"
                dismiss_dialog("Replay stopped")
                time.sleep(1)
                unranked.write_bytes(data)

                select_replay()
                time.sleep(5)
                keys("Left")  # Gameplay input cannot steer a replay.
                wait_for("Time Attack replay completed", 150)
                assert manifest() == original, "Completed playback changed saved records"
                time.sleep(1)

                record.unlink()
                missing = manifest()
                select_replay()
                wait_for("Time Attack replay unavailable or incompatible", 15)
                assert manifest() == missing, "Missing replay changed saved records"
                dismiss_dialog("Replay unavailable")
                print("Time Attack replay: ranked and unranked playback, exit, desync, missing file and record preservation passed")
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
