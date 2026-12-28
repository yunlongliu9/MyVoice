import json
import shutil
import tempfile
import unittest
import wave
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from myvoice.dialogue import dialogue, parse, plan, stamp


def tone(path, rate):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(b"\x00\x01" * rate)


class Dialogue(unittest.TestCase):
    def test_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "call.txt"
            p.write_text("\ufeffFrau Lode： Um 10:30.\n\nJimmy: Danke!", "utf8")
            self.assertEqual(
                parse(p), [("Frau Lode", "Um 10:30."), ("Jimmy", "Danke!")]
            )
            for bad in ["", ": hallo", "Name:", "ohne Rolle"]:
                p.write_text(bad, "utf8")
                with self.assertRaises(ValueError):
                    parse(p)
        self.assertEqual(stamp(3600005), "01:00:00,005")

    def test_distinct_voices(self):
        records = {r: dict(lang="de", seconds=3) for r in ["de", "de/b"]}

        def sources(mapping):
            return [
                r[2]
                for r in plan(
                    Path("script.txt"),
                    [("A", "a"), ("B", "b")],
                    mapping,
                    set(records),
                    records,
                )
            ]

        self.assertEqual(sources({"A": "de", "B": "de/b"}), ["de", "de/b"])
        for bad in [{"A": "de"}, {"A": "de", "B": "de"}, {"A": "de", "B": "missing"}]:
            with self.assertRaises(ValueError):
                sources(bad)

    def test_mixed(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            folder = Path("data/reference")
            folder.mkdir(parents=True)
            tone(folder / "de.wav", 24000)
            (folder / "de.txt").write_text("Muster.", "utf8")
            script = Path("call.txt")
            script.write_text("A: Hallo!\nB: Guten Tag.", "utf8")
            Path("call.voices.json").write_text('{"A":"de","B":{"clips":"."}}', "utf8")

            def fake(wav, ref, text, dest, lang):
                self.assertEqual((text, lang), ("Hallo!", "de"))
                shutil.copyfile(wav, dest)

            with patch("myvoice.synthesis.synth", side_effect=fake) as mock:
                with self.assertRaises(ValueError):
                    dialogue(script, False, True)
                tone("002.wav", 16000)
                dialogue(script, True, True)
                mock.assert_not_called()
                dialogue(script, False, True)
                mock.assert_called_once()
                base = next(Path("output").glob("*/call.wav"))
                with wave.open(str(base)) as w:
                    self.assertEqual(w.getnframes(), 2180 * 24)
                data = json.loads(base.with_suffix(".json").read_text())
                self.assertEqual(data["duration_ms"], 2180)
                self.assertEqual(data["cues"][1]["start_ms"], 1180)
                self.assertIn(
                    "00:00:01,180 --> 00:00:02,180",
                    base.with_suffix(".srt").read_text(),
                )
                self.assertGreater(base.with_suffix(".mp3").stat().st_size, 0)
                base.unlink()
                dialogue(script, False, True)
                self.assertTrue(base.with_name("call_02.wav").is_file())
