from pathlib import Path
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .synthesis import synth

app = FastAPI(title="MyVoice TTS API")
lock = Lock()

OUTPUT = Path("outputs/api")
OUTPUT.mkdir(parents=True, exist_ok=True)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str = "en"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tts")
def tts(req: TTSRequest):
    if req.language not in ("en", "de", "zh"):
        raise HTTPException(400, "Unsupported language")

    ref = Path(f"data/processed/{req.language}.wav")
    transcript = Path(f"data/processed/{req.language}.txt")

    if not ref.is_file() or not transcript.is_file():
        raise HTTPException(400, "Reference audio or transcript missing")

    dest = OUTPUT / f"{uuid4().hex}.wav"

    try:
        with lock:
            synth(
                ref,
                transcript.read_text(encoding="utf-8").strip(),
                req.text,
                dest,
                req.language,
            )
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(500, f"TTS generation failed: {type(exc).__name__}")

    return FileResponse(
        dest,
        media_type="audio/wav",
        filename="voice.wav",
    )