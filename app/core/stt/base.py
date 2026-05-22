"""STT 提供商协议与结果类型。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class TranscriptionResult:
    text: str


class SttProvider(Protocol):
    def transcribe(self, audio_path: Path) -> TranscriptionResult:
        """将本地音频文件转写为文本。"""
        ...
