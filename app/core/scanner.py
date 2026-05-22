"""扫描与按修改时间排序视频文件。"""

from __future__ import annotations

import os
from pathlib import Path

from app.core.config import VIDEO_EXTENSIONS


def _is_video_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS


def collect_video_paths(
    sources: list[Path],
    *,
    recursive: bool = False,
) -> list[Path]:
    """
    展开目录与文件路径，过滤视频扩展名，按 st_mtime 升序排序。
    """
    out: list[Path] = []
    for src in sources:
        p = src.expanduser().resolve()
        if not p.exists():
            continue
        if p.is_file():
            if _is_video_file(p):
                out.append(p)
        elif p.is_dir():
            if recursive:
                for root, _, files in os.walk(p):
                    for name in files:
                        fp = Path(root) / name
                        if _is_video_file(fp):
                            out.append(fp.resolve())
            else:
                for child in p.iterdir():
                    if _is_video_file(child):
                        out.append(child.resolve())

    seen: set[Path] = set()
    unique: list[Path] = []
    for item in out:
        if item not in seen:
            seen.add(item)
            unique.append(item)

    unique.sort(key=lambda x: x.stat().st_mtime)
    return unique
