"""Check dependencies using the same interpreter as the CLI."""

import shutil
import sys
from importlib.util import find_spec


def check():
    print("Python", sys.executable)
    missing = []
    for module, package in [
        ("lingua", "lingua-language-detector"),
        ("mlx_audio", "mlx-audio"),
        ("mlx_whisper", "mlx-whisper"),
        ("soundfile", "soundfile"),
        ("numpy", "numpy"),
    ]:
        if find_spec(module) is None:
            missing.append(package)
    if missing:
        print("缺少依赖，请运行", sys.executable, "-m pip install", *missing)
    else:
        from .language import detector

        detector()
        print("语言检测器已加载")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("缺少 FFmpeg，请运行 brew install ffmpeg")
    return int(bool(missing) or not ffmpeg)
