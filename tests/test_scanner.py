import os
import time
from pathlib import Path

from app.core.scanner import collect_video_paths


def test_collect_sorts_by_mtime_ascending(tmp_path: Path) -> None:
    a = tmp_path / "a.mp4"
    b = tmp_path / "b.mp4"
    c = tmp_path / "c.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"xx")
    c.write_bytes(b"xxx")
    t0 = time.time() - 3000
    t1 = time.time() - 2000
    t2 = time.time() - 1000
    os.utime(b, (t0, t0))
    os.utime(c, (t1, t1))
    os.utime(a, (t2, t2))

    paths = collect_video_paths([tmp_path], recursive=False)
    assert paths == [b.resolve(), c.resolve(), a.resolve()]


def test_collect_skips_non_video(tmp_path: Path) -> None:
    v = tmp_path / "v.mp4"
    v.write_bytes(b"data")
    txt = tmp_path / "nope.txt"
    txt.write_text("x", encoding="utf-8")
    paths = collect_video_paths([tmp_path])
    assert paths == [v.resolve()]


def test_collect_dedupes_paths(tmp_path: Path) -> None:
    v = tmp_path / "v.mp4"
    v.write_bytes(b"d")
    paths = collect_video_paths([v, v])
    assert paths == [v.resolve()]
