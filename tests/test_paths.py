"""便携 FFmpeg 路径解析。"""

from __future__ import annotations

import sys

from app.utils import paths


def test_resolve_bundled_when_both_present(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(paths, "application_dir", lambda: tmp_path)
    ffmpeg_dir = tmp_path / "ffmpeg"
    ffmpeg_dir.mkdir()
    ext = ".exe" if sys.platform == "win32" else ""
    (ffmpeg_dir / f"ffmpeg{ext}").write_bytes(b"")
    (ffmpeg_dir / f"ffprobe{ext}").write_bytes(b"")

    ffmpeg_bin, ffprobe_bin = paths.resolve_ffmpeg_binaries()

    assert ffmpeg_bin == str(ffmpeg_dir / f"ffmpeg{ext}")
    assert ffprobe_bin == str(ffmpeg_dir / f"ffprobe{ext}")


def test_resolve_fallback_when_bundled_missing(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(paths, "application_dir", lambda: tmp_path)

    ffmpeg_bin, ffprobe_bin = paths.resolve_ffmpeg_binaries()

    assert ffmpeg_bin == "ffmpeg"
    assert ffprobe_bin == "ffprobe"


def test_resolve_fallback_when_only_ffmpeg_present(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(paths, "application_dir", lambda: tmp_path)
    ffmpeg_dir = tmp_path / "ffmpeg"
    ffmpeg_dir.mkdir()
    ext = ".exe" if sys.platform == "win32" else ""
    (ffmpeg_dir / f"ffmpeg{ext}").write_bytes(b"")

    ffmpeg_bin, ffprobe_bin = paths.resolve_ffmpeg_binaries()

    assert ffmpeg_bin == "ffmpeg"
    assert ffprobe_bin == "ffprobe"
