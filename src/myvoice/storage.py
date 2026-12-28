import hashlib
import json
from datetime import date
from pathlib import Path


def read(db):
    return json.loads(db.read_text("utf8")) if db.exists() else {}


def save(db, records):
    tmp = db.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", "utf8")
    tmp.replace(db)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def identity(p, t):
    return sha(p) + ":" + (sha(t) if t else "auto")


def export_path(stem, extensions=(".wav",)):
    folder = Path("output") / date.today().isoformat()
    dest = folder / (stem + ".wav")
    version = 1
    while any(
        p.exists() or p.is_symlink()
        for p in (dest.with_suffix(ext) for ext in extensions)
    ):
        version += 1
        dest = folder / f"{stem}_{version:02d}.wav"
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest
