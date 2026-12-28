"""One speaker per line. Use a named local voice or an existing clip."""

import json
import re
import subprocess
import tempfile
import wave
from contextlib import contextmanager
from pathlib import Path

from .config import TEST, db
from .references import ingest
from .storage import export_path, read, save
from .synthesis import render

RATE = 24000
GAP_MS = 180


def parse(script):
    turns = []
    for line, raw in enumerate(script.read_text("utf-8-sig").splitlines(), 1):
        if not raw.strip():
            continue
        parts = re.split("[:：]", raw, maxsplit=1)
        if len(parts) != 2 or not all(p.strip() for p in parts):
            raise ValueError(f"第 {line} 行需要 角色: 台词")
        turns.append((parts[0].strip(), parts[1].strip()))
    if not turns:
        raise ValueError("对话为空")
    return turns


def plan(script, turns, voices, done, records):
    assigned = {}
    for i, (name, text) in enumerate(turns, 1):
        voice = voices.get(name)
        if isinstance(voice, str) and voice in done:
            if assigned.setdefault(voice, name) != name:
                raise ValueError(
                    f"{assigned[voice]} 与 {name} 不能共用同一参考音 {voice}"
                )
            record = records[voice]
            if record["lang"] not in TEST or not 1 <= record["seconds"] <= 60:
                raise ValueError(f"{name} 的参考音 {voice} 需要 de/en/zh 和 1–60 秒")
            yield name, text, voice, record["lang"]
        elif isinstance(voice, dict) and isinstance(voice.get("clips"), str):
            folder = script.parent / voice["clips"]
            files = [folder / f"{i:03}.{ext}" for ext in ("wav", "mp3")]
            clips = [p for p in files if p.is_file()]
            if len(clips) != 1:
                raise ValueError(f"{name} 需要唯一的 {folder}/{i:03}.wav 或 .mp3")
            yield name, text, clips[0], None
        else:
            raise ValueError(f"第 {i} 句 {name} 的角色配置或参考音不可用: {voice!r}")


def ffmpeg(source, dest, *options):
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-i",
                str(source),
                "-map",
                "0:a:0",
                "-map_metadata",
                "-1",
                *options,
                str(dest),
            ],
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"FFmpeg 转换失败: {source} -> {dest}") from exc


@contextmanager
def segment(text, source, lang, folder):
    if lang is None:
        yield source
    else:
        with render([(lang, source, text)], folder) as audio:
            yield audio


def stamp(ms):
    minutes, rest = divmod(ms, 60000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{rest // 1000:02},{rest % 1000:03}"


def assemble(rows, folder):
    cues = []
    subtitles = []
    part = folder / "part.wav"
    with wave.open(str(folder / "mix.wav"), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for i, (speaker, text, source, lang) in enumerate(rows, 1):
            with segment(text, source, lang, folder) as audio:
                ffmpeg(audio, part, "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le")
            with wave.open(str(part), "rb") as f:
                frames = f.readframes(f.getnframes())
            if not frames:
                raise ValueError(f"第 {i} 句音频为空")
            if i > 1:
                out.writeframes(bytes(2 * RATE * GAP_MS // 1000))
            start = round(out.tell() * 1000 / RATE)
            out.writeframes(frames)
            end = round(out.tell() * 1000 / RATE)
            cues.append(
                dict(index=i, speaker=speaker, text=text, start_ms=start, end_ms=end)
            )
            subtitles.append(
                f"{i}\n{stamp(start)} --> {stamp(end)}\n{speaker}: {text}\n\n"
            )
    save(folder / "mix.json", dict(duration_ms=end, cues=cues))
    (folder / "mix.srt").write_text("".join(subtitles), "utf8")
    ffmpeg(folder / "mix.wav", folder / "mix.mp3", "-c:a", "libmp3lame", "-b:a", "128k")


def dialogue(script, preview, require_text):
    turns = parse(script)
    voices = json.loads(script.with_suffix(".voices.json").read_text("utf-8-sig"))
    if not isinstance(voices, dict):
        raise ValueError("角色配置必须是 JSON 对象")
    records, done = {}, set()
    if any(isinstance(voices.get(role), str) for role, _ in turns):
        records = read(db)
        done, _ = ingest(records, require_text)
    rows = list(plan(script, turns, voices, done, records))
    for i, (speaker, text, source, lang) in enumerate(rows, 1):
        print(f"{i:03} {speaker} [{lang or 'clip'}: {source}] {text}", flush=True)
    if preview:
        return
    extensions = (".mp3", ".json", ".srt", ".wav")
    dest = export_path(script.stem, extensions)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        assemble(rows, folder)
        for ext in extensions:
            (folder / ("mix" + ext)).replace(dest.with_suffix(ext))
    print("对话完成", dest, "以及同名 MP3、SRT、JSON")
