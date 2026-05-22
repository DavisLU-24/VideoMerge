from app.core.stt.base import SubtitleSegment
from app.core.stt.srt import segments_to_srt


def test_segments_to_srt() -> None:
    srt = segments_to_srt(
        (
            SubtitleSegment(start_ms=0, end_ms=1500, text="你好"),
            SubtitleSegment(start_ms=2000, end_ms=4000, text="世界"),
        )
    )
    assert "1\n" in srt
    assert "00:00:00,000 --> 00:00:01,500" in srt
    assert "你好" in srt
    assert "世界" in srt
