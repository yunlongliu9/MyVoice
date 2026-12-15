import tempfile
import wave
from functools import lru_cache
from pathlib import Path

from .config import MODEL


@lru_cache(maxsize=1)
def model():
    from mlx_audio.tts.utils import load_model

    return load_model(MODEL)


LANG_CODES = {"de": "german", "en": "english", "zh": "chinese"}


def synth(wav, transcript, test, dest, lang):
    import mlx.core as mx
    import numpy as np
    import soundfile as sf

    m = model()
    mx.random.seed(42)
    chunks = list(
        m.generate(
            lang_code=LANG_CODES[lang],
            text=test,
            ref_audio=str(wav),
            ref_text=transcript,
        )
    )
    audio = np.concatenate([np.asarray(c.audio).reshape(-1) for c in chunks])
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError("生成结果无效")
    tmp = dest.with_suffix(".part.wav")
    sf.write(tmp, audio, getattr(chunks[0], "sample_rate", None) or 24000)
    tmp.replace(dest)


from contextlib import contextmanager


@contextmanager
def render(plan, folder):
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        part = Path(temp) / "part.wav"
        combined = Path(temp) / "all.wav"
        with wave.open(str(combined), "wb") as out:
            for i, (lang, ref, phrase) in enumerate(plan):
                base = str(Path("data/processed") / ref)
                synth(
                    Path(base + ".wav"),
                    Path(base + ".txt").read_text("utf8").strip(),
                    phrase,
                    part,
                    lang,
                )
                with wave.open(str(part), "rb") as f:
                    fmt = f.getparams()[:3]
                    if i == 0:
                        first = fmt
                        out.setparams(f.getparams())
                    if first != fmt:
                        raise ValueError("分段采样格式不一致")
                    if i:
                        out.writeframes(bytes(int(fmt[2] * 0.16) * fmt[0] * fmt[1]))
                    out.writeframes(f.readframes(f.getnframes()))
        yield combined
