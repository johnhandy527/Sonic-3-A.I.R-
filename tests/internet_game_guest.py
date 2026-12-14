#!/usr/bin/env python3
"""ROM-free guest that exercises the Sonic 3 A.I.R. netplay host protocol.

The peer supplies controller inputs to an actual game host. It does not simulate
or render the guest's game and must not be described as two-client gameplay.
"""
import argparse
import re
from pathlib import Path
import secrets
import socket
import struct
import time

import internet_direct_probe as lobby
import stun_mapping_diagnostics as mapping

LOW_START = 0x87A1
LOW_ACCEPT = 0x1B22
LOW_PACKET = 0xE994
LOW_CONFIRM = 0x276F
GAME_BUILD = 0x26081500


def fnv(text):
    value = 0xCBF29CE4
    for char in text.encode("ascii"):
        value = ((value ^ char) * 0x01000193) & 0xFFFFFFFF
    return value


READY = fnv("DirectCoopReadyPacket")
START_GAME = fnv("StartGamePacket")
INPUT = fnv("PlayerInputIncrementPacket")
FRAMES = fnv("GameStateIncrementPacket")


def header(signature, own_id, peer_id):
    return struct.pack("<HHH", signature, own_id, peer_id)


def highlevel(own_id, peer_id, kind, packet_id, payload):
    return header(LOW_PACKET, own_id, peer_id) + struct.pack("<IBI", kind, 0, packet_id) + payload


def latest_player_two(data):
    # signature + two connection IDs + packet type + flags + unique packet ID
    if len(data) < 22:
        return None
    state, frame, count, players = struct.unpack_from("<BIBB", data, 15)
    if players != 2 or not 1 <= count <= 30:
        return None
    end = 22 + count * players * 2
    if len(data) < end + 4:
        return None
    return frame, struct.unpack_from("<H", data, end - 2)[0]


def require_stable_mapping(sock, baseline):
    """Compare the actual guest socket's mapping at two other servers."""
    checked = 0
    for hostname, port in (("stun.l.google.com", 19302), ("stun.cloudflare.com", 3478)):
        endpoint = mapping.stun(sock, hostname, port)
        if endpoint != baseline:
            raise RuntimeError("Guest UDP mapping differs by destination")
        checked += 1
    print(f"Guest UDP mapping matched across {checked + 1} discovery servers", flush=True)


def report_mapping(sock, baseline):
    """Report sampled mapping differences without preventing the connection."""
    try:
        require_stable_mapping(sock, baseline)
    except RuntimeError as error:
        print(str(error) + "; attempting the direct connection anyway", flush=True)


def run(test_id, local_host=None, endpoint_file=None, check_mapping=False, report_only=False):
    if not re.fullmatch(r"[0-9]{1,16}", test_id):
        raise ValueError("Invalid numeric test ID")
    host = "AIRtest-" + test_id + "-H"
    guest = "AIRtest-" + test_id + "-G"
    own_id = secrets.randbelow(65535) + 1
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", 0))
        sock.settimeout(0.025)
        own_ip, mapped_port = lobby.discover(sock)
        print("Guest UDP address discovery succeeded", flush=True)
        if check_mapping:
            require_stable_mapping(sock, (own_ip, mapped_port))
        elif report_only:
            report_mapping(sock, (own_ip, mapped_port))
        if endpoint_file and local_host:
            Path(endpoint_file).write_text(f"{local_host[0]} {mapped_port}")
        deadline = time.monotonic() + 180
        peer = local_host
        last_announce = 0.0
        last_lookup = 0.0
        last_start = 0.0
        last_ready = 0.0
        peer_id = 0
        started = False
        echoed = False
        started_at = None
        punch_seen = False
        changed_port_seen = False
        counter = 0
        while time.monotonic() < deadline:
            now = time.monotonic()
            if peer is None and now - last_lookup >= 2:
                peer = lobby.lookup(host)
                if peer and peer[0] == own_ip:
                    raise RuntimeError("Host and guest share a public IP")
                last_lookup = now
            if peer and local_host is None and not started and now - last_announce >= 6:
                lobby.announce(guest, mapped_port, host)
                last_announce = time.monotonic()
            if peer and not peer_id and now - last_start >= .25:
                sock.sendto(header(LOW_START, own_id, 0) + b"\x01\x01\x01\x01", peer)
                last_start = now
            if peer_id and not started and now - last_ready >= .25:
                sock.sendto(highlevel(own_id, peer_id, READY, 1, struct.pack("<I", GAME_BUILD)), peer)
                last_ready = now
            if started:
                counter += 1
                # Keep player two's right direction active through the intro.
                sock.sendto(highlevel(own_id, peer_id, INPUT, 0, struct.pack("<IBH", counter, 1, 0x0008)), peer)
            try:
                data, source = sock.recvfrom(4096)
            except socket.timeout:
                continue
            if peer and source[0] == peer[0] and data == b"S3Q\x01\x06":
                if not punch_seen:
                    print("Host UDP punch received", flush=True)
                punch_seen = True
                if source[1] != peer[1] and not changed_port_seen:
                    changed_port_seen = True
                    print("Host punch arrived on a different source port", flush=True)
            if not peer or source != peer or len(data) < 6:
                continue
            signature, sender_id, target_id = struct.unpack_from("<HHH", data)
            if target_id != own_id:
                continue
            if signature == LOW_ACCEPT and len(data) >= 8:
                if data[6:8] != b"\x01\x01":
                    raise ValueError("Unexpected protocol version")
                peer_id = sender_id
                continue
            if signature != LOW_PACKET or sender_id != peer_id or len(data) < 15:
                continue
            kind, flags, packet_id = struct.unpack_from("<IBI", data, 6)
            if packet_id:
                sock.sendto(header(LOW_CONFIRM, own_id, peer_id) + struct.pack("<I", packet_id), peer)
            if kind == START_GAME and not started:
                started = True
                started_at = now
                print("Actual game host started the co-op session", flush=True)
            if kind == FRAMES and started:
                values = latest_player_two(data)
                if values and values[1] & 0x0008:
                    echoed = True
            if started_at and now - started_at >= 35 and echoed:
                print("Host returned game frames containing remote player-two input", flush=True)
                return
        raise TimeoutError(f"Test did not complete (host connection: {bool(peer_id)}, game started: {started}, input echoed: {echoed}, host punch: {punch_seen}, changed port: {changed_port_seen})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_id")
    parser.add_argument("--local-host", help="Public IP for a local hairpin fixture")
    parser.add_argument("--endpoint-file", help="Private peer endpoint file for a local fixture")
    mapping_options = parser.add_mutually_exclusive_group()
    mapping_options.add_argument("--require-stable-mapping", action="store_true", help="Require matching UDP mappings across discovery servers")
    mapping_options.add_argument("--report-mapping", action="store_true", help="Report UDP mappings and try connecting even if they differ")
    args = parser.parse_args()
    if args.endpoint_file and not args.local_host:
        parser.error("--endpoint-file requires --local-host")
    run(args.test_id, (args.local_host, 28840) if args.local_host else None, args.endpoint_file, args.require_stable_mapping, args.report_mapping)
