#!/usr/bin/env python3
"""Watch the actual bundled and overridden Staff Ghosts in the native game.

Usage: python3 tests/test_staff_replay.py <prepared-source> <executable> <rom>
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

REPO = Path(__file__).resolve().parents[1]


def run(source, executable, rom, character, override=False):
    ghost = REPO / f"staff-ghosts/zone01_aiz1_{character}.s3rec"
    data = ghost.read_bytes()
    with tempfile.TemporaryDirectory(prefix="sonic-staff-watch-") as directory:
        root = Path(directory)
        game = root / "game"
        game.mkdir(mode=0o700)
        (game / "data/staff-ghosts").mkdir(parents=True)
        assets = source / "Oxygen/sonic3air/build/_xcode/data"
        for file in ("enginedata.bin", "gamedata.bin", "audiodata.bin"):
            shutil.copyfile(assets / file, game / "data" / file)
        shutil.copyfile(ghost, game / "data/staff-ghosts" / ghost.name)
        (game / "scripts").symlink_to(source / "Oxygen/sonic3air/scripts")
        (game / "sonic3air_linux").symlink_to(executable)
        shutil.copyfile(rom, game / "Sonic_Knuckles_wSonic3.bin")
        (game / "config.json").write_text(json.dumps({"StartPhase": 2, "RenderMethod": "software", "RomPath": "Sonic_Knuckles_wSonic3.bin"}))
        if override:
            corrupted = bytearray(data)
            settings = struct.unpack_from("<H", data, 14)[0]
            frame = 16 + 5 * settings + 7 + 120 * 14 + 2
            struct.pack_into("<I", corrupted, frame, struct.unpack_from("<I", corrupted, frame)[0] + 32)
            custom = game / "share/Sonic3AIR/staff-ghosts" / ghost.name
            custom.parent.mkdir(parents=True)
            custom.write_bytes(corrupted)

        def saved_files():
            path = game / "share/Sonic3AIR"
            return {p.relative_to(path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in path.rglob("*") if p.is_file() and ("timeattack" in p.parts or "staff-ghosts" in p.parts)}

        initial = saved_files()
        read_fd, write_fd = os.pipe()
        server = subprocess.Popen(["Xvfb", "-displayfd", str(write_fd), "-screen", "0", "1024x768x24", "-nolisten", "tcp"], pass_fds=(write_fd,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(write_fd)
        process = None
        try:
            display = os.read(read_fd, 32).decode().strip()
            os.close(read_fd)
            if not display:
                raise RuntimeError("Xvfb failed to start")
            env = os.environ.copy()
            for name in ("S3_STAFF_BOT", "S3_STAFF_REPLAY", "S3_TEST_RECORD_INPUT", "S3_INET_HOST", "S3_GHOST_TRACE"):
                env.pop(name, None)
            env.update(DISPLAY=":" + display, XDG_CONFIG_HOME=str(game / "config"), XDG_DATA_HOME=str(game / "share"), SDL_AUDIODRIVER="dummy")
            log = root / "game.log"
            with log.open("w") as output:
                process = subprocess.Popen([str(game / "sonic3air_linux")], cwd=game, env=env, stdout=output, stderr=subprocess.STDOUT)

                def wait_for(needle, timeout):
                    deadline = time.monotonic() + timeout
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            raise RuntimeError("Game exited: " + log.read_text(errors="replace")[-1500:])
                        if needle in log.read_text(errors="replace"):
                            return
                        time.sleep(0.2)
                    raise RuntimeError("Timed out: " + needle + "\n" + log.read_text(errors="replace")[-1500:])

                def keys(*values):
                    for key in values:
                        subprocess.run(["xdotool", "key", key], env=env, check=True, stdout=subprocess.DEVNULL)
                        time.sleep(0.25)

                wait_for("Ready to go", 60)
                time.sleep(1)
                keys("Down", "Down", "Return")  # Time Attack.
                time.sleep(2)
                keys("Down", "Down", "Right")  # Tails.
                if character == "knuckles":
                    keys("Right")
                keys("Down", "Return")  # The Staff Replay is the only replay.
                wait_for("Time Attack replay stopped: out of sync" if override else "Time Attack replay completed", 150)
                assert saved_files() == initial, "Watching changed the saved recordings"
                print(f"{character} staff replay: {'custom override desync detected' if override else 'completed'}, saved recordings unchanged")
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            server.terminate()
            server.wait(timeout=5)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    source, executable, rom = (Path(x).resolve(strict=True) for x in sys.argv[1:])
    run(source, executable, rom, "tails")
    run(source, executable, rom, "knuckles")
    run(source, executable, rom, "tails", override=True)
