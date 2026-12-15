import subprocess
import tempfile
import wave
from pathlib import Path

from .config import TEST, root
from .storage import identity


def language(p):
    for part in reversed(p.relative_to(root).parts):
        for lang in TEST:
            if part.lower().startswith(lang):
                return lang
    return None


def prepare(p, t, key, base, require_text):
    lang = language(p)
    base.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base.parent) as folder:
        wav = Path(folder) / "clip.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(p),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-c:a",
                "pcm_s16le",
                str(wav),
            ],
            check=True,
        )
        with wave.open(str(wav)) as f:
            seconds = f.getnframes() / f.getframerate()
        if not seconds:
            raise ValueError("音频为空")
        if t:
            text = t.read_text("utf-8-sig").strip()
        else:
            if require_text:
                raise ValueError("等待同名 TXT")
            import mlx_whisper

            result = mlx_whisper.transcribe(
                str(wav), **({"language": lang} if lang else {})
            )
            text = result["text"].strip()
            lang = lang or result.get("language")
        if not text:
            raise ValueError("文本为空")
        if identity(p, t) != key:
            raise ValueError("导入期间文件变动，请重试")
        txt = Path(folder) / "clip.txt"
        txt.write_text(text + "\n", "utf8")
        wav.replace(Path(str(base) + ".wav"))
        txt.replace(Path(str(base) + ".txt"))
    return dict(
        key=key,
        seconds=round(seconds, 3),
        lang=lang,
        source="manual" if t else "whisper",
    )
