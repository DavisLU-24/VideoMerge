"""抽音频、远程转写、写入 txt / srt。"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

from app.core.merger import _ffprobe_has_audio, ffprobe_format_duration_seconds
from app.core.stt.base import SubtitleSegment, TranscriptionResult
from app.core.stt.config_loader import PROVIDER_TENCENT, SttConfig, load_stt_config
from app.core.stt.factory import create_stt_provider
from app.core.stt.srt import segments_to_srt
from app.core.stt.tencent_asr import TENCENT_MAX_UPLOAD_BYTES
from app.utils.logger import LOG, run_subprocess


def transcribe_txt_path(video_path: Path) -> Path:
    return video_path.with_suffix(".txt")


def transcribe_srt_path(video_path: Path) -> Path:
    return video_path.with_suffix(".srt")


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


def extract_audio_mp3(ffmpeg_bin: str, video_path: Path, mp3_path: Path) -> None:
    video_path = video_path.expanduser().resolve()
    mp3_path = mp3_path.expanduser().resolve()
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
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
        "-c:a",
        "libmp3lame",
        "-b:a",
        "64k",
        str(mp3_path),
    ]
    proc = run_subprocess(argv)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"提取音频失败：{err or f'exit {proc.returncode}'}")


def split_audio_mp3(
    ffmpeg_bin: str,
    mp3_path: Path,
    out_dir: Path,
    *,
    max_bytes: int = TENCENT_MAX_UPLOAD_BYTES,
) -> list[Path]:
    """按大小上限切分 mp3，返回各段路径。"""
    mp3_path = mp3_path.resolve()
    size = mp3_path.stat().st_size
    if size <= max_bytes:
        return [mp3_path]

    duration = ffprobe_format_duration_seconds(ffmpeg_bin, mp3_path)
    if duration is None or duration <= 0:
        raise RuntimeError("无法获取音频时长，无法分段上传。")

    n_parts = max(2, math.ceil(size / max_bytes))
    segment_time = duration / n_parts
    pattern = str(out_dir / "part_%03d.mp3")
    argv = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(mp3_path),
        "-f",
        "segment",
        "-segment_time",
        str(segment_time),
        "-c",
        "copy",
        pattern,
    ]
    proc = run_subprocess(argv)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"音频分段失败：{err or f'exit {proc.returncode}'}")

    parts = sorted(out_dir.glob("part_*.mp3"))
    if not parts:
        raise RuntimeError("音频分段后未生成文件。")
    for p in parts:
        if p.stat().st_size > max_bytes:
            raise RuntimeError(
                f"分段仍超过 {max_bytes / (1024 * 1024):.1f} MB 上限，请缩短视频。"
            )
    return parts


def _merge_results(
    results: list[TranscriptionResult],
    offsets_ms: list[int],
) -> TranscriptionResult:
    texts: list[str] = []
    all_segments: list[SubtitleSegment] = []
    for result, offset in zip(results, offsets_ms):
        if result.text:
            texts.append(result.text.strip())
        for seg in result.segments:
            all_segments.append(
                SubtitleSegment(
                    start_ms=seg.start_ms + offset,
                    end_ms=seg.end_ms + offset,
                    text=seg.text,
                )
            )
    return TranscriptionResult(text="\n".join(texts), segments=tuple(all_segments))


def _transcribe_audio_file(
    provider,
    audio_path: Path,
    *,
    want_timestamps: bool,
    ffprobe_bin: str,
) -> tuple[TranscriptionResult, int]:
    duration_sec = ffprobe_format_duration_seconds(ffprobe_bin, audio_path) or 0.0
    result = provider.transcribe(audio_path, want_timestamps=want_timestamps)
    return result, int(duration_sec * 1000)


def transcribe_video_to_txt(
    video_path: Path,
    *,
    ffmpeg_bin: str,
    ffprobe_bin: str,
    config_path: Path,
    txt_path: Path | None = None,
    export_srt: bool | None = None,
) -> Path:
    video_path = video_path.expanduser().resolve()
    if not video_path.is_file():
        raise FileNotFoundError(f"视频不存在：{video_path}")

    out_txt = (txt_path or transcribe_txt_path(video_path)).expanduser().resolve()
    config = load_stt_config(config_path)
    want_srt = config.export_srt if export_srt is None else export_srt
    if want_srt and config.provider != PROVIDER_TENCENT:
        LOG.warning("当前提供商不支持时间轴，将仅生成 txt。")
        want_srt = False
    want_timestamps = want_srt

    provider = create_stt_provider(config)

    if not _ffprobe_has_audio(ffprobe_bin, video_path):
        LOG.info("未检测到音轨，跳过转写：%s", video_path)
        raise RuntimeError("未检测到音轨，已跳过转写。")

    max_bytes = int(min(config.max_upload_mb * 1024 * 1024, TENCENT_MAX_UPLOAD_BYTES))

    with tempfile.TemporaryDirectory(prefix="videomerge_stt_") as tmp:
        LOG.info("提取音频：%s", video_path)
        if config.provider == PROVIDER_TENCENT:
            audio_path = Path(tmp) / "audio.mp3"
            extract_audio_mp3(ffmpeg_bin, video_path, audio_path)
            parts = split_audio_mp3(ffmpeg_bin, audio_path, Path(tmp), max_bytes=max_bytes)
        else:
            audio_path = Path(tmp) / "audio.wav"
            extract_audio_wav(ffmpeg_bin, video_path, audio_path)
            size_mb = audio_path.stat().st_size / (1024 * 1024)
            if size_mb > config.max_upload_mb:
                raise RuntimeError(
                    f"音频过大 ({size_mb:.1f} MB)，超过配置上限 {config.max_upload_mb} MB。"
                )
            parts = [audio_path]

        results: list[TranscriptionResult] = []
        offsets_ms: list[int] = []
        cursor_ms = 0
        LOG.info("调用远程 API 转写（%d 段）…", len(parts))
        for i, part in enumerate(parts):
            LOG.debug("转写分段 %d/%d: %s", i + 1, len(parts), part.name)
            result, dur_ms = _transcribe_audio_file(
                provider,
                part,
                want_timestamps=want_timestamps,
                ffprobe_bin=ffprobe_bin,
            )
            results.append(result)
            offsets_ms.append(cursor_ms)
            cursor_ms += dur_ms

        merged = _merge_results(results, offsets_ms)

    out_txt.parent.mkdir(parents=True, exist_ok=True)
    text = merged.text + ("\n" if merged.text and not merged.text.endswith("\n") else "")
    out_txt.write_text(text, encoding="utf-8")
    LOG.info("已写入转写文本：%s", out_txt)

    if want_srt and merged.segments:
        srt_path = transcribe_srt_path(video_path)
        srt_path.write_text(segments_to_srt(merged.segments), encoding="utf-8")
        LOG.info("已写入字幕文件：%s", srt_path)

    return out_txt
