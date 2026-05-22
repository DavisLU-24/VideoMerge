"""抽音频、远程转写、写入 txt。"""

from __future__ import annotations

import tempfile
from pathlib import Path

from app.core.merger import _ffprobe_has_audio
from app.core.stt.config_loader import SttConfig, load_stt_config
from app.core.stt.factory import create_stt_provider
from app.utils.logger import LOG, run_subprocess


def transcribe_txt_path(video_path: Path) -> Path:
    return video_path.with_suffix(".txt")


def extract_audio_wav(ffmpeg_bin: str, video_path: Path, wav_path: Path) -> None:
    video_path = video_path.expanduser().resolve()
    wav_path = wav_path.expanduser().resolve()
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(wav_path),
    ]
    proc = run_subprocess(argv)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"提取音频失败：{err or f'exit {proc.returncode}'}")


def _check_audio_size(wav_path: Path, max_audio_mb: float) -> None:
    size_mb = wav_path.stat().st_size / (1024 * 1024)
    if size_mb > max_audio_mb:
        raise RuntimeError(
            f"音频过大 ({size_mb:.1f} MB)，超过配置上限 {max_audio_mb} MB。"
            "请缩短视频或在 stt_config.json 中提高 max_audio_mb。"
        )


def transcribe_video_to_txt(
    video_path: Path,
    *,
    ffmpeg_bin: str,
    ffprobe_bin: str,
    config_path: Path,
    txt_path: Path | None = None,
) -> Path:
    video_path = video_path.expanduser().resolve()
    if not video_path.is_file():
        raise FileNotFoundError(f"视频不存在：{video_path}")

    out_txt = (txt_path or transcribe_txt_path(video_path)).expanduser().resolve()
    config = load_stt_config(config_path)
    provider = create_stt_provider(config)

    if not _ffprobe_has_audio(ffprobe_bin, video_path):
        LOG.info("未检测到音轨，跳过转写：%s", video_path)
        raise RuntimeError("未检测到音轨，已跳过转写。")

    with tempfile.TemporaryDirectory(prefix="videomerge_stt_") as tmp:
        wav_path = Path(tmp) / "audio.wav"
        LOG.info("提取音频：%s", video_path)
        extract_audio_wav(ffmpeg_bin, video_path, wav_path)
        _check_audio_size(wav_path, config.max_audio_mb)
        LOG.info("调用远程 API 转写…")
        result = provider.transcribe(wav_path)

    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_txt.write_text(result.text + ("\n" if result.text and not result.text.endswith("\n") else ""), encoding="utf-8")
    LOG.info("已写入转写文本：%s", out_txt)
    return out_txt
