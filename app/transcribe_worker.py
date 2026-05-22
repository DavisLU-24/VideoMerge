"""
独立子进程入口：合并后对成片做远程 API 转写。

用法: python -m app.transcribe_worker --video PATH --ffmpeg BIN --config PATH [--ffprobe BIN] [--txt PATH]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.core.stt.service import transcribe_video_to_txt
from app.utils.logger import LOG, setup_logging
from app.utils.paths import resolve_ffmpeg_binaries


def main(argv: list[str] | None = None) -> int:
    setup_logging(verbose=False)
    parser = argparse.ArgumentParser(description="视频合并 — 远程 API 转写 worker")
    parser.add_argument("--video", required=True, help="成片视频路径")
    parser.add_argument("--ffmpeg", default=None, help="ffmpeg 可执行文件路径")
    parser.add_argument("--ffprobe", default=None, help="ffprobe 可执行文件路径")
    parser.add_argument("--config", required=True, help="stt_config.json 路径")
    parser.add_argument("--txt", default=None, help="输出 txt 路径（默认同名 .txt）")
    parser.add_argument(
        "--export-srt",
        action="store_true",
        help="同时生成 .srt（仅腾讯云支持时间轴）",
    )
    args = parser.parse_args(argv)

    ffmpeg_bin = args.ffmpeg
    ffprobe_bin = args.ffprobe
    if not ffmpeg_bin or not ffprobe_bin:
        resolved_ffmpeg, resolved_ffprobe = resolve_ffmpeg_binaries()
        ffmpeg_bin = ffmpeg_bin or resolved_ffmpeg
        ffprobe_bin = ffprobe_bin or resolved_ffprobe

    video_path = Path(args.video)
    config_path = Path(args.config)
    txt_path = Path(args.txt) if args.txt else None

    try:
        transcribe_video_to_txt(
            video_path,
            ffmpeg_bin=ffmpeg_bin,
            ffprobe_bin=ffprobe_bin,
            config_path=config_path,
            txt_path=txt_path,
            export_srt=args.export_srt,
        )
        return 0
    except Exception as e:  # noqa: BLE001
        LOG.error("转写失败: %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
