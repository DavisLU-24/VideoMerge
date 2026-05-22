"""GUI 与核心逻辑之间的协调。"""

from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from app.core.config import FFMPEG_BIN, FFPROBE_BIN
from app.core.merger import merge_with_concat_copy
from app.core.scanner import collect_video_paths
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


class MergeController:
    """维护待合并路径列表，并触发扫描排序与 FFmpeg 合并。"""

    def __init__(self, view: MainWindow) -> None:
        self._view = view
        self._paths: list[Path] = []
        self._job_lock = threading.Lock()
        self._active_output_keys: set[Path] = set()
        self._running_merge_count = 0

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
        n = self._running_merge_count
        if n <= 0:
            self._view.set_status("就绪")
        else:
            self._view.set_status(f"进行中合并任务: {n}（可同时发起新任务，勿与进行中任务写入同一文件）")

    def merge_async(self) -> None:
        self.refresh_list()
        if not self._paths:
            messagebox.showwarning("提示", "请先添加至少一个视频文件。", parent=self._view.root)
            return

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
            finally:
                self._view.root.after(
                    0,
                    lambda rp=result_path, em=err_msg, jk=job_key: self._merge_finished(rp, em, jk),
                )

        threading.Thread(target=work, daemon=True).start()

    def _merge_finished(
        self,
        result_path: Path | None,
        err_msg: str | None,
        job_key: Path,
    ) -> None:
        with self._job_lock:
            self._active_output_keys.discard(job_key)
            self._running_merge_count = max(0, self._running_merge_count - 1)
            remaining_jobs = self._running_merge_count

        self._apply_running_status()

        if remaining_jobs == 0:
            self._view.hide_merge_progress()

        if result_path is not None:
            self._view.output_filename.set(default_merged_basename())
            messagebox.showinfo("完成", f"已写入:\n{result_path}", parent=self._view.root)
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

    widgets.register_file_drop(view.main_frame, ctrl.add_paths)

    root.mainloop()


def _add_folder(ctrl: MergeController, parent: tk.Misc) -> None:
    folder = widgets.pick_video_folder(parent)
    if folder:
        ctrl.add_paths([folder])
