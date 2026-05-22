"""通过 FFmpeg 合并视频：concat copy，可选第二阶段仅对音频做增益（视频 copy）。"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Iterable

from app.core.progress_ffmpeg import (
    ProgressCallback,
    estimate_eta_seconds,
    parse_progress_out_time_seconds,
)

from app.core.config import (
    AUDIO_BITRATE,
    AUDIO_ENCODER,
    DEFAULT_AUDIO_GAIN_DB,
    FFMPEG_BIN,
    FFPROBE_BIN,
)
from app.utils.logger import LOG


def _escape_concat_path(path: Path) -> str:
    s = path.resolve().as_posix()
    return s.replace("'", "'\\''")


def build_concat_list_content(paths: Iterable[Path]) -> str:
    lines = []
    for p in paths:
        lines.append(f"file '{_escape_concat_path(p)}'")
    return "\n".join(lines) + "\n"


def volume_filter_arg(gain_db: float) -> str:
    """FFmpeg volume 滤镜参数（分贝）。"""
    return f"{float(gain_db)}dB"


def _run_ffmpeg_merge(argv: list[str]) -> tuple[int, str]:
    """
    运行 FFmpeg：stdout 丢弃、stderr 写入临时文件，避免 PIPE 缓冲区塞满导致进程假死；
    Windows 下使用 CREATE_NO_WINDOW，减少控制台/杀软干扰。
    """
    err_fd, err_path_str = tempfile.mkstemp(prefix="fferr_", suffix=".txt", text=False)
    os.close(err_fd)
    err_path = Path(err_path_str)
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NO_WINDOW
    try:
        with err_path.open("wb") as errf:
            proc = subprocess.run(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=errf,
                check=False,
                creationflags=creationflags,
            )
        text = err_path.read_text(encoding="utf-8", errors="replace").strip()
        return proc.returncode, text
    finally:
        try:
            err_path.unlink(missing_ok=True)
        except OSError:
            pass


def _popen_creationflags() -> int:
    return subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def ffprobe_format_duration_seconds(ffprobe_bin: str, path: Path) -> float | None:
    argv = [
        ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    proc = subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
        creationflags=_popen_creationflags(),
    )
    if proc.returncode != 0:
        return None
    try:
        return float((proc.stdout or "").strip())
    except ValueError:
        return None


def ffprobe_sum_input_durations(ffprobe_bin: str, paths: list[Path]) -> float | None:
    total = 0.0
    for p in paths:
        d = ffprobe_format_duration_seconds(ffprobe_bin, p)
        if d is None or d <= 0:
            return None
        total += d
    return total


def _argv_ffmpeg_with_progress(
    ffmpeg_bin: str,
    progress_path: Path,
    tail_argv: list[str],
) -> list[str]:
    return [
        ffmpeg_bin,
        "-nostats",
        "-progress",
        str(progress_path.resolve().as_posix()),
        *tail_argv,
    ]


def _run_ffmpeg_with_progress(
    argv: list[str],
    *,
    progress_path: Path,
    duration_sec: float | None,
    phase_label: str,
    on_progress: ProgressCallback | None,
) -> tuple[int, str]:
    progress_path.unlink(missing_ok=True)
    err_fd, err_path_str = tempfile.mkstemp(prefix="fferr_", suffix=".txt", text=False)
    os.close(err_fd)
    err_path = Path(err_path_str)
    try:
        with err_path.open("wb") as err_fh:
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=err_fh,
                creationflags=_popen_creationflags(),
            )
            start = time.monotonic()
            if on_progress:
                on_progress(phase_label, 0.0 if duration_sec else None, None)
            while True:
                ret = proc.poll()
                try:
                    txt = progress_path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    txt = ""
                cur = parse_progress_out_time_seconds(txt)
                elapsed = time.monotonic() - start
                if on_progress:
                    if duration_sec and duration_sec > 0 and cur is not None:
                        ratio = min(1.0, max(0.0, cur / duration_sec))
                        eta = estimate_eta_seconds(
                            elapsed_sec=elapsed,
                            current_sec=cur,
                            total_sec=duration_sec,
                        )
                        on_progress(phase_label, ratio, eta)
                    elif duration_sec and duration_sec > 0:
                        on_progress(phase_label, 0.0, None)
                    else:
                        on_progress(phase_label, None, None)
                if ret is not None:
                    break
                time.sleep(0.2)
            code = ret if ret is not None else proc.wait()
        text = err_path.read_text(encoding="utf-8", errors="replace").strip()
        if on_progress and code == 0:
            on_progress(phase_label, 1.0, 0.0)
        return code, text
    finally:
        try:
            err_path.unlink(missing_ok=True)
        except OSError:
            pass
        try:
            progress_path.unlink(missing_ok=True)
        except OSError:
            pass


def _ffprobe_has_audio(ffprobe_bin: str, media_path: Path) -> bool:
    argv = [
        ffprobe_bin,
        "-v",
        "error",
        "-select_streams",
        "a",
        "-show_entries",
        "stream=index",
        "-of",
        "csv=p=0",
        str(media_path),
    ]
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
        creationflags=creationflags,
    )
    if proc.returncode != 0:
        return True
    return bool((proc.stdout or "").strip())


def _build_audio_boost_argv(
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    *,
    gain_db: float,
) -> list[str]:
    return [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(input_path),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-c:v",
        "copy",
        "-c:a",
        AUDIO_ENCODER,
        "-b:a",
        AUDIO_BITRATE,
        "-af",
        f"volume={volume_filter_arg(gain_db)}",
        str(output_path),
    ]


def merge_with_concat_copy(
    paths: list[Path],
    output_file: Path,
    *,
    ffmpeg_bin: str = FFMPEG_BIN,
    ffprobe_bin: str = FFPROBE_BIN,
    boost_audio: bool = True,
    gain_db: float | None = None,
    on_progress: ProgressCallback | None = None,
) -> None:
    if not paths:
        raise ValueError("至少需要 1 个视频文件")

    output_file = output_file.expanduser().resolve()
    output_file.parent.mkdir(parents=True, exist_ok=True)

    gain = float(DEFAULT_AUDIO_GAIN_DB if gain_db is None else gain_db)

    content = build_concat_list_content(paths)

    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".txt",
        prefix="videomerge_concat_",
        delete=False,
        encoding="utf-8",
        newline="\n",
    ) as tmp:
        tmp.write(content)
        list_path = Path(tmp.name)

    token = uuid.uuid4().hex[:12]
    stage_a = output_file.parent / f".videomerge_concat_{token}{output_file.suffix}"
    stage_b = output_file.parent / f".videomerge_boost_{token}{output_file.suffix}"
    prog_a = output_file.parent / f".vm_prog_{token}_a.txt"
    prog_b = output_file.parent / f".vm_prog_{token}_b.txt"

    def _cleanup_stage_files() -> None:
        for p in (stage_a, stage_b):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass

    def _cleanup_prog_files() -> None:
        for p in (prog_a, prog_b):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass

    try:
        tail_concat = [
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_path),
            "-c",
            "copy",
            str(stage_a),
        ]
        if on_progress is not None:
            dur_inputs = ffprobe_sum_input_durations(ffprobe_bin, paths)
            argv_concat = _argv_ffmpeg_with_progress(ffmpeg_bin, prog_a, tail_concat)
            code_a, err_a = _run_ffmpeg_with_progress(
                argv_concat,
                progress_path=prog_a,
                duration_sec=dur_inputs,
                phase_label="拼接片段",
                on_progress=on_progress,
            )
        else:
            argv_concat = [ffmpeg_bin, *tail_concat]
            code_a, err_a = _run_ffmpeg_merge(argv_concat)
        if code_a != 0:
            LOG.error("FFmpeg 合并失败 (exit %s): %s", code_a, err_a)
            detail = f"\n\nFFmpeg 输出:\n{err_a}" if err_a else ""
            raise RuntimeError(
                "FFmpeg 合并失败。各段编码/容器需兼容才能使用 -c copy；"
                "请检查源文件是否一致。"
                f"{detail}"
            ) from None

        if not boost_audio:
            try:
                os.replace(stage_a, output_file)
            except OSError:
                shutil.move(str(stage_a), str(output_file))
            return

        if not _ffprobe_has_audio(ffprobe_bin, stage_a):
            LOG.info("未检测到音轨，跳过音量增强，输出为 concat 结果。")
            try:
                os.replace(stage_a, output_file)
            except OSError:
                shutil.move(str(stage_a), str(output_file))
            return

        full_boost = _build_audio_boost_argv(
            ffmpeg_bin, stage_a, stage_b, gain_db=gain
        )
        if on_progress is not None:
            dur_boost = ffprobe_format_duration_seconds(ffprobe_bin, stage_a)
            tail_boost = full_boost[1:]
            argv_boost = _argv_ffmpeg_with_progress(ffmpeg_bin, prog_b, tail_boost)
            code_b, err_b = _run_ffmpeg_with_progress(
                argv_boost,
                progress_path=prog_b,
                duration_sec=dur_boost,
                phase_label="音量增强",
                on_progress=on_progress,
            )
        else:
            code_b, err_b = _run_ffmpeg_merge(full_boost)
        if code_b == 0:
            try:
                os.replace(stage_b, output_file)
            except OSError:
                shutil.move(str(stage_b), str(output_file))
            return

        LOG.warning(
            "音量增强失败 (exit %s)，已输出未增强的合并结果。stderr: %s",
            code_b,
            err_b,
        )
        try:
            os.replace(stage_a, output_file)
        except OSError:
            shutil.move(str(stage_a), str(output_file))
    finally:
        try:
            list_path.unlink(missing_ok=True)
        except OSError:
            pass
        _cleanup_prog_files()
        _cleanup_stage_files()
