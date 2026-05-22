"""主窗口布局。"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk

from app.core.config import (
    DEFAULT_BOOST_AUDIO,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_TRANSCRIBE_AFTER_MERGE,
)
from app.gui import widgets
from app.utils.logger import default_merged_basename


class MainWindow:
    """主界面：列表、输出目录、输出文件名、状态与按钮。"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("视频合并")
        root.geometry("720x580")

        self.output_dir = tk.StringVar(value=str(DEFAULT_OUTPUT_DIR.resolve()))
        self.output_filename = tk.StringVar(value=default_merged_basename())
        self.lossless_only = tk.BooleanVar(value=not DEFAULT_BOOST_AUDIO)
        self.transcribe_after_merge = tk.BooleanVar(value=DEFAULT_TRANSCRIBE_AFTER_MERGE)
        self.export_srt = tk.BooleanVar(value=False)
        self._status_text = tk.StringVar(value="就绪")

        main = tk.Frame(root, padx=10, pady=10)
        main.pack(fill=tk.BOTH, expand=True)
        self.main_frame = main

        ttk.Label(main, text=widgets.hint_text_for_drop_zone(), wraplength=680).pack(
            anchor=tk.W, pady=(0, 6)
        )

        list_frame, self.listbox = widgets.build_listbox_with_scrollbar(main)
        list_frame.pack(fill=tk.BOTH, expand=True)

        btn_row = ttk.Frame(main)
        btn_row.pack(fill=tk.X, pady=8)
        self.btn_add_files = ttk.Button(btn_row, text="添加文件…")
        self.btn_add_files.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_add_folder = ttk.Button(btn_row, text="添加文件夹…")
        self.btn_add_folder.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_clear = ttk.Button(btn_row, text="清空")
        self.btn_clear.pack(side=tk.LEFT)

        out_row = ttk.Frame(main)
        out_row.pack(fill=tk.X, pady=(4, 4))
        ttk.Label(out_row, text="输出目录:").pack(side=tk.LEFT)
        ttk.Entry(out_row, textvariable=self.output_dir).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=6
        )
        self.btn_browse_out = ttk.Button(out_row, text="浏览…")
        self.btn_browse_out.pack(side=tk.LEFT)

        name_row = ttk.Frame(main)
        name_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(name_row, text="输出文件名:").pack(side=tk.LEFT)
        ttk.Entry(name_row, textvariable=self.output_filename).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=6
        )
        self.btn_refresh_name = ttk.Button(name_row, text="时间戳命名")
        self.btn_refresh_name.pack(side=tk.LEFT)

        hint_name = ttk.Label(
            main,
            text="留空则每次合并自动用时间戳命名。可同时进行多个合并，请使用不同文件名。",
            wraplength=680,
            foreground="gray",
        )
        hint_name.pack(anchor=tk.W, pady=(0, 4))

        self.chk_lossless = ttk.Checkbutton(
            main,
            text="不增强音量（仅无损合并，全程 -c copy）",
            variable=self.lossless_only,
        )
        self.chk_lossless.pack(anchor=tk.W, pady=(0, 4))

        transcribe_row = ttk.Frame(main)
        transcribe_row.pack(fill=tk.X, pady=(0, 2))
        self.chk_transcribe = ttk.Checkbutton(
            transcribe_row,
            text="合并后转文字（生成同名 .txt）",
            variable=self.transcribe_after_merge,
        )
        self.chk_transcribe.pack(side=tk.LEFT)
        self.btn_stt_settings = ttk.Button(transcribe_row, text="转写 API 设置…")
        self.btn_stt_settings.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(
            main,
            text="转写耗时参考：10 分钟成片约 1～5 分钟（云端处理，视队列与网络而定）",
            wraplength=680,
            foreground="gray",
        ).pack(anchor=tk.W, pady=(0, 2))

        self.chk_export_srt = ttk.Checkbutton(
            main,
            text="同时生成字幕文件（.srt，软字幕，不重新编码视频；仅腾讯云）",
            variable=self.export_srt,
        )
        self.chk_export_srt.pack(anchor=tk.W, pady=(0, 4))

        self.stt_config_status = tk.StringVar(value="")
        ttk.Label(
            main,
            textvariable=self.stt_config_status,
            foreground="gray",
            wraplength=680,
        ).pack(anchor=tk.W, pady=(0, 4))

        self.status_line = ttk.Label(main, textvariable=self._status_text)
        self.status_line.pack(anchor=tk.W)

        self.progress_frame = ttk.Frame(main)
        self._progress_spinning = False
        self.merge_progress_label_var = tk.StringVar(value="")
        ttk.Label(self.progress_frame, textvariable=self.merge_progress_label_var).pack(
            anchor=tk.W,
        )
        self.merge_progress = ttk.Progressbar(
            self.progress_frame,
            maximum=100,
            mode="determinate",
            length=680,
        )
        self.merge_progress.pack(fill=tk.X, pady=(4, 0))

        self.btn_merge = ttk.Button(main, text="按修改时间合并")
        self.btn_merge.pack(anchor=tk.E, pady=(8, 0))

    def set_stt_config_status(self, text: str) -> None:
        self.stt_config_status.set(text)

    def set_status(self, text: str) -> None:
        self._status_text.set(text)
        self.root.update_idletasks()

    def set_merge_progress(
        self,
        phase: str,
        ratio: float | None,
        eta_seconds: float | None,
    ) -> None:
        from app.core.progress_ffmpeg import format_eta

        if not self.progress_frame.winfo_ismapped():
            self.progress_frame.pack(fill=tk.X, pady=(2, 6), after=self.status_line)

        eta_txt = format_eta(eta_seconds)
        if ratio is None:
            self.merge_progress.config(mode="indeterminate")
            if not self._progress_spinning:
                self.merge_progress.start(14)
                self._progress_spinning = True
            self.merge_progress_label_var.set(f"{phase}  …  预计剩余: {eta_txt}")
        else:
            if self._progress_spinning:
                try:
                    self.merge_progress.stop()
                except tk.TclError:
                    pass
                self._progress_spinning = False
            self.merge_progress.config(
                mode="determinate",
                value=min(100.0, max(0.0, ratio * 100.0)),
            )
            pct = int(round(ratio * 100))
            self.merge_progress_label_var.set(
                f"{phase}  {pct}%    预计剩余: {eta_txt}"
            )
        self.root.update_idletasks()

    def hide_merge_progress(self) -> None:
        if self._progress_spinning:
            try:
                self.merge_progress.stop()
            except tk.TclError:
                pass
            self._progress_spinning = False
        self.merge_progress.config(mode="determinate", value=0.0)
        self.merge_progress_label_var.set("")
        self.progress_frame.pack_forget()
        self.root.update_idletasks()

    def fill_listbox(self, paths: list[Path]) -> None:
        self.listbox.delete(0, tk.END)
        for p in paths:
            self.listbox.insert(tk.END, str(p))
