"""STT 提供商协议与结果类型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class SubtitleSegment:
    start_ms: int
    end_ms: int
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    segments: tuple[SubtitleSegment, ...] = field(default_factory=tuple)


class SttProvider(Protocol):
    def transcribe(self, audio_path: Path, *, want_timestamps: bool = False) -> TranscriptionResult:
        """将本地音频文件转写为文本（单段，需已满足上传大小限制）。"""
        ...
