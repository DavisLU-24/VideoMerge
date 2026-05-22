"""按配置创建 STT 提供商。"""

from __future__ import annotations

from app.core.stt.base import SttProvider
from app.core.stt.config_loader import PROVIDER_OPENAI, PROVIDER_TENCENT, SttConfig
from app.core.stt.openai_whisper import OpenAIWhisperApiProvider
from app.core.stt.tencent_asr import TencentAsrProvider


def create_stt_provider(config: SttConfig) -> SttProvider:
    if config.provider == PROVIDER_OPENAI:
        return OpenAIWhisperApiProvider(config)
    if config.provider == PROVIDER_TENCENT:
        return TencentAsrProvider(config)
    raise ValueError(f"不支持的 STT provider: {config.provider}")
