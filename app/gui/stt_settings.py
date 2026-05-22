"""转写 API 配置对话框（腾讯云 / OpenAI 切换，记忆各平台密钥）。"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk

from app.core.config import STT_CONFIG_EXAMPLE_PATH, STT_CONFIG_PATH
from app.core.stt.config_loader import (
    PROVIDER_OPENAI,
    PROVIDER_TENCENT,
    load_default_stt_dict,
    save_stt_config_from_dict,
    validate_stt_config,
)

PROVIDER_LABELS = {
    PROVIDER_TENCENT: "腾讯云 ASR（推荐，人民币）",
    PROVIDER_OPENAI: "OpenAI 兼容 Whisper",
}


class SttSettingsDialog(tk.Toplevel):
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

        self._initial = load_default_stt_dict(STT_CONFIG_PATH, STT_CONFIG_EXAMPLE_PATH)
        self._providers: dict = dict(self._initial.get("providers", {}))

        self.provider_var = tk.StringVar(
            value=PROVIDER_LABELS.get(
                str(self._initial.get("provider", PROVIDER_TENCENT)),
                PROVIDER_LABELS[PROVIDER_TENCENT],
            )
        )

        openai = self._providers.get(PROVIDER_OPENAI, {})
        tencent = self._providers.get(PROVIDER_TENCENT, {})

        self.api_base = tk.StringVar(value=str(openai.get("api_base", "")))
        self.api_key = tk.StringVar(value=str(openai.get("api_key", "")))
        self.model = tk.StringVar(value=str(openai.get("model", "whisper-1")))
        self.language = tk.StringVar(value=str(openai.get("language", "zh")))

        self.secret_id = tk.StringVar(value=str(tencent.get("secret_id", "")))
        self.secret_key = tk.StringVar(value=str(tencent.get("secret_key", "")))
        self.region = tk.StringVar(value=str(tencent.get("region", "ap-shanghai")))
        self.engine_model_type = tk.StringVar(value=str(tencent.get("engine_model_type", "16k_zh")))

        body = ttk.Frame(self, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="转写服务提供商:").grid(row=0, column=0, sticky=tk.W, pady=4)
        combo = ttk.Combobox(
            body,
            textvariable=self.provider_var,
            values=list(PROVIDER_LABELS.values()),
            state="readonly",
            width=42,
        )
        combo.grid(row=0, column=1, sticky=tk.EW, pady=4, padx=(8, 0))
        combo.bind("<<ComboboxSelected>>", lambda _e: self._on_provider_changed())

        self.openai_frame = ttk.LabelFrame(body, text="OpenAI 兼容", padding=8)
        self.tencent_frame = ttk.LabelFrame(body, text="腾讯云（录音文件识别 CreateRecTask）", padding=8)

        self._build_openai_fields(self.openai_frame)
        self._build_tencent_fields(self.tencent_frame)

        ttk.Label(
            body,
            text=f"保存路径: {STT_CONFIG_PATH}",
            foreground="gray",
            wraplength=440,
        ).grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))

        btn_row = ttk.Frame(body)
        btn_row.grid(row=5, column=0, columnspan=2, sticky=tk.E, pady=(12, 0))
        ttk.Button(btn_row, text="取消", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="保存", command=self._on_save).pack(side=tk.RIGHT)

        body.columnconfigure(1, weight=1)
        self._show_active_frame()

        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.update_idletasks()
        self._center_over(parent)

    def _label_to_provider(self, label: str) -> str:
        for key, val in PROVIDER_LABELS.items():
            if val == label:
                return key
        return PROVIDER_TENCENT

    def _stash_current_provider(self) -> None:
        pid = self._label_to_provider(self.provider_var.get())
        if pid == PROVIDER_OPENAI:
            self._providers[PROVIDER_OPENAI] = {
                "api_base": self.api_base.get().strip(),
                "api_key": self.api_key.get(),
                "model": self.model.get().strip(),
                "language": self.language.get().strip(),
            }
        else:
            self._providers[PROVIDER_TENCENT] = {
                "secret_id": self.secret_id.get().strip(),
                "secret_key": self.secret_key.get(),
                "region": self.region.get().strip(),
                "engine_model_type": self.engine_model_type.get().strip(),
            }

    def _load_provider_fields(self, pid: str) -> None:
        if pid == PROVIDER_OPENAI:
            p = self._providers.get(PROVIDER_OPENAI, {})
            self.api_base.set(str(p.get("api_base", "")))
            self.api_key.set(str(p.get("api_key", "")))
            self.model.set(str(p.get("model", "whisper-1")))
            self.language.set(str(p.get("language", "zh")))
        else:
            p = self._providers.get(PROVIDER_TENCENT, {})
            self.secret_id.set(str(p.get("secret_id", "")))
            self.secret_key.set(str(p.get("secret_key", "")))
            self.region.set(str(p.get("region", "ap-shanghai")))
            self.engine_model_type.set(str(p.get("engine_model_type", "16k_zh")))

    def _on_provider_changed(self) -> None:
        self._stash_current_provider()
        pid = self._label_to_provider(self.provider_var.get())
        self._load_provider_fields(pid)
        self._show_active_frame()

    def _show_active_frame(self) -> None:
        self.openai_frame.grid_forget()
        self.tencent_frame.grid_forget()
        pid = self._label_to_provider(self.provider_var.get())
        if pid == PROVIDER_OPENAI:
            self.openai_frame.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(8, 0))
        else:
            self.tencent_frame.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(8, 0))

    def _build_openai_fields(self, parent: ttk.LabelFrame) -> None:
        self._add_row(parent, 0, "API 地址:", ttk.Entry(parent, textvariable=self.api_base, width=44))
        key_e = ttk.Entry(parent, textvariable=self.api_key, width=44, show="*")
        self._add_row(parent, 1, "API Key:", key_e)
        self._add_row(parent, 2, "模型:", ttk.Entry(parent, textvariable=self.model, width=44))
        self._add_row(parent, 3, "语言:", ttk.Entry(parent, textvariable=self.language, width=12))

    def _build_tencent_fields(self, parent: ttk.LabelFrame) -> None:
        ttk.Label(
            parent,
            text="密钥获取: https://console.cloud.tencent.com/cam/capi",
            foreground="gray",
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))
        self._add_row(parent, 1, "SecretId:", ttk.Entry(parent, textvariable=self.secret_id, width=44))
        sk = ttk.Entry(parent, textvariable=self.secret_key, width=44, show="*")
        self._add_row(parent, 2, "SecretKey:", sk)
        self._add_row(parent, 3, "地域 Region:", ttk.Entry(parent, textvariable=self.region, width=20))
        self._add_row(
            parent,
            4,
            "引擎:",
            ttk.Entry(parent, textvariable=self.engine_model_type, width=20),
        )
        ttk.Label(parent, text="（如 16k_zh 普通话）", foreground="gray").grid(
            row=4, column=2, sticky=tk.W, padx=(4, 0)
        )

    def _add_row(self, parent: ttk.Frame, row: int, label: str, widget: ttk.Entry) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, pady=4)
        widget.grid(row=row, column=1, sticky=tk.EW, pady=4, padx=(8, 0))
        parent.columnconfigure(1, weight=1)

    def _center_over(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w, h = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{px + max(0, (pw - w) // 2)}+{py + max(0, (ph - h) // 2)}")

    def _on_save(self) -> None:
        self._stash_current_provider()
        pid = self._label_to_provider(self.provider_var.get())
        raw = {
            "provider": pid,
            "providers": self._providers,
            "export_srt": bool(self._initial.get("export_srt", False)),
            "max_upload_mb": float(self._initial.get("max_upload_mb", 5)),
        }
        if pid == PROVIDER_OPENAI:
            p = self._providers.get(PROVIDER_OPENAI, {})
            if not str(p.get("api_key", "")).strip():
                messagebox.showerror("无效", "请填写 API Key。", parent=self)
                return
        else:
            p = self._providers.get(PROVIDER_TENCENT, {})
            if not str(p.get("secret_id", "")).strip() or not str(p.get("secret_key", "")).strip():
                messagebox.showerror("无效", "请填写 SecretId 与 SecretKey。", parent=self)
                return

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
    return SttSettingsDialog(parent, on_saved=on_saved)


def prompt_stt_settings_if_needed(parent: tk.Misc, config_path: Path) -> bool:
    err = validate_stt_config(config_path)
    if err is None:
        return True
    if messagebox.askyesno("转写配置", f"{err}\n\n是否现在打开设置？", parent=parent):
        dlg = open_stt_settings_dialog(parent)
        parent.wait_window(dlg)
        return validate_stt_config(config_path) is None
    return False
