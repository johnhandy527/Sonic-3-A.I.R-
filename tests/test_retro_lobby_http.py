"""Exercise the app's lobby wire helpers against a local HTTP fixture."""
import http.server
import json
import subprocess
import sys
import threading
import urllib.parse
import urllib.request

binary = sys.argv[1]


class Lobby(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        assert self.path == "/add"
        fields = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        for name, value in {
            "username": "AIRiOS-12345678", "core_name": "Sonic3AIR-iOS-UDP",
            "core_version": "26.08.15.0-ios1", "frontend": "Sonic3AIR iOS only",
            "game_name": "Sonic3AIR-iOS-only", "game_crc": "00000000", "port": "28840",
            "player_count": "1", "force_mitm": "0",
        }.items():
            assert fields[name] == [value], (name, fields.get(name))
        self.server.fields = fields
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"status=OK\nid=1\n")

    def do_GET(self):
        assert self.path == "/list/"
        f = {k: values[0] for k, values in self.server.fields.items()}
        f.update(ip="203.0.113.9", port=28840, player_count=1, host_method=0,
                 has_password=False, connectable=False)
        body = json.dumps([{"fields": f}]).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Lobby)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    origin = f"http://127.0.0.1:{server.server_port}"
    body = subprocess.check_output([binary, "--body"])
    request = urllib.request.Request(origin + "/add", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=3) as response:
        subprocess.run([binary, "--response"], input=response.read(), check=True)
    with urllib.request.urlopen(origin + "/list/", timeout=3) as response:
        subprocess.run([binary, "--find"], input=response.read(), check=True)
    print("RetroArch lobby protocol: local announce and discovery passed")
finally:
    server.shutdown()
    server.server_close()
    thread.join()
