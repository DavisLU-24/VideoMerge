"""按配置创建 STT 提供商。"""

from __future__ import annotations

from app.core.stt.base import SttProvider
from app.core.stt.config_loader import SttConfig
from app.core.stt.openai_whisper import OpenAIWhisperApiProvider


def create_stt_provider(config: SttConfig) -> SttProvider:
    if config.provider == "openai_whisper":
        return OpenAIWhisperApiProvider(config)
    raise ValueError(f"不支持的 STT provider: {config.provider}")
