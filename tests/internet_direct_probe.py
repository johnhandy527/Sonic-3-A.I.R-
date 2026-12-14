#!/usr/bin/env python3
"""Exercise direct UDP reachability via RetroArch's lobby, using test-only rooms.

This probes network traversal, not Sonic 3 A.I.R. protocol or gameplay. It never
publishes rooms compatible with the actual app and sends no ROM or user data.
"""
import argparse
import ipaddress
import json
import re
import secrets
import socket
import struct
import time
import urllib.error
import urllib.parse
import urllib.request

DISCOVERY = ("gameserver.sonic3air.org", 21094)
LOBBY = "http://lobby.libretro.com/"
CORE = "S3AIR-Internet-Test"
VERSION = "1"
# Avoid host proxies: the lobby must see the same public IP as UDP discovery.
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def discover(sock):
    nonce = secrets.randbits(64)
    query = struct.pack("<HHHBQ", 0x3BCF, 0, 0, 1, nonce)
    sock.sendto(query, DISCOVERY)
    until = time.monotonic() + 8
    while time.monotonic() < until:
        try:
            data, _ = sock.recvfrom(1024)
        except socket.timeout:
            continue
        if len(data) < 18 or struct.unpack_from("<H", data)[0] != 0xF151:
            continue
        if data[6] != 1 or struct.unpack_from("<Q", data, 7)[0] != nonce:
            continue
        length = data[15]
        if length > 64 or len(data) != 18 + length:
            raise ValueError("Invalid discovery response length")
        ip = str(ipaddress.IPv4Address(data[16:16 + length].decode("ascii")))
        port = struct.unpack_from("<H", data, 16 + length)[0]
        if not ipaddress.ip_address(ip).is_global or port == 0:
            raise ValueError("Discovery did not return a public endpoint")
        return ip, port
    raise TimeoutError("Upstream UDP discovery did not respond")


def announce(name, port, target=""):
    values = {
        "username": name, "core_name": CORE, "core_version": VERSION,
        "game_name": "S3AIR-Internet-Test-Request" if target else "S3AIR-Internet-Test-Host",
        "game_crc": "00000000", "port": port, "mitm_server": "",
        "has_password": 0, "has_spectate_password": 0, "force_mitm": 0,
        "retroarch_version": "test", "frontend": CORE, "subsystem_name": target,
        "mitm_session": "", "player_count": 1, "spectator_count": 0,
    }
    request = urllib.request.Request(LOBBY + "add", data=urllib.parse.urlencode(values).encode())
    try:
        with HTTP.open(request, timeout=10) as response:
            body = response.read(65536)
            if response.status != 200 or not body.startswith(b"status=OK\n"):
                raise RuntimeError("Lobby rejected test announcement")
    except urllib.error.HTTPError as error:
        if error.code != 429:
            raise


def lookup(name, target=""):
    with HTTP.open(LOBBY + "list/", timeout=10) as response:
        data = response.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("Lobby response exceeds limit")
    root = json.loads(data)
    if not isinstance(root, list) or len(root) > 10000:
        raise ValueError("Invalid lobby response")
    game = "S3AIR-Internet-Test-Request" if target else "S3AIR-Internet-Test-Host"
    for item in root:
        if not isinstance(item, dict) or not isinstance(item.get("fields"), dict):
            continue
        f = item["fields"]
        if (f.get("username"), f.get("core_name"), f.get("core_version"),
            f.get("game_name"), f.get("subsystem_name")) != (name, CORE, VERSION, game, target):
            continue
        try:
            ip = ipaddress.IPv4Address(f.get("ip", ""))
            port = f.get("port")
            if ip.is_global and type(port) is int and 1 <= port <= 65535:
                return str(ip), port
        except ipaddress.AddressValueError:
            continue
    return None


def classify_test_packet(data, sender, peer, expected):
    """Recognize a test packet from the advertised IP, including a changed port."""
    if peer is None or sender[0] != peer[0] or data != expected:
        return "unrelated"
    return "advertised" if sender == peer else "changed-port"


def run(role, test_id):
    if not re.fullmatch(r"[0-9]{1,16}", test_id):
        raise ValueError("Invalid test ID")
    host = "AIRtest-" + test_id + "-H"
    guest = "AIRtest-" + test_id + "-G"
    if len(host) > 32:
        raise ValueError("Test name too long")
    name = host if role == "host" else guest
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("0.0.0.0", 28840 if role == "host" else 0))
        sock.settimeout(0.25)
        own_ip, own_port = discover(sock)
        print("UDP address discovery succeeded", flush=True)
        deadline = time.monotonic() + 240
        peer = None
        last_announce = 0.0
        last_lookup = 0.0
        got_ping = False
        got_pong = False
        seen_other_ip = False
        changed_port_seen = False
        same_ip_other_packets = 0
        message = ("S3AIR-Internet-Test-" + test_id + "-").encode()
        punch = b"S3Q\x01\x06"
        while time.monotonic() < deadline:
            now = time.monotonic()
            if role == "host" or peer:
                if now - last_announce >= 8:
                    announce(name, own_port, "" if role == "host" else host)
                    last_announce = time.monotonic()
            if now - last_lookup >= 2:
                last_lookup = now
                match = lookup(guest, host) if role == "host" else lookup(host)
                if match:
                    if match[0] == own_ip:
                        raise RuntimeError("Both peers have the same public IP; separate networks not established")
                    seen_other_ip = True
                    if not changed_port_seen or peer is None or match[0] != peer[0]:
                        peer = match
            if peer:
                sock.sendto(punch, peer)
                sock.sendto(message + (b"H" if role == "host" else b"G"), peer)
            try:
                data, sender = sock.recvfrom(1024)
                result = classify_test_packet(data, sender, peer, message + (b"G" if role == "host" else b"H"))
                if peer and sender[0] == peer[0] and result == "unrelated":
                    same_ip_other_packets += 1
                if result != "unrelated":
                    if result == "changed-port":
                        changed_port_seen = True
                        # Diagnostic only: the production game does not do this.
                        print("Test packet arrived from the advertised IP on a different port", flush=True)
                        peer = sender
                    if role == "host":
                        got_ping = True
                        for _ in range(12):
                            sock.sendto(message + b"H", peer)
                            time.sleep(0.1)
                        print("Received and replied over direct UDP from a different public IP", flush=True)
                        return
                    got_pong = True
                    print("Received and sent direct UDP across different public IPs", flush=True)
                    return
            except socket.timeout:
                pass
        raise TimeoutError(f"Direct test incomplete (peer discovered: {seen_other_ip}, received test packet: {got_ping or got_pong}, changed port: {changed_port_seen}, other packets from advertised IP: {same_ip_other_packets})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["host", "guest"])
    parser.add_argument("test_id", help="Numeric GitHub run ID")
    args = parser.parse_args()
    run(args.role, args.test_id)
