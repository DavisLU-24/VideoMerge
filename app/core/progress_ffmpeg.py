"""解析 FFmpeg -progress 输出与 ETA 估算。"""

from __future__ import annotations

from collections.abc import Callable


def parse_progress_out_time_seconds(progress_text: str) -> float | None:
    """从进度文件内容中解析当前输出时间（秒），优先 out_time_us，其次 out_time_ms。"""
    last_us: int | None = None
    last_ms: int | None = None
    for line in progress_text.splitlines():
        if line.startswith("out_time_us="):
            try:
                last_us = int(line.split("=", 1)[1].strip())
            except ValueError:
                continue
        elif line.startswith("out_time_ms="):
            try:
                last_ms = int(line.split("=", 1)[1].strip())
            except ValueError:
                continue
    if last_us is not None:
        return last_us / 1_000_000.0
    if last_ms is not None:
        return last_ms / 1000.0
    return None


def estimate_eta_seconds(
    *,
    elapsed_sec: float,
    current_sec: float,
    total_sec: float,
) -> float | None:
    """线性估算剩余秒数；信息不足时返回 None。"""
    if total_sec <= 0 or elapsed_sec <= 0:
        return None
    if current_sec <= 0:
        return None
    ratio = min(1.0, max(0.0, current_sec / total_sec))
    if ratio < 0.005:
        return None
    return max(0.0, elapsed_sec * (1.0 / ratio - 1.0))


def format_eta(seconds: float | None) -> str:
    if seconds is None:
        return "计算中…"
    if seconds < 0 or seconds > 86400 * 2:
        return "计算中…"
    s = int(round(seconds))
    if s < 60:
        return f"约 {s} 秒"
    m, sec = divmod(s, 60)
    if m < 60:
        return f"约 {m} 分 {sec} 秒"
    h, m2 = divmod(m, 60)
    return f"约 {h} 小时 {m2} 分"


ProgressCallback = Callable[[str, float | None, float | None], None]
