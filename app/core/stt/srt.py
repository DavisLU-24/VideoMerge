"""SRT 字幕文件生成。"""

from __future__ import annotations

from app.core.stt.base import SubtitleSegment


def _ms_to_srt_time(ms: int) -> str:
    ms = max(0, ms)
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def segments_to_srt(segments: tuple[SubtitleSegment, ...]) -> str:
    lines: list[str] = []
    for i, seg in enumerate(segments, start=1):
        if not seg.text.strip():
            continue
        lines.append(str(i))
        lines.append(f"{_ms_to_srt_time(seg.start_ms)} --> {_ms_to_srt_time(seg.end_ms)}")
        lines.append(seg.text.strip())
        lines.append("")
    return "\n".join(lines).rstrip() + ("\n" if lines else "")
