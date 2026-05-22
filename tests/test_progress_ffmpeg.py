from app.core.progress_ffmpeg import (
    estimate_eta_seconds,
    parse_progress_out_time_seconds,
)


def test_parse_progress_prefers_us() -> None:
    text = "foo=1\nout_time_us=2000000\n"
    assert parse_progress_out_time_seconds(text) == 2.0


def test_parse_progress_ms_fallback() -> None:
    text = "out_time_ms=3500\n"
    assert parse_progress_out_time_seconds(text) == 3.5


def test_estimate_eta_basic() -> None:
    eta = estimate_eta_seconds(
        elapsed_sec=5.0,
        current_sec=5.0,
        total_sec=10.0,
    )
    assert eta is not None
    assert 4.9 < eta < 5.1
