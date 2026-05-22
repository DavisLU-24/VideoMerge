import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.core.stt.base import TranscriptionResult
from app.core.stt.config_loader import SttConfig
from app.core.stt.openai_whisper import OpenAIWhisperApiProvider
from app.core.stt import service as stt_service


def test_openai_whisper_provider_parses_json(tmp_path: Path) -> None:
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF")
    cfg = SttConfig(
        provider="openai_whisper",
        api_base="https://api.example.com/v1",
        api_key="sk-test",
        model="whisper-1",
        language="zh",
        max_audio_mb=24,
    )

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "application/json"}
    mock_resp.json.return_value = {"text": "你好世界"}

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_resp

    with patch("app.core.stt.openai_whisper.httpx.Client", return_value=mock_client):
        provider = OpenAIWhisperApiProvider(cfg)
        result = provider.transcribe(audio)

    assert result.text == "你好世界"
    mock_client.post.assert_called_once()
    call_kwargs = mock_client.post.call_args.kwargs
    assert call_kwargs["headers"]["Authorization"] == "Bearer sk-test"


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
                "api_base": "https://api.example.com/v1",
                "api_key": "sk-test",
                "model": "whisper-1",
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
