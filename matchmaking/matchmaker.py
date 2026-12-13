"""Sonic 3 A.I.R. Quick Match: introduces compatible peers over UDP."""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import hmac
import secrets
import socket
import struct
import time

MAGIC = b"S3Q\x01"
JOIN, CHALLENGE, READY, WAITING, MATCH, LEAVE, ENDED = 1, 2, 3, 4, 5, 7, 8
HEADER = struct.Struct("!4sB16s")
PORT = 28841
WAIT_LEASE = 10.0
MATCH_LEASE = 22.0
CLOSED_LEASE = 15.0
MAX_PLAYERS = 512
MAX_PER_IP = 32
Address = tuple[str, int]


@dataclass
class Player:
    address: Address
    nonce: bytes
    ticket: bytes
    build: bytes
    deadline: float
    reply_after: float = 0.0
    peer: Player | None = None
    role: int = 0
    closed: bool = False


class Matchmaker(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.secret = secrets.token_bytes(32)
        self.players: dict[Address, Player] = {}
        self.timer: asyncio.TimerHandle | None = None

    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        self.transport = transport
        self.expire()

    def connection_lost(self, exc: Exception | None) -> None:
        if self.timer is not None:
            self.timer.cancel()

    def send(self, address: Address, command: int, ticket: bytes, data: bytes = b"") -> None:
        self.transport.sendto(HEADER.pack(MAGIC, command, ticket) + data, address)

    def cookie(self, address: Address, nonce: bytes, build: bytes, epoch: int) -> bytes:
        scope = socket.inet_aton(address[0]) + struct.pack("!HQ", address[1], epoch)
        return hmac.digest(self.secret, scope + nonce + build, "sha256")[:16]

    def expire(self) -> None:
        now = time.monotonic()
        for player in tuple(self.players.values()):
            if player.deadline <= now:
                self.remove(player, now)
        self.timer = asyncio.get_running_loop().call_later(1, self.expire)

    def remove(self, player: Player, now: float, *, remember: bool = False) -> None:
        peer = player.peer
        player.peer = None
        if remember:
            player.closed = True
            player.deadline = now + CLOSED_LEASE
        else:
            self.players.pop(player.address, None)
        if peer is not None:
            # Never pair an already introduced player with a second person.
            peer.peer = None
            peer.closed = True
            peer.deadline = now + CLOSED_LEASE
            if remember:
                self.status(peer)

    def status(self, player: Player) -> None:
        if player.closed:
            self.send(player.address, ENDED, player.ticket)
        elif player.peer is None:
            self.send(player.address, WAITING, player.ticket)
        else:
            ip, port = player.peer.address
            data = struct.pack("!B4sH", player.role, socket.inet_aton(ip), port)
            self.send(player.address, MATCH, player.ticket, data)

    def ready(self, address: Address, nonce: bytes, ticket: bytes, build: bytes, now: float) -> None:
        player = self.players.get(address)
        if player is not None and player.deadline <= now:
            self.remove(player, now)
            player = None
        if player is not None and player.nonce == nonce and player.build == build and hmac.compare_digest(player.ticket, ticket):
            if now >= player.reply_after:
                player.reply_after = now + 0.2
                if not player.closed and player.peer is None:
                    player.deadline = now + WAIT_LEASE
                self.status(player)
            return

        epoch = int(time.time() // 60)
        if not any(hmac.compare_digest(ticket, self.cookie(address, nonce, build, n)) for n in (epoch, epoch - 1)):
            return
        if player is not None:
            if not player.closed:
                return
            self.remove(player, now)
        if len(self.players) >= MAX_PLAYERS or sum(addr[0] == address[0] for addr in self.players) >= MAX_PER_IP:
            self.send(address, ENDED, ticket)
            return

        player = Player(address, nonce, ticket, build, now + WAIT_LEASE, now + 0.2)
        peer = next((
            other for other in self.players.values()
            if other.build == build and not other.closed and other.peer is None and other.deadline > now
        ), None)
        self.players[address] = player
        if peer is not None:
            peer.peer, player.peer = player, peer
            peer.role, player.role = 0, 1
            peer.deadline = player.deadline = now + MATCH_LEASE
            self.status(peer)
        self.status(player)

    def datagram_received(self, packet: bytes, address: Address) -> None:
        if len(packet) not in (HEADER.size, HEADER.size + 20):
            return
        magic, command, supplied = HEADER.unpack_from(packet)
        if magic != MAGIC:
            return
        data = packet[HEADER.size:]
        if command == JOIN and len(data) == 20 and data[:16] == bytes(16):
            # The stateless reply is smaller than the request and binds the cookie
            # to the observed endpoint, client nonce and build.
            self.send(address, CHALLENGE, supplied, self.cookie(address, supplied, data[16:], int(time.time() // 60)))
        elif command == READY and len(data) == 20:
            self.ready(address, supplied, data[:16], data[16:], time.monotonic())
        elif command == LEAVE and not data:
            player = self.players.get(address)
            if player is not None and not player.closed and hmac.compare_digest(player.ticket, supplied):
                self.remove(player, time.monotonic(), remember=True)


async def serve(bind: str, port: int) -> None:
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(Matchmaker, local_addr=(bind, port), family=socket.AF_INET)
    print(f"Quick Match listening on {bind}:{transport.get_extra_info('sockname')[1]}/udp", flush=True)
    try:
        await asyncio.Future()
    finally:
        transport.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="0.0.0.0", help="local IPv4 interface")
    parser.add_argument("--port", type=int, default=PORT)
    options = parser.parse_args()
    try:
        asyncio.run(serve(options.bind, options.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
