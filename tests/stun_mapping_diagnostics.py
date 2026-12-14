#!/usr/bin/env python3
"""Compare external UDP mappings for the same socket across discovery servers."""
import importlib.util
import ipaddress
from pathlib import Path
import secrets
import socket
import struct
import time


def load_discovery():
    path = Path(__file__).with_name("internet_direct_probe.py")
    spec = importlib.util.spec_from_file_location("internet_direct_probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.discover


def stun(sock, hostname, port):
    cookie = 0x2112A442
    transaction = secrets.token_bytes(12)
    sock.sendto(struct.pack("!HHI12s", 1, 0, cookie, transaction), (hostname, port))
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        try:
            data, _ = sock.recvfrom(2048)
        except socket.timeout:
            continue
        if len(data) < 20:
            continue
        kind, length, magic, response_id = struct.unpack_from("!HHI12s", data)
        if (kind, magic, response_id) != (0x0101, cookie, transaction):
            continue
        if len(data) < 20 + length:
            raise ValueError("Truncated STUN response")
        offset = 20
        while offset + 4 <= 20 + length:
            attribute, size = struct.unpack_from("!HH", data, offset)
            value = data[offset + 4:offset + 4 + size]
            offset += 4 + ((size + 3) // 4) * 4
            if attribute in (0x0020, 0x0001) and len(value) >= 8 and value[1] == 1:
                mapped_port = struct.unpack_from("!H", value, 2)[0]
                mapped_address = struct.unpack_from("!I", value, 4)[0]
                if attribute == 0x0020:
                    mapped_port ^= cookie >> 16
                    mapped_address ^= cookie
                return str(ipaddress.IPv4Address(mapped_address)), mapped_port
        raise ValueError("STUN response has no IPv4 mapped address")
    raise TimeoutError("No matching STUN response")


def main():
    discover = load_discovery()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", 28840))
        sock.settimeout(0.5)
        baseline = discover(sock)
        print("Sonic server reported a public address", flush=True)
        results = []
        for name, port in (("stun.l.google.com", 19302),
                           ("stun1.l.google.com", 19302),
                           ("stun.cloudflare.com", 3478)):
            try:
                result = stun(sock, name, port)
            except (OSError, ValueError, UnicodeError) as error:
                print(name, type(error).__name__, flush=True)
                continue
            results.append(result)
            print(name, "same address:", result[0] == baseline[0],
                  "same port:", result[1] == baseline[1], flush=True)
        if len(results) < 2:
            raise RuntimeError("Fewer than two STUN servers responded")
        print("Original destination mapping remained stable:", discover(sock) == baseline)
        if len(results) == 3:
            ports = [baseline[1], *(result[1] for result in results)]
            increments = [(b - a) % 65536 for a, b in zip(ports, ports[1:])]
            print("Mappings allocate successive ports:", all(step == 1 for step in increments))
            print("Other three mappings use one port:", len(set(ports[1:])) == 1)


if __name__ == "__main__":
    main()
