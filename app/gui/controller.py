"""GUI 与核心逻辑之间的协调。"""

from __future__ import annotations

import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from app.core.config import FFMPEG_BIN, FFPROBE_BIN, STT_CONFIG_PATH
from app.gui.stt_settings import open_stt_settings_dialog, prompt_stt_settings_if_needed
from app.core.merger import merge_with_concat_copy
from app.core.scanner import collect_video_paths
from app.core.stt import transcribe_txt_path, validate_stt_config
from app.core.stt.config_loader import PROVIDER_TENCENT, load_stt_config
from app.core.stt.service import transcribe_srt_path
from app.gui import widgets
from app.gui.window import MainWindow
from app.utils.filename import resolve_output_basename
from app.utils.logger import (
    LOG,
    check_ffmpeg_available,
    default_merged_basename,
    setup_logging,
)
from app.utils.paths import bundled_ffmpeg_dir


def _subprocess_creationflags() -> int:
    return subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


class MergeController:
    """维护待合并路径列表，并触发扫描排序与 FFmpeg 合并。"""

    def __init__(self, view: MainWindow) -> None:
        self._view = view
        self._paths: list[Path] = []
        self.refresh_stt_config_status()
        self._job_lock = threading.Lock()
        self._stt_lock = threading.Lock()
        self._active_output_keys: set[Path] = set()
        self._active_transcribe_keys: set[Path] = set()
        self._running_merge_count = 0
        self._running_transcribe_count = 0

    @property
    def paths(self) -> list[Path]:
        return self._paths

    def refresh_list(self) -> None:
        sorted_paths = collect_video_paths(self._paths, recursive=False)
        self._paths.clear()
        self._paths.extend(sorted_paths)
        self._view.fill_listbox(self._paths)

    def add_paths(self, new: list[Path]) -> None:
        for p in new:
            if p not in self._paths:
                self._paths.append(p)
        self.refresh_list()

    def clear(self) -> None:
        self._paths.clear()
        self._view.fill_listbox([])

    def browse_output_dir(self) -> None:
        picked = widgets.pick_output_directory(
            self._view.root,
            self._view.output_dir.get(),
        )
        if picked:
            self._view.output_dir.set(picked)

    def refresh_output_name(self) -> None:
        self._view.output_filename.set(default_merged_basename())

    def _apply_running_status(self) -> None:
        merge_n = self._running_merge_count
        stt_n = self._running_transcribe_count
        if merge_n <= 0 and stt_n <= 0:
            self._view.set_status("就绪")
            return
        parts: list[str] = []
        if merge_n > 0:
            parts.append(f"合并进行中: {merge_n}")
        if stt_n > 0:
            parts.append(f"转写进行中: {stt_n}")
        hint = "（合并与转写可并行，勿对同一输出文件重复合并）"
        self._view.set_status(" | ".join(parts) + hint)

    def _validate_transcribe_config(self) -> str | None:
        return validate_stt_config(STT_CONFIG_PATH)

    def refresh_stt_config_status(self) -> None:
        err = validate_stt_config(STT_CONFIG_PATH)
        if err is None:
            try:
                cfg = load_stt_config(STT_CONFIG_PATH)
                name = "腾讯云" if cfg.provider == PROVIDER_TENCENT else "OpenAI 兼容"
            except (OSError, ValueError):
                name = "已配置"
            self._view.set_stt_config_status(
                f"转写 API：{name} 已配置（可在「转写 API 设置…」中修改）"
            )
        else:
            self._view.set_stt_config_status(f"转写 API：未配置 — {err}")

    def open_stt_settings(self) -> None:
        dlg = open_stt_settings_dialog(
            self._view.root,
            on_saved=self.refresh_stt_config_status,
        )
        self._view.root.wait_window(dlg)

    def spawn_transcribe_subprocess(self, video_path: Path) -> bool:
        """在独立子进程中启动远程转写；成功启动返回 True。"""
        video_path = video_path.expanduser().resolve()
        txt_path = transcribe_txt_path(video_path)

        with self._stt_lock:
            if video_path in self._active_transcribe_keys:
                LOG.warning("已有转写任务进行中，跳过: %s", video_path)
                return False
            self._active_transcribe_keys.add(video_path)
            self._running_transcribe_count += 1

        self._apply_running_status()

        cmd = [
            sys.executable,
            "-m",
            "app.transcribe_worker",
            "--video",
            str(video_path),
            "--ffmpeg",
            FFMPEG_BIN,
            "--ffprobe",
            FFPROBE_BIN,
            "--config",
            str(STT_CONFIG_PATH.resolve()),
            "--txt",
            str(txt_path),
        ]
        if self._view.export_srt.get():
            cmd.append("--export-srt")

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_subprocess_creationflags(),
            )
        except OSError as e:
            LOG.exception("无法启动转写子进程")
            self._transcribe_finished(video_path, ok=False, detail=str(e))
            return False

        def wait_proc() -> None:
            exit_code = proc.wait()
            ok = exit_code == 0
            detail = None if ok else f"转写子进程退出码 {exit_code}"
            self._view.root.after(
                0,
                lambda vp=video_path, o=ok, d=detail: self._transcribe_finished(vp, ok=o, detail=d),
            )

        threading.Thread(target=wait_proc, daemon=True).start()
        return True

    def _transcribe_finished(self, video_path: Path, *, ok: bool, detail: str | None) -> None:
        with self._stt_lock:
            self._active_transcribe_keys.discard(video_path)
            self._running_transcribe_count = max(0, self._running_transcribe_count - 1)

        self._apply_running_status()

        txt_path = transcribe_txt_path(video_path)
        if ok:
            LOG.info("转写完成: %s", txt_path)
            self._view.set_status(f"转写完成: {txt_path.name}")
        else:
            LOG.error("转写失败 (%s): %s", video_path, detail or "未知错误")
            self._view.set_status(f"转写失败: {video_path.name} — {detail or '未知错误'}")

    def merge_async(self) -> None:
        self.refresh_list()
        if not self._paths:
            messagebox.showwarning("提示", "请先添加至少一个视频文件。", parent=self._view.root)
            return

        want_transcribe = self._view.transcribe_after_merge.get()
        if want_transcribe:
            if not prompt_stt_settings_if_needed(self._view.root, STT_CONFIG_PATH):
                return
            self.refresh_stt_config_status()

        out_base = Path(self._view.output_dir.get().strip() or ".").expanduser().resolve()
        basename, name_err = resolve_output_basename(self._view.output_filename.get())
        if name_err:
            messagebox.showerror("文件名无效", name_err, parent=self._view.root)
            return

        out_path = (out_base / basename).resolve()
        job_key = out_path

        with self._job_lock:
            if job_key in self._active_output_keys:
                messagebox.showwarning(
                    "提示",
                    "已有任务正在写入该输出文件，请更换文件名或等待该任务结束。",
                    parent=self._view.root,
                )
                return
            self._active_output_keys.add(job_key)
            self._running_merge_count += 1

        self._apply_running_status()

        to_merge = list(self._paths)

        def work() -> None:
            result_path: Path | None = None
            err_msg: str | None = None
            do_transcribe = want_transcribe

            def progress_cb(phase: str, ratio: float | None, eta: float | None) -> None:
                self._view.root.after(
                    0,
                    lambda p=phase, r=ratio, e=eta: self._view.set_merge_progress(p, r, e),
                )

            try:
                merge_with_concat_copy(
                    to_merge,
                    out_path,
                    ffmpeg_bin=FFMPEG_BIN,
                    ffprobe_bin=FFPROBE_BIN,
                    boost_audio=not self._view.lossless_only.get(),
                    gain_db=None,
                    on_progress=progress_cb,
                )
                result_path = out_path
            except Exception as e:  # noqa: BLE001
                LOG.exception("合并失败")
                err_msg = str(e) or repr(e)
                do_transcribe = False
            finally:
                self._view.root.after(
                    0,
                    lambda rp=result_path, em=err_msg, jk=job_key, dt=do_transcribe: self._merge_finished(
                        rp, em, jk, dt
                    ),
                )

        threading.Thread(target=work, daemon=True).start()

    def _merge_finished(
        self,
        result_path: Path | None,
        err_msg: str | None,
        job_key: Path,
        do_transcribe: bool,
    ) -> None:
        with self._job_lock:
            self._active_output_keys.discard(job_key)
            self._running_merge_count = max(0, self._running_merge_count - 1)
            remaining_merge = self._running_merge_count

        self._apply_running_status()

        if remaining_merge == 0:
            self._view.hide_merge_progress()

        transcribe_started = False
        if result_path is not None and do_transcribe:
            transcribe_started = self.spawn_transcribe_subprocess(result_path)

        if result_path is not None:
            self._view.output_filename.set(default_merged_basename())
            msg = f"已写入:\n{result_path}"
            if transcribe_started:
                txt = transcribe_txt_path(result_path)
                msg += f"\n\n转写已在后台进行，完成后生成:\n{txt}"
                if self._view.export_srt.get():
                    msg += f"\n{transcribe_srt_path(result_path)}"
            messagebox.showinfo("完成", msg, parent=self._view.root)
        elif err_msg is not None:
            messagebox.showerror("失败", err_msg, parent=self._view.root)
        else:
            messagebox.showerror("失败", "合并未正常结束（未知原因）。", parent=self._view.root)


