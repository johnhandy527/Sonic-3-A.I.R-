#!/usr/bin/env python3
"""Exercise two ROM-free iOS simulator probes against an isolated localhost lobby.

Run on macOS with Xcode and an installed iOS simulator runtime:
    python3 -B tests/test_ios_simulator_match.py <prepared-source>
This checks the real C++ lobby helpers plus iOS HTTP and UDP sockets. The game UI,
physical device behavior and traversal between networks are outside this test.
"""
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
import json
import platform
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


class Lobby(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        if self.path != '/add':
            self.send_error(404)
            return
        fields = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode(), keep_blank_values=True).items()}
        fields.update(ip='203.0.113.9', port=int(fields['port']), player_count=1, host_method=0, has_password=False)
        with self.server.lock:
            self.server.rooms[fields['username']] = {'fields': fields}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'status=OK\nid=1\n')

    def do_GET(self):
        if self.path != '/list/':
            self.send_error(404)
            return
        with self.server.lock:
            body = json.dumps(list(self.server.rooms.values())).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main(source):
    print('Listing installed iOS runtimes', flush=True)
    runtime_data = json.loads(run('xcrun', 'simctl', 'list', 'runtimes', '-j', capture_output=True, timeout=180).stdout)
    runtimes = [r for r in runtime_data['runtimes'] if r.get('isAvailable') and r['name'].startswith('iOS ')]
    if not runtimes:
        raise RuntimeError('No iOS simulator runtime is installed')
    # Prefer the iOS 18 runtime supported by iPhone 16; newer runtimes are a fallback.
    ios18 = [r for r in runtimes if r['version'].split('.')[0] == '18']
    runtime = max(ios18 or runtimes, key=lambda r: tuple(map(int, r['version'].split('.'))))
    type_data = json.loads(run('xcrun', 'simctl', 'list', 'devicetypes', '-j', capture_output=True, timeout=90).stdout)
    types = [t for t in type_data['devicetypes'] if t['name'] == 'iPhone 16']
    if not types:
        raise RuntimeError('iPhone 16 simulator device type is unavailable')

    devices = []
    server = None
    thread = None
    try:
        print('Using iOS simulator runtime ' + runtime['name'], flush=True)
        with tempfile.TemporaryDirectory(prefix='sonic-ios-sim-match-') as directory:
            binary = str(Path(directory) / 'match-probe')
            sdk = run('xcrun', '--sdk', 'iphonesimulator', '--show-sdk-path', capture_output=True, timeout=45).stdout.strip()
            arch = platform.machine()
            if arch not in ('x86_64', 'arm64'):
                raise RuntimeError('Unsupported simulator host architecture: ' + arch)
            jsoncpp = source / 'librmx/source/rmxbase/_jsoncpp'
            run('xcrun', '--sdk', 'iphonesimulator', 'clang++', '-std=c++17', '-fobjc-arc',
                '-target', arch + '-apple-ios15.0-simulator', '-isysroot', sdk, '-framework', 'Foundation',
                '-I' + str(jsoncpp), '-I' + str(source / 'librmx/source'),
                '-I' + str(source / 'Oxygen/sonic3air/source'),
                '-I' + str(source / 'Oxygen/sonic3air/build/_xcode/sonic3air_iosApp'),
                str(ROOT / 'tests/ios_simulator_match_probe.mm'),
                *(str(jsoncpp / f'json_{name}.cpp') for name in ('reader', 'value', 'writer')), '-o', binary, timeout=120)
            print('Simulator probe compiled', flush=True)
            # Create both devices before booting: creating another while the first
            # is busy starting services can stall on a shared hosted runner.
            for index in range(2):
                udid = run('xcrun', 'simctl', 'create', f'SonicMatchTest-{index}', types[0]['identifier'], runtime['identifier'], capture_output=True, timeout=180).stdout.strip()
                devices.append(udid)
            def boot(index):
                udid = devices[index]
                print(f'Booting simulator {index + 1}', flush=True)
                run('xcrun', 'simctl', 'boot', udid, timeout=120)
                run('xcrun', 'simctl', 'bootstatus', udid, '-b', timeout=360)
                print(f'Simulator {index + 1} ready', flush=True)
            boot(0)
            server = ThreadingHTTPServer(('127.0.0.1', 0), Lobby)
            server.rooms = {}
            server.lock = threading.Lock()
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f'http://127.0.0.1:{server.server_port}'
            names = ('AIRiOS-Q-11111111-11111111', 'AIRiOS-Q-22222222-22222222')
            def check_pair(targets, label):
                for mode in ('coop', 'competition'):
                    with server.lock:
                        server.rooms.clear()
                    def invoke(index):
                        result = subprocess.run(['xcrun', 'simctl', 'spawn', targets[index], binary, base, mode, names[index]], capture_output=True, text=True, timeout=150)
                        if result.returncode:
                            raise RuntimeError(f'{mode} probe {index + 1} exited {result.returncode}: {result.stdout} {result.stderr}')
                        return result.stdout.strip()
                    with ThreadPoolExecutor(max_workers=2) as executor:
                        results = list(executor.map(invoke, range(2)))
                    assert sorted(results) == [mode + ' guest UDP round trip observed', mode + ' host UDP round trip observed'], results
                    print(mode + ': ' + label + ' matched and exchanged UDP packets', flush=True)
            check_pair([devices[0], devices[0]], 'two probes on one simulator')
            boot(1)
            check_pair(devices, 'two simulator probes')
    finally:
        if server:
            server.shutdown()
            server.server_close()
        if thread:
            thread.join(timeout=5)
        for udid in devices:
            for action in ('shutdown', 'delete'):
                try:
                    subprocess.run(['xcrun', 'simctl', action, udid], capture_output=True, timeout=20)
                except subprocess.TimeoutExpired:
                    print(f'Simulator {action} timed out', flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve(strict=True))
