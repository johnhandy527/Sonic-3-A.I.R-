"""Exercise the Gameye container entrypoint with the real UDP matchmaker."""

import os
from pathlib import Path
import socket
import subprocess
import time
import unittest

from matchmaking.matchmaker import CHALLENGE, HEADER, JOIN, MAGIC

ROOT = Path(__file__).resolve().parent
ENTRYPOINT = ROOT / "gameye-entrypoint.sh"


def unused_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class GameyeEntrypointTests(unittest.TestCase):
    def check_running(self, mode, assigned, command_port, expected):
        env = dict(os.environ, GAMEYE_PORT_UDP_28841=str(assigned))
        env.pop("GAMEYE_NETWORK_MODE", None)
        if mode is not None:
            env["GAMEYE_NETWORK_MODE"] = mode
        process = subprocess.Popen(
            [str(ENTRYPOINT), "--bind", "127.0.0.1", "--port", str(command_port)],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.1)
                nonce = b"x" * 16
                request = HEADER.pack(MAGIC, JOIN, nonce) + bytes(20)
                deadline = time.monotonic() + 4
                while True:
                    if process.poll() is not None:
                        self.fail(f"matchmaker exited: {process.stderr.read().decode()}")
                    sock.sendto(request, ("127.0.0.1", expected))
                    try:
                        packet, _ = sock.recvfrom(1024)
                        break
                    except socket.timeout:
                        if time.monotonic() >= deadline:
                            self.fail("matchmaker did not answer on the expected port")
                magic, command, response_nonce = HEADER.unpack_from(packet)
                self.assertEqual((magic, command, response_nonce), (MAGIC, CHALLENGE, nonce))
        finally:
            process.terminate()
            process.communicate(timeout=3)

    def test_bridge_keeps_container_port(self):
        for mode in (None, "bridge"):
            with self.subTest(mode=mode):
                port, assigned = unused_port(), unused_port()
                self.check_running(mode, assigned, port, port)

    def test_host_uses_assigned_port_even_with_an_explicit_port(self):
        port, assigned = unused_port(), unused_port()
        while assigned == port:
            assigned = unused_port()
        self.check_running("host", assigned, port, assigned)

    def test_invalid_host_ports_are_rejected(self):
        for value in ("", "abc", "0", "65536", "123456"):
            with self.subTest(port=value):
                env = dict(os.environ, GAMEYE_NETWORK_MODE="host", GAMEYE_PORT_UDP_28841=value)
                result = subprocess.run([str(ENTRYPOINT)], cwd=ROOT, env=env,
                                        capture_output=True, text=True, timeout=3)
                self.assertEqual(result.returncode, 2)
                self.assertIn("GAMEYE_PORT_UDP_28841", result.stderr)

    def test_unknown_network_mode_is_rejected(self):
        env = dict(os.environ, GAMEYE_NETWORK_MODE="other")
        result = subprocess.run([str(ENTRYPOINT)], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=3)
        self.assertEqual(result.returncode, 2)
        self.assertIn("GAMEYE_NETWORK_MODE", result.stderr)


if __name__ == "__main__":
    unittest.main()
