"""Exercise a local Netlify Dev instance. This script refuses remote URLs."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
import struct
import sys
from urllib.parse import urlsplit

url = urlsplit(sys.argv[1])
if url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1"} or not url.port:
    raise SystemExit("Use an explicit localhost HTTP URL")
host, port = url.hostname, url.port
source = (Path(__file__).resolve().parents[3] / "staff-ghosts/zone01_aiz1_tails.s3rec").read_bytes()
path = "/v1/boards/638063872/512/48"


def fixture(frames):
    data = bytearray(source[:23 + frames * 14])
    struct.pack_into("<H", data, 16, 512)
    data[18] = 48
    struct.pack_into("<I", data, 19, frames)
    return bytes(data)


def call(method, route, data=None, runner=1):
    conn = HTTPConnection(host, port, timeout=20)
    try:
        headers = {} if data is None else {"Content-Type": "application/octet-stream", "X-Runner-Token": f"{runner:032x}"}
        conn.request(method, route, data, headers)
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


assert call("GET", "/health") == (200, b'{"status":"ok"}')
assert json.loads(call("GET", path)[1]) == {"runs": []}
a, b = fixture(6000), fixture(6100)
assert json.loads(call("POST", path, a, 1)[1]) == {"listed": True}
assert json.loads(call("POST", path, a, 2)[1]) == {"listed": False}
assert json.loads(call("POST", path, b, 2)[1]) == {"listed": True}
assert call("GET", path + "/" + sha256(a).hexdigest()) == (200, a)
assert call("POST", path, a[:-1])[0] == 400
assert call("GET", path.replace("/48", "/32") + "/" + sha256(a).hexdigest())[0] == 404

if "--concurrent" in sys.argv[2:]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        status = list(pool.map(lambda i: call("POST", path, fixture(100 - i), i)[0], range(3, 19)))
else:
    status = [call("POST", path, fixture(100 - i), i)[0] for i in range(3, 19)]
assert status == [200] * 16, status
rows = json.loads(call("GET", path)[1])["runs"]
assert [r["frames"] for r in rows] == list(range(82, 98)) + [6000, 6100]
assert len({r["runner"] for r in rows}) == 18

# Exercise the full supported frame limit through Netlify's runtime and local Blob store.
full = bytearray(fixture(1)[:23] + fixture(1)[23:] * 65536)
struct.pack_into("<H", full, 16, 513)
struct.pack_into("<I", full, 19, 65536)
other = "/v1/boards/638063872/513/48"
assert call("POST", other, full, 40)[0] == 200
assert call("GET", other + "/" + sha256(full).hexdigest()) == (200, full)
print("Netlify Dev: API routing, persistence, rankings, exact ghost bytes and maximum file passed")
