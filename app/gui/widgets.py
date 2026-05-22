"""Tk 根窗口、拖放注册与可复用小组件。"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except ImportError:
    HAS_DND = False


def make_root() -> tk.Tk:
    if HAS_DND:
        return TkinterDnD.Tk()
    return tk.Tk()


def register_file_drop(
    widget: tk.Misc,
    on_paths: Callable[[list[Path]], None],
) -> None:
    """在支持 tkinterdnd2 时，将拖入的文件路径解析为 Path 列表并回调。"""
    if not HAS_DND:
        return

    def _handler(event: tk.Event) -> None:  # type: ignore[name-defined]
        data = event.data
        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="replace")
        try:
            raw = widget.tk.splitlist(data)  # type: ignore[attr-defined]
        except tk.TclError:
            raw = [data]
        on_paths([Path(s) for s in raw])

    widget.drop_target_register(DND_FILES)
    widget.dnd_bind("<<Drop>>", _handler)


def pick_video_files(parent: tk.Misc) -> list[Path]:
    files = filedialog.askopenfilenames(
        parent=parent,
        title="选择视频文件",
        filetypes=[
            ("视频", "*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.wmv"),
            ("全部", "*.*"),
        ],
    )
    return [Path(f) for f in files] if files else []


def pick_video_folder(parent: tk.Misc) -> Path | None:
    d = filedialog.askdirectory(parent=parent, title="选择包含视频的文件夹")
    return Path(d) if d else None


def pick_output_directory(parent: tk.Misc, initial: str) -> str | None:
    d = filedialog.askdirectory(parent=parent, title="选择输出目录", initialdir=initial or ".")
    return d


def hint_text_for_drop_zone() -> str:
    if HAS_DND:
        return "将视频文件拖入窗口，或使用下方按钮添加。"
    return "未安装 tkinterdnd2 时无法拖放；请使用按钮添加文件或文件夹。"


def build_listbox_with_scrollbar(parent: tk.Misc) -> tuple[ttk.Frame, tk.Listbox]:
    frame = ttk.Frame(parent)
    scroll = ttk.Scrollbar(frame)
    scroll.pack(side=tk.RIGHT, fill=tk.Y)
    lb = tk.Listbox(frame, yscrollcommand=scroll.set, selectmode=tk.EXTENDED)
    lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scroll.config(command=lb.yview)
    return frame, lb
