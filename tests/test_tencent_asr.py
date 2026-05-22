import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.core.stt.config_loader import SttConfig
from app.core.stt.tencent_asr import TencentAsrProvider


def _tencent_config() -> SttConfig:
    return SttConfig(
        provider="tencent_asr",
        export_srt=False,
        max_upload_mb=5,
        providers={},
        secret_id="AKID",
        secret_key="SECRET",
        region="ap-shanghai",
        engine_model_type="16k_zh",
    )


def test_tencent_parse_result_detail(tmp_path: Path) -> None:
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"\x00" * 100)

    mock_create_resp = MagicMock()
    mock_create_resp.Data.TaskId = 12345

    mock_status_resp = MagicMock()
    mock_status_resp.Data.Status = 2
    mock_status_resp.Data.Result = ""
    mock_status_resp.Data.ResultDetail = json.dumps(
        [
            {"FinalSentence": "第一句", "StartMs": 0, "EndMs": 1000},
            {"FinalSentence": "第二句", "StartMs": 1100, "EndMs": 2500},
        ]
    )

    mock_client = MagicMock()
    mock_client.CreateRecTask.return_value = mock_create_resp
    mock_client.DescribeTaskStatus.return_value = mock_status_resp

    with patch.object(TencentAsrProvider, "_client", return_value=mock_client):
        provider = TencentAsrProvider(_tencent_config())
        result = provider.transcribe(audio, want_timestamps=True)

    assert "第一句" in result.text
    assert len(result.segments) == 2
    assert result.segments[1].start_ms == 1100
