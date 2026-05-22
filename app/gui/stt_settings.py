"""转写 API 配置对话框。"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk

from app.core.config import STT_CONFIG_EXAMPLE_PATH, STT_CONFIG_PATH
from app.core.stt.config_loader import (
    load_default_stt_dict,
    save_stt_config_from_dict,
    validate_stt_config,
)


class SttSettingsDialog(tk.Toplevel):
    """编辑并保存 stt_config.json，无需手动复制 example 文件。"""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        on_saved: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_saved = on_saved
        self.title("转写 API 设置")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        initial = load_default_stt_dict(STT_CONFIG_PATH, STT_CONFIG_EXAMPLE_PATH)

        self.api_base = tk.StringVar(value=str(initial.get("api_base", "")))
        self.api_key = tk.StringVar(value=str(initial.get("api_key", "")))
        self.model = tk.StringVar(value=str(initial.get("model", "whisper-1")))
        self.language = tk.StringVar(value=str(initial.get("language", "zh")))
        self.max_audio_mb = tk.StringVar(value=str(initial.get("max_audio_mb", 24)))

        body = ttk.Frame(self, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            body,
            text="使用 OpenAI 兼容的 Whisper 接口。保存后写入程序目录下的 stt_config.json。",
            wraplength=420,
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))

        self._add_row(body, 1, "API 地址 (api_base):", ttk.Entry(body, textvariable=self.api_base, width=48))
        key_entry = ttk.Entry(body, textvariable=self.api_key, width=48, show="*")
        self._add_row(body, 2, "API Key:", key_entry)
        self._add_row(body, 3, "模型 (model):", ttk.Entry(body, textvariable=self.model, width=48))
        self._add_row(body, 4, "语言 (language):", ttk.Entry(body, textvariable=self.language, width=48))
        self._add_row(
            body,
            5,
            "音频上限 (MB):",
            ttk.Entry(body, textvariable=self.max_audio_mb, width=12),
        )

        ttk.Label(
            body,
            text=f"保存路径: {STT_CONFIG_PATH}",
            foreground="gray",
            wraplength=420,
        ).grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))

        btn_row = ttk.Frame(body)
        btn_row.grid(row=7, column=0, columnspan=2, sticky=tk.E, pady=(12, 0))
        ttk.Button(btn_row, text="取消", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="保存", command=self._on_save).pack(side=tk.RIGHT)

        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.update_idletasks()
        self._center_over(parent)

    def _add_row(self, parent: ttk.Frame, row: int, label: str, widget: ttk.Entry) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, pady=4)
        widget.grid(row=row, column=1, sticky=tk.EW, pady=4, padx=(8, 0))
        parent.columnconfigure(1, weight=1)

    def _center_over(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        w = self.winfo_width()
        h = self.winfo_height()
        x = px + max(0, (pw - w) // 2)
        y = py + max(0, (ph - h) // 2)
        self.geometry(f"+{x}+{y}")

    def _on_save(self) -> None:
        api_key = self.api_key.get().strip()
        if not api_key:
            messagebox.showerror("无效", "请填写 API Key。", parent=self)
            return
        try:
            max_mb = float(self.max_audio_mb.get().strip())
        except ValueError:
            messagebox.showerror("无效", "音频上限必须是数字。", parent=self)
            return

        raw = {
            "provider": "openai_whisper",
            "api_base": self.api_base.get().strip(),
            "api_key": api_key,
            "model": self.model.get().strip() or "whisper-1",
            "language": self.language.get().strip() or None,
            "max_audio_mb": max_mb,
        }
        try:
            save_stt_config_from_dict(STT_CONFIG_PATH, raw)
        except (ValueError, TypeError) as e:
            messagebox.showerror("保存失败", str(e), parent=self)
            return

        err = validate_stt_config(STT_CONFIG_PATH)
        if err:
            messagebox.showerror("保存失败", err, parent=self)
            return

        if self._on_saved is not None:
            self._on_saved()
        messagebox.showinfo("已保存", f"转写配置已保存到:\n{STT_CONFIG_PATH}", parent=self)
        self.destroy()


def open_stt_settings_dialog(
    parent: tk.Misc,
    *,
    on_saved: Callable[[], None] | None = None,
) -> SttSettingsDialog:
    dlg = SttSettingsDialog(parent, on_saved=on_saved)
    return dlg


def prompt_stt_settings_if_needed(parent: tk.Misc, config_path: Path) -> bool:
    """配置无效时询问是否打开设置；配置有效返回 True。"""
    err = validate_stt_config(config_path)
    if err is None:
        return True
    if messagebox.askyesno("转写配置", f"{err}\n\n是否现在打开设置？", parent=parent):
        dlg = open_stt_settings_dialog(parent)
        parent.wait_window(dlg)
        return validate_stt_config(config_path) is None
    return False
