from pathlib import Path

from .audio import prepare
from .config import db, root
from .storage import identity, save

priority = [".m4a", ".mp3", ".flac", ".aac", ".mp4", ".mov", ".wav"]


def discover():
    audio, texts = {}, {}
    for p in sorted(root.rglob("*")):
        if (
            not p.is_file()
            or p.is_symlink()
            or any(x.startswith(".") for x in p.relative_to(root).parts)
        ):
            continue
        ext = p.suffix.lower()
        name = str(p.relative_to(root).with_suffix(""))
        if ext == ".txt":
            texts[name] = p
        elif ext in priority:
            if name not in audio or priority.index(ext) < priority.index(
                audio[name].suffix.lower()
            ):
                audio[name] = p
    return audio, texts


def ingest(records, require_text):
    audio, texts = discover()
    jobs, done = {}, set()
    errors = 0
    for name, p in audio.items():
        try:
            t = texts.get(name)
            key = identity(p, t)
            base = Path("data/processed") / name
            jobs[name] = (p, t, key, base)
            if records.get(name, {}).get("key") == key and all(
                Path(str(base) + s).is_file() for s in (".wav", ".txt")
            ):
                done.add(name)
        except OSError as e:
            errors += 1
            print("读取失败", name, e)
    pending = set(jobs) - done
    print(
        f"发现 {len(audio)} 组，跳过 {len(done)} 组，待处理 {len(pending)} 组",
        flush=True,
    )
    for name in sorted(pending):
        try:
            record = prepare(*jobs[name], require_text)
            records[name] = record
            save(db, records)
            done.add(name)
            print("已导入", name, record["source"], flush=True)
        except Exception as e:
            errors += 1
            print("待重试", name, repr(e))
    for name in sorted(set(texts) - set(audio)):
        print("等待音频", name)
    return done, errors


def voice(lang, done, records):
    choices = [
        n
        for n in done
        if records[n]["lang"] == lang and 1 <= records[n]["seconds"] <= 60
    ]
    if not choices:
        raise ValueError(
            f"缺少 {lang} 参考音频，请在 data/reference 放入 {lang}.m4a 和对应原文"
        )

    def rank(n):
        stem = Path(n).name.lower()
        return (n != lang, stem != lang, records[n]["source"] != "manual", n)

    return min(choices, key=rank)
