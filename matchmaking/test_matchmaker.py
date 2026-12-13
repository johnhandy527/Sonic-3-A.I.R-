import asyncio
import socket
import struct
import unittest

from matchmaking.matchmaker import (
    CHALLENGE, ENDED, HEADER, JOIN, LEAVE, MAGIC, MATCH, READY, WAITING, Matchmaker,
)


class MatchmakerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.loop = asyncio.get_running_loop()
        self.transport, self.service = await self.loop.create_datagram_endpoint(
            Matchmaker, local_addr=("127.0.0.1", 0)
        )
        self.addCleanup(self.transport.close)
        self.server = self.transport.get_extra_info("sockname")
        self.build = struct.pack("<I", 1)
        self.sequence = 0

    def player(self):
        self.sequence += 1
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        client.bind(("127.0.0.1", 0))
        client.setblocking(False)
        self.addCleanup(client.close)
        return client, self.sequence.to_bytes(16, "little")

    async def send(self, client, command, ticket, body=b""):
        await self.loop.sock_sendto(client, HEADER.pack(MAGIC, command, ticket) + body, self.server)

    async def receive(self, client):
        data, _ = await asyncio.wait_for(self.loop.sock_recvfrom(client, 1024), timeout=2)
        magic, command, ticket = HEADER.unpack_from(data)
        self.assertEqual(magic, MAGIC)
        return command, ticket, data[HEADER.size:]

    async def challenge(self, client, nonce, build):
        await self.send(client, JOIN, nonce, bytes(16) + build)
        command, returned, ticket = await self.receive(client)
        self.assertEqual((command, returned, len(ticket)), (CHALLENGE, nonce, 16))
        return ticket

    async def queue(self, client, nonce, build=None):
        if build is None:
            build = self.build
        ticket = await self.challenge(client, nonce, build)
        await self.send(client, READY, nonce, ticket + build)
        return ticket

    async def assert_silent(self, client):
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(self.loop.sock_recvfrom(client, 1024), timeout=0.05)

    def endpoint(self, client, role):
        ip, port = client.getsockname()
        return struct.pack("!B4sH", role, socket.inet_aton(ip), port)

    async def test_pairs_only_compatible_players_and_repeats_the_assignment(self):
        first, n1 = self.player()
        other_build, n2 = self.player()
        second, n3 = self.player()
        ticket1 = await self.queue(first, n1)
        self.assertEqual(await self.receive(first), (WAITING, ticket1, b""))
        ticket2 = await self.queue(other_build, n2, struct.pack("<I", 2))
        self.assertEqual(await self.receive(other_build), (WAITING, ticket2, b""))
        ticket3 = await self.queue(second, n3)
        self.assertEqual(await self.receive(first), (MATCH, ticket1, self.endpoint(second, 0)))
        self.assertEqual(await self.receive(second), (MATCH, ticket3, self.endpoint(first, 1)))
        await asyncio.sleep(0.21)
        await self.send(second, READY, n3, ticket3 + self.build)
        self.assertEqual(await self.receive(second), (MATCH, ticket3, self.endpoint(first, 1)))
        await self.assert_silent(other_build)

    async def test_cookie_cannot_be_replayed_from_a_different_endpoint(self):
        original, nonce = self.player()
        stranger, _ = self.player()
        ticket = await self.challenge(original, nonce, self.build)
        await self.send(stranger, READY, nonce, ticket + self.build)
        await self.assert_silent(stranger)
        self.assertEqual(self.service.players, {})

    async def test_cancelled_players_are_not_paired_and_matched_cancellation_is_reported(self):
        first, n1 = self.player()
        second, n2 = self.player()
        third, n3 = self.player()
        ticket1 = await self.queue(first, n1)
        self.assertEqual((await self.receive(first))[0], WAITING)
        await self.send(first, LEAVE, ticket1)
        ticket2 = await self.queue(second, n2)
        self.assertEqual((await self.receive(second))[0], WAITING)
        ticket3 = await self.queue(third, n3)
        self.assertEqual((await self.receive(second))[0], MATCH)
        self.assertEqual((await self.receive(third))[0], MATCH)
        await self.send(third, LEAVE, ticket3)
        self.assertEqual(await self.receive(second), (ENDED, ticket2, b""))
        await asyncio.sleep(0.21)
        await self.send(second, READY, n2, ticket2 + self.build)
        self.assertEqual(await self.receive(second), (ENDED, ticket2, b""))

    async def test_does_not_forward_game_data(self):
        first, n1 = self.player()
        second, n2 = self.player()
        ticket1 = await self.queue(first, n1)
        self.assertEqual((await self.receive(first))[0], WAITING)
        await self.queue(second, n2)
        self.assertEqual((await self.receive(first))[0], MATCH)
        self.assertEqual((await self.receive(second))[0], MATCH)
        await self.send(first, 6, ticket1, b"game packet".ljust(20, b"\0"))
        await self.assert_silent(second)


if __name__ == "__main__":
    unittest.main()
