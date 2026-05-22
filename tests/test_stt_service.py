import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.core.stt.base import SubtitleSegment, TranscriptionResult
from app.core.stt import service as stt_service


def test_transcribe_video_to_txt_writes_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    video = tmp_path / "out.mp4"
    video.write_bytes(b"fake")
    config_path = tmp_path / "stt_config.json"
    config_path.write_text(
        json.dumps(
            {
                "provider": "openai_whisper",
                "providers": {
                    "openai_whisper": {
                        "api_base": "https://api.example.com/v1",
                        "api_key": "sk-test",
                        "model": "whisper-1",
                    }
                },
                "max_upload_mb": 24,
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(stt_service, "_ffprobe_has_audio", lambda _b, _p: True)

    def _fake_extract(_ffmpeg: str, _video: Path, wav_path: Path) -> None:
        wav_path.write_bytes(b"\x00" * 128)

    monkeypatch.setattr(stt_service, "extract_audio_wav", _fake_extract)

    mock_provider = MagicMock()
    mock_provider.transcribe.return_value = TranscriptionResult(text="转写内容")
    monkeypatch.setattr(
        stt_service,
        "create_stt_provider",
        lambda _cfg: mock_provider,
    )

    out = stt_service.transcribe_video_to_txt(
        video,
        ffmpeg_bin="ffmpeg",
        ffprobe_bin="ffprobe",
        config_path=config_path,
    )
    assert out == tmp_path / "out.txt"
    assert out.read_text(encoding="utf-8") == "转写内容\n"


def test_transcribe_writes_srt_when_enabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    video = tmp_path / "out.mp4"
    video.write_bytes(b"fake")
    config_path = tmp_path / "stt_config.json"
    config_path.write_text(
        json.dumps(
            {
                "provider": "tencent_asr",
                "providers": {
                    "tencent_asr": {
                        "secret_id": "AKID",
                        "secret_key": "sec",
                        "region": "ap-shanghai",
                        "engine_model_type": "16k_zh",
                    }
                },
                "max_upload_mb": 5,
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(stt_service, "_ffprobe_has_audio", lambda _b, _p: True)
    monkeypatch.setattr(stt_service, "extract_audio_mp3", lambda *_a, **_k: None)
    monkeypatch.setattr(
        stt_service,
        "split_audio_mp3",
        lambda *_a, **_k: [tmp_path / "part.mp3"],
    )
    (tmp_path / "part.mp3").write_bytes(b"\x00" * 64)
    monkeypatch.setattr(
        stt_service,
        "ffprobe_format_duration_seconds",
        lambda _b, _p: 1.0,
    )

    mock_provider = MagicMock()
    mock_provider.transcribe.return_value = TranscriptionResult(
        text="你好",
        segments=(SubtitleSegment(0, 1000, "你好"),),
    )
    monkeypatch.setattr(stt_service, "create_stt_provider", lambda _cfg: mock_provider)

    stt_service.transcribe_video_to_txt(
        video,
        ffmpeg_bin="ffmpeg",
        ffprobe_bin="ffprobe",
        config_path=config_path,
        export_srt=True,
    )
    srt = tmp_path / "out.srt"
    assert srt.is_file()
    assert "你好" in srt.read_text(encoding="utf-8")
