import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from myvoice.config import db
from myvoice.language import split_script
from myvoice.narration import narrate
from myvoice.references import ingest
from myvoice.samples import generate_samples
from myvoice.storage import read


class Pipeline(unittest.TestCase):
    def test_languages(self):
        text = """大家好，我是古城。今天我们来学习一个德语单词。
Die künstliche Intelligenz verändert unsere Gesellschaft grundlegend.
Artificial intelligence is transforming the way we live and work.
这两句话表达的是相似的意思。"""
        self.assertEqual(
            [x for x, _ in split_script(text)], ["zh", "zh", "de", "en", "zh"]
        )

    def test_incremental(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path.cwd()
            try:
                os.chdir(tmp)
                folder = Path("data/reference/de/nested")
                folder.mkdir(parents=True)
                subprocess.run(
                    [
                        "ffmpeg",
                        "-loglevel",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        "sine=duration=2",
                        str(folder / "a.m4a"),
                    ],
                    check=True,
                )
                (folder / "a.txt").write_text("Hallo.")
                self.assertEqual(ingest({}, True)[1], 0)
                records = read(db)
                done, errors = ingest(records, True)
                self.assertEqual(errors, 0)
                script = Path("data/text/folder/a.txt")
                script.parent.mkdir(parents=True)
                script.write_text("Heute lernen wir gemeinsam Deutsch.")

                def fake(w, t, s, d, lang):
                    self.assertEqual(lang, "de")
                    shutil.copyfile(w, d)

                with (
                    patch("myvoice.samples.synth", fake),
                    patch("myvoice.synthesis.synth", fake),
                ):
                    self.assertEqual(generate_samples(done, records), 0)
                    for _ in range(2):
                        self.assertEqual(narrate(done, records, False), 0)
                    self.assertEqual(len(list(Path("output").rglob("*.wav"))), 2)
                    script.write_text("Heute lernen wir die deutsche Sprache.")
                    self.assertEqual(narrate(done, records, False), 0)
                    self.assertEqual(len(list(Path("output").rglob("*.wav"))), 3)
            finally:
                os.chdir(old)

    def test_inline(self):
        self.assertEqual(
            list(split_script("今天学习[de]stellen[/de]，英语是[en]put[/en]。")),
            [("zh", "今天学习"), ("de", "stellen"), ("zh", "，英语是"), ("en", "put")],
        )
        self.assertEqual(list(split_script("[de]Gift[/de]。")), [("de", "Gift")])
        with self.assertRaises(ValueError):
            list(split_script("[de]stellen[/en]"))
