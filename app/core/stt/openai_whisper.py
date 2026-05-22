"""OpenAI 兼容 Whisper 远程转写 API。"""

from __future__ import annotations

from pathlib import Path

import httpx

from app.core.stt.base import TranscriptionResult
from app.core.stt.config_loader import SttConfig


class OpenAIWhisperApiProvider:
    def __init__(self, config: SttConfig) -> None:
        self._config = config

    def transcribe(self, audio_path: Path, *, want_timestamps: bool = False) -> TranscriptionResult:
        del want_timestamps
        url = f"{self._config.api_base.rstrip('/')}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self._config.api_key}"}
        data: dict[str, str] = {"model": self._config.model}
        if self._config.language:
            data["language"] = self._config.language

        with audio_path.open("rb") as f:
            files = {"file": (audio_path.name, f, "audio/wav")}
            with httpx.Client(timeout=httpx.Timeout(300.0, connect=30.0)) as client:
                resp = client.post(url, headers=headers, data=data, files=files)

        if resp.status_code >= 400:
            detail = resp.text.strip() or resp.reason_phrase
            raise RuntimeError(f"转写 API 失败 (HTTP {resp.status_code}): {detail}")

        text = _parse_response_text(resp)
        return TranscriptionResult(text=text)


def _parse_response_text(resp: httpx.Response) -> str:
    content_type = (resp.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        payload = resp.json()
        if isinstance(payload, dict):
            if "text" in payload:
                return str(payload["text"]).strip()
            if "result" in payload:
                return str(payload["result"]).strip()
        raise RuntimeError(f"无法解析 API 响应 JSON: {payload!r}")
    return resp.text.strip()
