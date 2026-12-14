"""Validate the bundled replays' metadata and complete frame streams."""

from pathlib import Path
import struct
import unittest


class StaffGhostTests(unittest.TestCase):
    def test_angel_island_tails_recording(self):
        self.check_recording("zone01_aiz1_tails.s3rec", 0x20, 13502)

    def test_angel_island_knuckles_recording(self):
        self.check_recording("zone01_aiz1_knuckles.s3rec", 0x30, 14448)

    def check_recording(self, name, expected_category, expected_frames):
        path = Path(__file__).resolve().parents[1] / "staff-ghosts" / name
        data = path.read_bytes()
        self.assertEqual(data[:8], b"S3AIRREC")
        version, _build, settings_count = struct.unpack_from("<HIH", data, 8)
        self.assertEqual(version, 0x106)
        offset = 16 + settings_count * 5
        zone, category, count = struct.unpack_from("<HBI", data, offset)
        self.assertEqual((zone, category), (0, expected_category))
        self.assertEqual(count, expected_frames)
        self.assertGreater(count, 60)
        self.assertLessEqual(count, 0x10000)
        frames = data[offset + 7:]
        self.assertEqual(len(frames), count * 14)
        parsed = list(struct.iter_unpack("<HIIHBB", frames))
        xs = [frame[1] for frame in parsed]
        ys = [frame[2] for frame in parsed]
        self.assertTrue(all(x <= 0xffff for x in xs))
        self.assertTrue(all(y <= 0xffff for y in ys))
        self.assertGreater(max(xs) - min(xs), 1000)
        self.assertTrue(any(frame[0] for frame in parsed))


if __name__ == "__main__":
    unittest.main()
