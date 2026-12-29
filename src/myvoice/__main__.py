import argparse
import fcntl
from pathlib import Path

from .config import db, root
from .narration import narrate
from .references import ingest
from .samples import generate_samples
from .storage import read


def main():
    cli = argparse.ArgumentParser(description="MyVoice 单次增量导入")
    cli.add_argument(
        "--test", action="store_true", help="为缺少试听结果的样本生成测试音频"
    )
    cli.add_argument(
        "--require-text", action="store_true", help="缺少原文时等待，不使用 Whisper"
    )
    cli.add_argument(
        "--preview", action="store_true", help="导入后仅预览新文稿语言和参考选择"
    )
    cli.add_argument("--check", action="store_true", help="检查环境并退出")
    cli.add_argument(
        "--dialogue", type=Path, help="指定对话 TXT，读取同名 .voices.json"
    )
    cli.add_argument("--video", nargs="?", type=Path, const=Path("data/video"),
                     help="按配套 SRT 配音，指定 MP4 或目录，默认 data/video")
    args = cli.parse_args()
    if args.video and (args.dialogue or args.test or args.check):
        cli.error("--video 不能和 --dialogue、--test 或 --check 同用")
    if args.dialogue and (args.test or args.check):
        cli.error("--dialogue 不能与 --test 或 --check 同用")
    if args.check:
        from .check import check

        raise SystemExit(check())
    if args.preview and args.test:
        cli.error("请单独运行 --preview")
    root.mkdir(parents=True, exist_ok=True)
    with Path("data/.start.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("已有导入任务在运行")
        if args.video:
            from .video import video

            try:
                video(args.video, args.preview, args.require_text)
            except Exception as exc:
                raise SystemExit(f"视频配音失败: {exc}") from exc
            return
        if args.dialogue:
            from .dialogue import dialogue

            try:
                dialogue(args.dialogue, args.preview, args.require_text)
            except (OSError, ValueError, RuntimeError) as exc:
                raise SystemExit(f"对话失败: {exc}") from exc
            return
        records = read(db)
        done, errors = ingest(records, args.require_text)
        if args.test:
            errors += generate_samples(done, records)
        errors += narrate(done, records, args.preview)
        print("本次扫描结束，异常数", errors)
        raise SystemExit(int(errors > 0))


if __name__ == "__main__":
    main()
