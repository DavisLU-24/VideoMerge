from pathlib import Path

from app.core.stt.service import transcribe_txt_path


def test_transcribe_txt_path_same_stem() -> None:
    video = Path("output/merged_20260101.mp4")
    assert transcribe_txt_path(video) == Path("output/merged_20260101.txt")
