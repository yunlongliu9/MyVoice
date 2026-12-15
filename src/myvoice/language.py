import re
from functools import lru_cache


@lru_cache(maxsize=1)
def detector():
    try:
        from lingua import Language, LanguageDetectorBuilder
    except ImportError as exc:
        import sys

        raise RuntimeError(
            f"语言检测器不可用，请执行 {sys.executable} -m pip install 'lingua-language-detector>=2,<3'"
        ) from exc

    return LanguageDetectorBuilder.from_languages(
        Language.CHINESE, Language.GERMAN, Language.ENGLISH
    ).build()


def detect(s):
    if not any(c.isalpha() for c in s):
        return None
    if re.search(r"[一-鿿]", s):
        return "zh"
    label = detector().detect_language_of(s)
    return label.iso_code_639_1.name.lower() if label else None


def _split(s, forced=None):
    units = []
    for line in s.splitlines():
        for sentence in re.split(r"(?<=[。！？])|(?<=[.!?])\s+", line.strip()):
            sentence = sentence.strip()
            if not sentence:
                continue
            lang = forced or detect(sentence)
            limit = 85 if lang == "zh" else 210
            while len(sentence) > limit:
                cut = max(sentence.rfind(x, 0, limit) for x in " ，、,；;：:") + 1
                if cut < limit // 3:
                    cut = limit
                units.append((lang, sentence[:cut].strip()))
                sentence = sentence[cut:].strip()
            if sentence:
                units.append((lang, sentence))
    fallback = next((l for l, _ in units if l), None)
    if not fallback:
        raise ValueError("没有可识别的正文")
    last = fallback
    for lang, part in units:
        last = lang or last
        yield last, part


def split_script(s):
    """Inline language tags override detection. Never synthesize markup."""
    forced = None
    start = 0
    produced = False
    for match in re.finditer(r"\[(/?)(de|zh|en)\]", s, re.I):
        slash, code = match.groups()
        code = code.lower()
        piece = s[start : match.start()].strip()
        if (slash and forced != code) or (not slash and forced):
            raise ValueError("语言标签不匹配或嵌套")
        if forced and not piece:
            raise ValueError("语言标签内缺少正文")
        if piece and any(ch.isalnum() for ch in piece):
            yield from _split(piece, forced)
            produced = True
        forced = None if slash else code
        start = match.end()
    if forced:
        raise ValueError(f"缺少 [/{forced}]")
    tail = s[start:].strip()
    if tail and any(ch.isalnum() for ch in tail):
        yield from _split(tail)
    elif not produced:
        raise ValueError("没有可识别的正文")
