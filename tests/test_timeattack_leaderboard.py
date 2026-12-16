"""Exercise the leaderboard service over real HTTP using the bundled ghost."""

from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import queue
import struct
import tempfile
import threading
import unittest

from leaderboard.server import BOARD_LIMIT, BUILD, MAX_GHOST, open_server

ROOT = Path(__file__).resolve().parents[1]
TAILS = (ROOT / "staff-ghosts/zone01_aiz1_tails.s3rec").read_bytes()
PATH = f"/v1/boards/{BUILD}/0/32"


def timed_fixture(frames):
    data = bytearray(TAILS[:23 + frames * 14])
    struct.pack_into("<I", data, 19, frames)
    return data


@contextmanager
def service(database):
    ports = queue.Queue()

    def run():
        try:
            server = open_server("127.0.0.1", 0, database)
        except Exception as exc:
            ports.put(exc)
            return
        ports.put(server)
        try:
            server.serve_forever()
        finally:
            server.server_close()
            server.db.close()

    thread = threading.Thread(target=run)
    thread.start()
    server = ports.get(timeout=5)
    if isinstance(server, Exception):
        thread.join()
        raise server
    try:
        yield server.server_port
    finally:
        server.shutdown()
        thread.join()


def request(port, verb, path, data=None, runner=1, size=None):
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        headers = {} if data is None else {"Content-Type": "application/octet-stream", "X-Runner-Token": f"{runner:032x}"}
        if size is not None:
            headers["Content-Length"] = str(size)
        connection.request(verb, path, data, headers)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


class LeaderboardTests(unittest.TestCase):
    def test_sorting_personal_best_download_and_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "standings.sqlite3"
            with service(database) as port:
                self.assertEqual(request(port, "GET", PATH)[0], 200)
                self.assertEqual(request(port, "POST", PATH, TAILS)[0], 200)
                first = json.loads(request(port, "GET", PATH)[1])["runs"][0]
                self.assertEqual(first["frames"], 6265)
                self.assertEqual(request(port, "GET", PATH + "/" + first["id"]), (200, TAILS))
                self.assertEqual(request(port, "GET", PATH.replace("/32", "/48") + "/" + first["id"])[0], 404)
                self.assertEqual(json.loads(request(port, "POST", PATH, TAILS, 2)[1]), {"listed": False})
                self.assertEqual(json.loads(request(port, "POST", PATH, timed_fixture(6200), 2)[1]), {"listed": True})
                self.assertEqual(json.loads(request(port, "POST", PATH, timed_fixture(6100))[1]), {"listed": True})
                self.assertEqual(json.loads(request(port, "POST", PATH, TAILS)[1]), {"listed": False})
                self.assertEqual(request(port, "GET", PATH + "/" + first["id"])[0], 404)
            with service(database) as port:
                rows = json.loads(request(port, "GET", PATH)[1])["runs"]
                self.assertEqual([row["frames"] for row in rows], [6100, 6200])
                self.assertEqual(rows[0]["runner"], first["runner"])
                self.assertEqual(request(port, "GET", PATH + "/" + rows[0]["id"]), (200, timed_fixture(6100)))

    def test_rejects_bad_recordings_and_limits_retention(self):
        with service(":memory:") as port:
            for data in (TAILS[:-1], b"BAD" + TAILS[3:]):
                self.assertEqual(request(port, "POST", PATH, data)[0], 400)
            bad_position = bytearray(TAILS)
            struct.pack_into("<I", bad_position, 25, 65536)
            self.assertEqual(request(port, "POST", PATH, bad_position)[0], 400)
            self.assertEqual(request(port, "POST", PATH.replace("/32", "/48"), TAILS)[0], 400)
            self.assertEqual(request(port, "POST", PATH, b"", size=MAX_GHOST + 1)[0], 413)
            self.assertEqual(request(port, "GET", f"/v1/boards/{BUILD}/2561/32")[0], 404)
            self.assertEqual(request(port, "GET", PATH.replace(str(BUILD), str(BUILD + 1)))[0], 404)
            for i in range(1, BOARD_LIMIT + 3):
                self.assertEqual(request(port, "POST", PATH, timed_fixture(100 - i), i)[0], 200)
            rows = json.loads(request(port, "GET", PATH)[1])["runs"]
            self.assertEqual([row["frames"] for row in rows], list(range(98 - BOARD_LIMIT, 98)))


if __name__ == "__main__":
    unittest.main()
