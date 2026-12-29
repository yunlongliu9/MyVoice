import tempfile
import unittest
import wave
from pathlib import Path

from myvoice.video import cues, fit


class VideoTests(unittest.TestCase):
    def test_languages(self):
        rows = list(cues("1\n00:00:00,000 --> 00:00:01,000\nEinsetzen.\n\n"
                         "2\n00:00:01,500 --> 00:00:02,000\n记得关注我哟", 2000))
        self.assertEqual(rows[0], (0, 1000, [("de", "Einsetzen.")]))
        self.assertEqual(rows[1][2][0][0], "zh")

    def test_invalid_times(self):
        block = "1\n00:00:00,000 --> 00:00:01,000\nHallo"
        for text, duration in [(block, 500), (block + "\n\n" + block, 3000)]:
            with self.assertRaises(ValueError):
                list(cues(text, duration))

    def test_speed_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.wav"
            with wave.open(str(path), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes((b"\x00\x20" * 24 + b"\x00\xe0" * 24) * 500)
            self.assertTrue(0 < len(fit(path, 40000, 1)) <= 40000)
            with self.assertRaises(ValueError):
                fit(path, 10000, 1)
