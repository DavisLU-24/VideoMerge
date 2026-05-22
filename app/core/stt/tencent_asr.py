"""腾讯云录音文件识别（CreateRecTask + DescribeTaskStatus）。"""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path

from app.core.stt.base import SubtitleSegment, TranscriptionResult
from app.core.stt.config_loader import SttConfig
from app.utils.logger import LOG

TENCENT_MAX_UPLOAD_BYTES = int(4.5 * 1024 * 1024)
POLL_INTERVAL_SEC = 3.0
POLL_TIMEOUT_SEC = 1800.0


class TencentAsrProvider:
    def __init__(self, config: SttConfig) -> None:
        self._config = config

    def transcribe(self, audio_path: Path, *, want_timestamps: bool = False) -> TranscriptionResult:
        audio_path = audio_path.expanduser().resolve()
        data = audio_path.read_bytes()
        if len(data) > TENCENT_MAX_UPLOAD_BYTES:
            raise RuntimeError(
                f"音频段过大 ({len(data) / (1024 * 1024):.1f} MB)，超过腾讯云单段 5MB 限制。"
            )
        b64 = base64.b64encode(data).decode("ascii")
        task_id = self._create_task(b64, len(data), want_timestamps=want_timestamps)
        return self._poll_task(task_id, want_timestamps=want_timestamps)

    def _client(self):
        from tencentcloud.common import credential
        from tencentcloud.asr.v20190614 import asr_client

        cred = credential.Credential(self._config.secret_id, self._config.secret_key)
        return asr_client.AsrClient(cred, self._config.region)

    def _create_task(self, b64_data: str, data_len: int, *, want_timestamps: bool) -> int:
        from tencentcloud.asr.v20190614 import models

        client = self._client()
        req = models.CreateRecTaskRequest()
        req.EngineModelType = self._config.engine_model_type
        req.ChannelNum = 1
        req.SourceType = 1
        req.Data = b64_data
        req.DataLen = data_len
        req.ResTextFormat = 3 if want_timestamps else 0
        resp = client.CreateRecTask(req)
        task_id = int(resp.Data.TaskId)
        LOG.debug("腾讯云 ASR 已提交任务: %s", task_id)
        return task_id

    def _poll_task(self, task_id: int, *, want_timestamps: bool) -> TranscriptionResult:
        from tencentcloud.asr.v20190614 import models

        client = self._client()
        deadline = time.monotonic() + POLL_TIMEOUT_SEC
        while time.monotonic() < deadline:
            req = models.DescribeTaskStatusRequest()
            req.TaskId = task_id
            resp = client.DescribeTaskStatus(req)
            status = int(resp.Data.Status)
            if status == 2:
                return self._parse_success(resp, want_timestamps=want_timestamps)
            if status == 3:
                err = getattr(resp.Data, "ErrorMsg", None) or "识别失败"
                raise RuntimeError(f"腾讯云 ASR 任务失败: {err}")
            time.sleep(POLL_INTERVAL_SEC)
        raise RuntimeError("腾讯云 ASR 轮询超时，请稍后重试。")

    def _parse_success(self, resp, *, want_timestamps: bool) -> TranscriptionResult:
        data = resp.Data
        result_text = (getattr(data, "Result", None) or "").strip()
        segments: list[SubtitleSegment] = []
        if want_timestamps:
            detail_raw = getattr(data, "ResultDetail", None)
            segments = _parse_result_detail(detail_raw)
            if segments and not result_text:
                result_text = "".join(s.text for s in segments)
        if not result_text and not segments:
            raise RuntimeError("腾讯云 ASR 返回空结果。")
        return TranscriptionResult(text=result_text, segments=tuple(segments))


def _parse_result_detail(detail_raw) -> list[SubtitleSegment]:
    if detail_raw is None:
        return []
    if isinstance(detail_raw, str):
        try:
            detail_raw = json.loads(detail_raw)
        except json.JSONDecodeError:
            return []
    if not isinstance(detail_raw, list):
        return []
    segments: list[SubtitleSegment] = []
    for item in detail_raw:
        if not isinstance(item, dict):
            continue
        text = str(item.get("FinalSentence") or item.get("Text") or "").strip()
        if not text:
            continue
        start_ms = int(item.get("StartMs") or item.get("start_time") or 0)
        end_ms = int(item.get("EndMs") or item.get("end_time") or start_ms + 1000)
        segments.append(SubtitleSegment(start_ms=start_ms, end_ms=end_ms, text=text))
    return segments
