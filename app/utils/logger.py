"""日志、子进程与输出文件名。"""

from __future__ import annotations

import logging
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

LOG = logging.getLogger("VideoMergeApp")


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
    )


def default_merged_basename(prefix: str = "merged") -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{ts}.mp4"


def run_subprocess(
    argv: Sequence[str],
    *,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    LOG.debug("执行: %s", " ".join(argv))
    return subprocess.run(
        list(argv),
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=False,
    )


def check_ffmpeg_available(ffmpeg_bin: str) -> bool:
    try:
        proc = run_subprocess([ffmpeg_bin, "-version"])
    except FileNotFoundError:
        return False
    return proc.returncode == 0
