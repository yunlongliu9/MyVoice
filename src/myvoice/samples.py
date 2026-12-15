import hashlib
from pathlib import Path

from .config import MODEL, TEST, db
from .storage import export_path, save
from .synthesis import synth


def generate_samples(done, records):
    errors = 0
    for name in sorted(done):
        r = records[name]
        lang = r["lang"] or "de"
        if lang not in TEST or not 1 <= r["seconds"] <= 60:
            print("已入库，跳过试听（语言或时长）", name)
            continue
        base = Path("data/processed") / name
        try:
            text = Path(str(base) + ".txt").read_text("utf8").strip()
            tag = hashlib.sha256(
                repr((r["key"], text, MODEL, TEST[lang])).encode()
            ).hexdigest()
            previous = Path(r.get("export") or (Path("outputs/auto") / (name + ".wav")))
            if r.get("test") == tag and previous.is_file():
                continue
            dest = export_path(Path(name).name)
            synth(Path(str(base) + ".wav"), text, TEST[lang], dest, lang)
            r["test"] = tag
            r["export"] = str(dest)
            save(db, records)
            print("可试听", dest, flush=True)
        except Exception as e:
            errors += 1
            print("试听待重试", name, repr(e))
    return errors
