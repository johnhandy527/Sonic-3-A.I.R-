#!/usr/bin/env python3
"""Race a locally served leaderboard ghost in the native game.

Usage: python3 tests/test_online_ghost_race.py <prepared-source> <executable> <rom>
Requires Xvfb and xdotool. No ROM or game state leaves the private temporary folder.
"""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

REPO = Path(__file__).resolve().parents[1]
GHOST = (REPO / 'staff-ghosts/zone01_aiz1_tails.s3rec').read_bytes()
IDENTITY = hashlib.sha256(GHOST).hexdigest()
BOARD = '/v1/boards/638063872/0/32'


class Handler(BaseHTTPRequestHandler):
    corrupt = False
    downloads = 0

    def do_GET(self):
        if self.path == BOARD:
            body = json.dumps({'runs': [{'id': IDENTITY, 'runner': 'a1b2c3d4', 'frames': 6265}]}).encode()
        elif self.path == BOARD + '/' + IDENTITY:
            type(self).downloads += 1
            body = b'invalid' if type(self).corrupt else GHOST
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def run(source, executable, rom, ghost_limit):
    with tempfile.TemporaryDirectory(prefix='sonic-online-race-') as directory:
        root = Path(directory)
        game = root / 'game'
        game.mkdir(mode=0o700)
        (game / 'data/staff-ghosts').mkdir(parents=True)
        assets = source / 'Oxygen/sonic3air/build/_xcode/data'
        for name in ('enginedata.bin', 'gamedata.bin', 'audiodata.bin'):
            shutil.copyfile(assets / name, game / 'data' / name)
        shutil.copyfile(REPO / 'staff-ghosts/zone01_aiz1_tails.s3rec', game / 'data/staff-ghosts/zone01_aiz1_tails.s3rec')
        (game / 'scripts').symlink_to(source / 'Oxygen/sonic3air/scripts')
        (game / 'sonic3air_linux').symlink_to(executable)
        shutil.copyfile(rom, game / 'Sonic_Knuckles_wSonic3.bin')
        (game / 'config.json').write_text(json.dumps({
            'StartPhase': 2, 'RenderMethod': 'software', 'RomPath': 'Sonic_Knuckles_wSonic3.bin',
            'GameVersion': '26.12.17.0', 'GameSettings': {'Setting::SETTING_TIME_ATTACK_GHOSTS': ghost_limit},
        }))
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        (game / 'data/timeattack-leaderboard.txt').write_text('http://127.0.0.1:' + str(server.server_port))
        ghost = game / 'share/Sonic3AIR/timeattack/zone01_aiz1_tails/online-ghost.s3rec'
        Handler.corrupt = True
        Handler.downloads = 0
        read_fd, write_fd = os.pipe()
        xvfb_log = (root / 'xvfb.log').open('w')
        xvfb = subprocess.Popen(['Xvfb', '-displayfd', str(write_fd), '-screen', '0', '1024x768x24', '-nolisten', 'tcp'], pass_fds=(write_fd,), stdout=subprocess.DEVNULL, stderr=xvfb_log)
        os.close(write_fd)
        display = os.read(read_fd, 32).decode().strip()
        os.close(read_fd)
        if not display:
            raise RuntimeError('Xvfb did not start: ' + (root / 'xvfb.log').read_text())
        env = os.environ.copy()
        for name in ('S3_STAFF_BOT', 'S3_STAFF_REPLAY', 'S3_TEST_RECORD_INPUT', 'S3_INET_HOST', 'S3_GHOST_TRACE'):
            env.pop(name, None)
        env.update(DISPLAY=':' + display, XDG_CONFIG_HOME=str(game / 'config'), XDG_DATA_HOME=str(game / 'share'), SDL_AUDIODRIVER='dummy')
        process = None
        try:
            log = root / 'game.log'
            with log.open('w') as output:
                process = subprocess.Popen([str(game / 'sonic3air_linux')], cwd=game, env=env, stdout=output, stderr=subprocess.STDOUT)

                def wait_for(predicate, description, timeout=30):
                    end = time.monotonic() + timeout
                    while time.monotonic() < end:
                        if process.poll() is not None:
                            raise RuntimeError('Game exited: ' + log.read_text(errors='replace')[-3000:])
                        if predicate(): return
                        time.sleep(0.1)
                    raise RuntimeError('Timed out: ' + description + '\n' + log.read_text(errors='replace')[-3000:])

                def keys(*values):
                    for value in values:
                        subprocess.run(['xdotool', 'key', value], env=env, check=True, stdout=subprocess.DEVNULL)
                        time.sleep(0.3)

                wait_for(lambda: 'Ready to go' in log.read_text(errors='replace'), 'startup', 90)
                time.sleep(1)
                keys('Down', 'Down', 'Return')  # Time Attack
                time.sleep(2)
                keys('Down', 'Down', 'Right', 'Down', 'Down', 'Return')  # Tails -> Online Leaderboard
                time.sleep(2)
                keys('Return')  # Invalid download must not replace or start a race.
                wait_for(lambda: Handler.downloads >= 1, 'invalid download')
                time.sleep(1)
                assert not ghost.exists()
                assert 'Loaded downloaded Time Attack ghost' not in log.read_text(errors='replace')
                Handler.corrupt = False
                keys('Return')
                wait_for(lambda: ghost.exists() and ghost.read_bytes() == GHOST, 'valid ghost download')
                time.sleep(1)
                if ghost_limit == 1:
                    keys('s', 'Return')  # Back to Time Attack, then reopen the leaderboard.
                    time.sleep(2)
                    keys('Down')  # Existing downloaded ghost's race action.
                keys('Return')  # Race Online Ghost.
                wait_for(lambda: 'Loaded downloaded Time Attack ghost' in log.read_text(errors='replace'), 'race loads ghost')
                assert ghost.read_bytes() == GHOST
                assert Handler.downloads == 2
                time.sleep(5)
                subprocess.run(['xdotool', 'keydown', 'w'], env=env, check=True)
                time.sleep(1)
                subprocess.run(['xdotool', 'keyup', 'w'], env=env, check=True)
                wait_for(lambda: log.read_text(errors='replace').count('Loaded downloaded Time Attack ghost') >= 2, 'restart loads ghost')
                print(f'Passed: invalid download rejected; selected ghost raced and restarted with ghost limit {ghost_limit}')
        finally:
            if process and process.poll() is None:
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            xvfb.terminate()
            xvfb.wait(timeout=5)
            xvfb_log.close()
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    source, executable, rom = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    run(source, executable, rom, 0)
    run(source, executable, rom, 1)
