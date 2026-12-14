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
        is_join = fields["game_name"] == ["Sonic3AIR-iOS-request"]
        for name, value in {
            "username": "AIRiOS-87654321" if is_join else "AIRiOS-12345678", "core_name": "Sonic3AIR-iOS-UDP",
            "core_version": "26.08.15.0-ios2", "frontend": "Sonic3AIR iOS only",
            "game_name": "Sonic3AIR-iOS-request" if is_join else "Sonic3AIR-iOS-only", "game_crc": "00000000", "port": "50000" if is_join else "28840",
            "player_count": "1", "force_mitm": "0",
        }.items():
            assert fields[name] == [value], (name, fields.get(name))
        if is_join:
            assert fields["subsystem_name"] == ["AIRiOS-12345678"]
        self.server.rooms.append(fields)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"status=OK\nid=1\n")

    def do_GET(self):
        assert self.path == "/list/"
        rooms = []
        for fields in self.server.rooms:
            f = {k: values[0] for k, values in fields.items()}
            f.update(ip="203.0.113.9", port=int(f["port"]), player_count=1, host_method=0,
                     has_password=False, connectable=False)
            f.setdefault("subsystem_name", "")
            rooms.append({"fields": f})
        body = json.dumps(rooms).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Lobby)
server.rooms = []
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    origin = f"http://127.0.0.1:{server.server_port}"
    body = subprocess.check_output([binary, "--body"])
    request = urllib.request.Request(origin + "/add", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=3) as response:
        subprocess.run([binary, "--response"], input=response.read(), check=True)
    request_body = subprocess.check_output([binary, "--request-body"])
    request = urllib.request.Request(origin + "/add", data=request_body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=3) as response:
        subprocess.run([binary, "--response"], input=response.read(), check=True)
    with urllib.request.urlopen(origin + "/list/", timeout=3) as response:
        listing = response.read()
    subprocess.run([binary, "--find"], input=listing, check=True)
    subprocess.run([binary, "--find-requests"], input=listing, check=True)
    print("RetroArch lobby protocol: host and joining player announcements passed")
finally:
    server.shutdown()
    server.server_close()
    thread.join()
