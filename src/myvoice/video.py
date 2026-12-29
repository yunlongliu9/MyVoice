"""Dub an MP4 on an absolute SRT clock. No changes to the narration ledger."""
import re
import subprocess
import tempfile
import wave
from pathlib import Path

from .config import db
from .language import split_script
from .references import ingest, voice
from .storage import export_path, read
from .synthesis import render

RATE = 24000


def run(*args):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-1500:])
    return result.stdout


def timestamp(text):
    match = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})", text.strip())
    if not match:
        raise ValueError(f"时间码无效 {text}")
    h, m, s, ms = map(int, match.groups())
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def cues(body, duration):
    last = 0
    for block in re.split(r"\n[ \t]*\n+", body.strip()):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError(f"SRT 格式错误 {block[:60]}")
        start, end = map(timestamp, lines[1].split("-->"))
        if not last <= start < end <= duration:
            raise ValueError(f"字幕重叠、乱序或越界 {lines[1]}")
        last = end
        text = " ".join(lines[2:]).strip()
        # Short German words are ambiguous for automatic language detection.
        if not re.search(r"\[/?(de|en|zh)\]", text, re.I):
            code = "zh" if re.search(r"[一-鿿]", text) else "de"
            text = f"[{code}]{text}[/{code}]"
        yield start, end, list(split_script(text))


def fit(path, size, number):
    # size is bytes of mono PCM16. Keep internal pauses and trim only outer silence.
    def decode(source, filters):
        return run("ffmpeg", "-v", "error", "-i", source, "-af", filters,
                   "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-")

    trim = "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=0.03"
    pcm = decode(path, trim + ",areverse," + trim + ",areverse")
    if not pcm or not any(pcm):
        raise ValueError(f"第 {number} 段没有声音")
    if len(pcm) <= size:
        return pcm
    clean = path.with_name("clean.wav")
    with wave.open(str(clean), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes(pcm)
    speed = len(pcm) / size
    for _ in range(4):
        speed = min(speed * 1.02, 1.5)
        adjusted = decode(clean, f"atempo={speed}")
        if adjusted and len(adjusted) <= size:
            print(f"第 {number} 段加速至 {speed:.2f} 倍")
            return adjusted
        if speed >= 1.5:
            break
        speed *= max(1, len(adjusted) / size)
    raise ValueError(f"第 {number} 段超过 1.5 倍加速范围，请精简字幕或延长时间")


def dub(movie, duration, rows, refs):
    wav = export_path(movie.stem + "-dubbed", (".wav", ".mp4"))
    with tempfile.TemporaryDirectory(dir=wav.parent) as tmp:
        folder = Path(tmp)
        audio = folder / "voice.wav"
        out = folder / "dubbed.mp4"
        with wave.open(str(audio), "wb") as track:
            track.setparams((1, 2, RATE, 0, "NONE", ""))
            for i, (start, end, parts) in enumerate(rows, 1):
                print(f"{movie.name} {i}/{len(rows)}", flush=True)
                plan = [(lang, refs[lang], text) for lang, text in parts]
                with render(plan, folder) as clip:
                    pcm = fit(clip, (end - start) * RATE // 1000 * 2, i)
                track.writeframesraw(bytes((start * RATE // 1000 - track.tell()) * 2))
                track.writeframesraw(pcm)
            track.writeframesraw(bytes((duration * RATE // 1000 - track.tell()) * 2))
        run("ffmpeg", "-v", "error", "-i", movie, "-i", audio, "-map", "0:v:0",
            "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", out)
        audio.replace(wav)
        out.replace(wav.with_suffix(".mp4"))
        print("配音完成", wav, wav.with_suffix(".mp4"))


def video(source, preview, require_text):
    source = source.expanduser().resolve()
    movies = sorted(source.glob("*.mp4")) if source.is_dir() else [source]
    if not movies or not source.exists():
        raise ValueError(f"请将 MP4 和 SRT 放入 {source} 或指定 MP4 路径")
    jobs = []
    for movie in movies:
        matches = [p for p in (movie.with_suffix(".srt"),
                   movie.with_name(movie.stem + "-Timing.srt")) if p.is_file()]
        if len(matches) != 1:
            raise ValueError(f"{movie.name} 需要唯一的同名或 -Timing.srt 字幕")
        seconds = run("ffprobe", "-v", "error", "-select_streams", "v:0",
                      "-show_entries", "stream=duration", "-of", "csv=p=0", movie)
        duration = round(float(seconds) * 1000)
        rows = list(cues(matches[0].read_text("utf-8-sig"), duration))
        jobs.append((movie, duration, rows))
    records = read(db)
    done, _ = ingest(records, require_text)
    for movie, duration, rows in jobs:
        languages = {lang for _, _, parts in rows for lang, _ in parts}
        refs = {lang: voice(lang, done, records) for lang in languages}
        print(movie.name, duration, "ms", refs)
        if preview:
            for start, end, parts in rows:
                print(start, end, parts)
        else:
            dub(movie, duration, rows, refs)
