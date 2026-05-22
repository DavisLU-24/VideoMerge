"""加载、保存与校验 stt_config.json。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.utils.paths import application_dir

DEFAULT_STT_CONFIG_DICT: dict[str, Any] = {
    "provider": "openai_whisper",
    "api_base": "https://api.openai.com/v1",
    "api_key": "",
    "model": "whisper-1",
    "language": "zh",
    "max_audio_mb": 24,
}


@dataclass(frozen=True)
class SttConfig:
    provider: str
    api_base: str
    api_key: str
    model: str
    language: str | None = None
    max_audio_mb: float = 24.0


def load_stt_config(path: Path) -> SttConfig:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("配置文件格式无效，应为 JSON 对象。")
    return _parse_config(raw)


def stt_config_to_dict(cfg: SttConfig) -> dict[str, Any]:
    data: dict[str, Any] = {
        "provider": cfg.provider,
        "api_base": cfg.api_base,
        "api_key": cfg.api_key,
        "model": cfg.model,
        "max_audio_mb": cfg.max_audio_mb,
    }
    if cfg.language:
        data["language"] = cfg.language
    return data


def load_default_stt_dict(config_path: Path, example_path: Path | None = None) -> dict[str, Any]:
    """用于设置界面：优先已有配置，其次 example，最后内置默认。"""
    if config_path.is_file():
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return dict(raw)
        except json.JSONDecodeError:
            pass
    ex = example_path or (application_dir() / "stt_config.json.example")
    if ex.is_file():
        try:
            raw = json.loads(ex.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                merged = dict(DEFAULT_STT_CONFIG_DICT)
                merged.update(raw)
                merged["api_key"] = ""
                return merged
        except json.JSONDecodeError:
            pass
    return dict(DEFAULT_STT_CONFIG_DICT)


def save_stt_config(path: Path, cfg: SttConfig) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(stt_config_to_dict(cfg), indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def save_stt_config_from_dict(path: Path, raw: dict[str, Any]) -> SttConfig:
    cfg = _parse_config(raw)
    save_stt_config(path, cfg)
    return cfg


def validate_stt_config(path: Path) -> str | None:
    """配置有效返回 None，否则返回用户可读错误信息。"""
    if not path.is_file():
        return "尚未配置转写 API。请点击「转写 API 设置…」填写并保存。"
    try:
        cfg = load_stt_config(path)
    except (json.JSONDecodeError, ValueError, TypeError) as e:
        return f"配置文件无效：{e}"
    if not cfg.api_key or cfg.api_key.startswith("sk-你的"):
        return "请填写有效的 API Key（在「转写 API 设置…」中保存）。"
    if not cfg.api_base.strip():
        return "请填写 API 地址（api_base）。"
    if cfg.provider != "openai_whisper":
        return f"不支持的 provider：{cfg.provider}（首版仅支持 openai_whisper）。"
    return None


def _parse_config(raw: dict[str, Any]) -> SttConfig:
    provider = str(raw.get("provider", "")).strip()
    api_base = str(raw.get("api_base", "")).strip().rstrip("/")
    api_key = str(raw.get("api_key", "")).strip()
    model = str(raw.get("model", "whisper-1")).strip() or "whisper-1"
    language_raw = raw.get("language")
    language = str(language_raw).strip() if language_raw else None
    max_mb = raw.get("max_audio_mb", 24)
    try:
        max_audio_mb = float(max_mb)
    except (TypeError, ValueError) as e:
        raise ValueError("max_audio_mb 必须是数字") from e
    if max_audio_mb <= 0:
        raise ValueError("max_audio_mb 必须大于 0")
    return SttConfig(
        provider=provider,
        api_base=api_base,
        api_key=api_key,
        model=model,
        language=language or None,
        max_audio_mb=max_audio_mb,
    )
