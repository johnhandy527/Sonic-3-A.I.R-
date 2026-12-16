"""Time Attack community boards. Run behind a rate-limiting HTTPS proxy."""

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import sqlite3
import struct

BUILD = 638063872
BOARD_LIMIT = 25
MAX_FRAMES = 65536
MAX_GHOST = 23 + MAX_FRAMES * 14
CATEGORIES = {0x10, 0x11, 0x20, 0x30}
BOARDS = re.compile(r"/v1/boards/([0-9]{1,10})/([0-9]{1,4})/([0-9]{1,2})(?:/([a-f0-9]{64}))?")
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    zone INTEGER NOT NULL, category INTEGER NOT NULL,
    runner TEXT NOT NULL, frames INTEGER NOT NULL,
    id TEXT NOT NULL, ghost BLOB NOT NULL,
    PRIMARY KEY (zone, category, runner),
    UNIQUE (zone, category, id)
);
CREATE INDEX IF NOT EXISTS standings ON runs(zone, category, frames, id);
"""


def recording_time(data, build, zone, category):
    if not 23 <= len(data) <= MAX_GHOST or data[:8] != b"S3AIRREC":
        raise ValueError("invalid recording")
    version, replay_build, settings, act, character, frames = struct.unpack_from("<HIHHBI", data, 8)
    if (version, replay_build, settings, act, character) != (0x106, build, 0, zone, category):
        raise ValueError("incompatible recording")
    if not 1 <= frames <= MAX_FRAMES or len(data) != 23 + frames * 14:
        raise ValueError("invalid frame count")
    if any(x > 65535 or y > 65535 or flags & ~0x3f
           for _, x, y, _, _, flags in struct.iter_unpack("<HIIHBB", memoryview(data)[23:])):
        raise ValueError("invalid frame data")
    return frames


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def respond(self, status, data=b"", content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def route(self):
        match = BOARDS.fullmatch(self.path)
        if match:
            build, zone, category = map(int, match.groups()[:3])
            stage, act = divmod(zone, 256)
            if build == BUILD and category in CATEGORIES and (
                (stage in (*range(10), 11) and act <= 1) or (stage == 10 and act == 0)
            ):
                return zone, category, match[4]
        self.respond(404)
        return None

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, b'{"status":"ok"}')
            return
        route = self.route()
        if route is None:
            return
        zone, category, run_id = route
        db = self.server.db
        if run_id:
            row = db.execute("SELECT ghost FROM runs WHERE zone=? AND category=? AND id=?", route).fetchone()
            if row is None:
                self.respond(404)
            else:
                self.respond(200, row[0], "application/octet-stream")
        else:
            rows = db.execute(
                "SELECT id, runner, frames FROM runs WHERE zone=? AND category=? ORDER BY frames, id LIMIT ?",
                (zone, category, BOARD_LIMIT),
            )
            data = [{"id": run, "runner": runner[:8], "frames": frames} for run, runner, frames in rows]
            self.respond(200, json.dumps({"runs": data}).encode("ascii"))

    def do_POST(self):
        route = self.route()
        if route is None:
            return
        zone, category, run_id = route
        if run_id:
            self.respond(405)
            return
        token = self.headers.get("X-Runner-Token", "")
        if not re.fullmatch(r"[a-f0-9]{32}", token):
            self.respond(400)
            return
        sizes = self.headers.get_all("Content-Length", [])
        if (len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,7}", sizes[0])
                or self.headers.get_all("Transfer-Encoding") or self.headers.get_content_type() != "application/octet-stream"):
            self.respond(400)
            return
        size = int(sizes[0])
        if not 23 <= size <= MAX_GHOST:
            self.respond(413)
            return
        try:
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError("incomplete recording")
            frames = recording_time(data, BUILD, zone, category)
        except (TimeoutError, ValueError):
            self.respond(400)
            return

        runner = hashlib.sha256(token.encode("ascii")).hexdigest()
        run = hashlib.sha256(data).hexdigest()
        db = self.server.db
        with db:
            duplicate = db.execute("SELECT 1 FROM runs WHERE zone=? AND category=? AND id=?", (zone, category, run)).fetchone()
            if not duplicate:
                db.execute(
                    "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(zone, category, runner) DO UPDATE "
                    "SET frames=excluded.frames, id=excluded.id, ghost=excluded.ghost WHERE excluded.frames < runs.frames",
                    (zone, category, runner, frames, run, data),
                )
                db.execute(
                    "DELETE FROM runs WHERE zone=? AND category=? AND id IN (SELECT id FROM runs "
                    "WHERE zone=? AND category=? ORDER BY frames, id LIMIT -1 OFFSET ?)",
                    (zone, category, zone, category, BOARD_LIMIT),
                )
            listed = db.execute("SELECT 1 FROM runs WHERE zone=? AND category=? AND id=? AND runner=?",
                                (zone, category, run, runner)).fetchone()
        self.respond(200, json.dumps({"listed": bool(listed)}).encode("ascii"))


def open_server(host, port, database):
    server = HTTPServer((host, port), Handler)
    try:
        server.db = sqlite3.connect(database)
        server.db.executescript(SCHEMA)
    except Exception:
        server.server_close()
        raise
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=28842)
    parser.add_argument("--database", default="time-attack.sqlite3")
    args = parser.parse_args()
    server = open_server(args.host, args.port, args.database)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        server.db.close()


if __name__ == "__main__":
    main()
