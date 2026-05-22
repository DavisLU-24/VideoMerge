"""项目根目录、程序目录与便携 FFmpeg 路径。"""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    """app/utils/paths.py → 项目根目录。"""
    return Path(__file__).resolve().parent.parent.parent


def application_dir() -> Path:
    """PyInstaller 打包后为 exe 所在目录；开发时为项目根目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return project_root()


def bundled_ffmpeg_dir() -> Path:
    """便携包内 FFmpeg 目录（与 exe 或 main.py 同级下的 ffmpeg/）。"""
    return application_dir() / "ffmpeg"


def _tool_filename(name: str) -> str:
    return f"{name}.exe" if sys.platform == "win32" else name


def resolve_ffmpeg_binaries() -> tuple[str, str]:
    """
    优先使用 application_dir/ffmpeg/ 下的 ffmpeg、ffprobe；
    否则回退到 PATH 中的命令名。
    """
    bundled = bundled_ffmpeg_dir()
    ffmpeg_path = bundled / _tool_filename("ffmpeg")
    ffprobe_path = bundled / _tool_filename("ffprobe")
    if ffmpeg_path.is_file() and ffprobe_path.is_file():
        return str(ffmpeg_path), str(ffprobe_path)
    return "ffmpeg", "ffprobe"
