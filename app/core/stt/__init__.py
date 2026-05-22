"""远程语音识别（STT）。"""

from app.core.stt.config_loader import (
    SttConfig,
    load_default_stt_dict,
    load_stt_config,
    save_stt_config_from_dict,
    validate_stt_config,
)
from app.core.stt.service import transcribe_txt_path, transcribe_video_to_txt

__all__ = [
    "SttConfig",
    "load_default_stt_dict",
    "load_stt_config",
    "save_stt_config_from_dict",
    "validate_stt_config",
    "transcribe_txt_path",
    "transcribe_video_to_txt",
]
