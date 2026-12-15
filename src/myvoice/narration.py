import hashlib
from pathlib import Path

from .config import MODEL, inbox, ledger
from .language import split_script
from .references import voice
from .storage import export_path, read, save
from .synthesis import render


def narrate(done, records, preview):
    errors = 0
    history = read(ledger)
    inbox.mkdir(parents=True, exist_ok=True)
    for p in sorted(inbox.rglob("*")):
        relative = p.relative_to(inbox)
        if (
            p.suffix.lower() != ".txt"
            or not p.is_file()
            or p.is_symlink()
            or any(x.startswith(".") for x in relative.parts)
        ):
            continue
        try:
            body = p.read_text("utf-8-sig").strip()
            key = hashlib.sha256((MODEL + "|v1|" + body).encode()).hexdigest()
            old = history.get(str(relative), {})
            if (
                old.get("key") == key
                and Path(old["export"]).is_file()
                and all(
                    n in done and records[n]["key"] == v for n, v in old["refs"].items()
                )
            ):
                print("已跳过", relative)
                continue
            parts = list(split_script(body))
            refs = {
                lang: voice(lang, done, records)
                for lang in dict.fromkeys(code for code, _ in parts)
            }
            print("配音", relative, refs, flush=True)
            if preview:
                for code, phrase in parts:
                    print(f"[{code}] {phrase}")
                continue
            dest = export_path(p.stem)
            with render(
                [(lang, refs[lang], s) for lang, s in parts], dest.parent
            ) as combined:
                if p.read_text("utf-8-sig").strip() != body:
                    raise ValueError("文稿发生变化，请重试")
                combined.replace(dest)
            history[str(relative)] = {
                "key": key,
                "export": str(dest),
                "languages": refs,
                "refs": {n: records[n]["key"] for n in refs.values()},
            }
            save(ledger, history)
            print("配音完成", dest, flush=True)
        except Exception as exc:
            errors += 1
            print("文稿待重试", relative, repr(exc))

    return errors