def run_application() -> None:
    setup_logging(verbose=False)
    root = widgets.make_root()

    if not check_ffmpeg_available(FFMPEG_BIN):
        ffmpeg_dir = bundled_ffmpeg_dir()
        messagebox.showerror(
            "错误",
            "未找到 ffmpeg。\n\n"
            "便携方式：将 ffmpeg.exe、ffprobe.exe（及依赖的 dll）放入：\n"
            f"{ffmpeg_dir}\n\n"
            "或安装 FFmpeg 并加入系统 PATH。",
            parent=root,
        )
        root.destroy()
        return

    view = MainWindow(root)
    ctrl = MergeController(view)

    view.btn_add_files.config(command=lambda: ctrl.add_paths(widgets.pick_video_files(root)))
    view.btn_add_folder.config(command=lambda: _add_folder(ctrl, root))
    view.btn_clear.config(command=ctrl.clear)
    view.btn_browse_out.config(command=ctrl.browse_output_dir)
    view.btn_refresh_name.config(command=ctrl.refresh_output_name)
    view.btn_merge.config(command=ctrl.merge_async)
    view.btn_stt_settings.config(command=ctrl.open_stt_settings)

    widgets.register_file_drop(view.main_frame, ctrl.add_paths)

    root.mainloop()


def _add_folder(ctrl: MergeController, parent: tk.Misc) -> None:
    folder = widgets.pick_video_folder(parent)
    if folder:
        ctrl.add_paths([folder])
