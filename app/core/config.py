"""路径、FFmpeg 与视频扩展名配置。"""

from pathlib import Path

from app.utils.paths import application_dir, project_root, resolve_ffmpeg_binaries

PROJECT_ROOT = project_root()
DEFAULT_INPUT_DIR = PROJECT_ROOT / "input"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output"

FFMPEG_BIN, FFPROBE_BIN = resolve_ffmpeg_binaries()

STT_CONFIG_PATH = application_dir() / "stt_config.json"
STT_CONFIG_EXAMPLE_PATH = application_dir() / "stt_config.json.example"
DEFAULT_TRANSCRIBE_AFTER_MERGE = False

# 默认合并后做「仅音频」增益（视频轨仍为 copy）；关闭则全程 concat copy
DEFAULT_BOOST_AUDIO = True
DEFAULT_AUDIO_GAIN_DB = 6.0
AUDIO_ENCODER = "aac"
AUDIO_BITRATE = "192k"

VIDEO_EXTENSIONS = frozenset(
    {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".flv", ".mpeg", ".mpg"}
)
