"""加载、保存与校验 stt_config.json（支持多提供商与字段记忆）。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.utils.paths import application_dir

PROVIDER_OPENAI = "openai_whisper"
PROVIDER_TENCENT = "tencent_asr"

DEFAULT_OPENAI: dict[str, Any] = {
    "api_base": "https://api.openai.com/v1",
    "api_key": "",
    "model": "whisper-1",
    "language": "zh",
}

DEFAULT_TENCENT: dict[str, Any] = {
    "secret_id": "",
    "secret_key": "",
    "region": "ap-shanghai",
    "engine_model_type": "16k_zh",
}

DEFAULT_STT_CONFIG_DICT: dict[str, Any] = {
    "provider": PROVIDER_TENCENT,
    "providers": {
        PROVIDER_OPENAI: dict(DEFAULT_OPENAI),
        PROVIDER_TENCENT: dict(DEFAULT_TENCENT),
    },
    "export_srt": False,
    "max_upload_mb": 5,
}


@dataclass(frozen=True)
class SttConfig:
    provider: str
    export_srt: bool
    max_upload_mb: float
    providers: dict[str, dict[str, Any]]
    api_base: str = ""
    api_key: str = ""
    model: str = "whisper-1"
    language: str | None = None
    secret_id: str = ""
    secret_key: str = ""
    region: str = "ap-shanghai"
    engine_model_type: str = "16k_zh"


def load_stt_config(path: Path) -> SttConfig:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("配置文件格式无效，应为 JSON 对象。")
    return _parse_config(raw)


def stt_config_to_dict(cfg: SttConfig) -> dict[str, Any]:
    providers = {k: dict(v) for k, v in cfg.providers.items()}
    providers.setdefault(PROVIDER_OPENAI, dict(DEFAULT_OPENAI))
    providers.setdefault(PROVIDER_TENCENT, dict(DEFAULT_TENCENT))
    if cfg.provider == PROVIDER_OPENAI:
        providers[PROVIDER_OPENAI] = {
            "api_base": cfg.api_base,
            "api_key": cfg.api_key,
            "model": cfg.model,
            "language": cfg.language or "zh",
        }
    elif cfg.provider == PROVIDER_TENCENT:
        providers[PROVIDER_TENCENT] = {
            "secret_id": cfg.secret_id,
            "secret_key": cfg.secret_key,
            "region": cfg.region,
            "engine_model_type": cfg.engine_model_type,
        }
    return {
        "provider": cfg.provider,
        "providers": providers,
        "export_srt": cfg.export_srt,
        "max_upload_mb": cfg.max_upload_mb,
    }


def load_default_stt_dict(config_path: Path, example_path: Path | None = None) -> dict[str, Any]:
    if config_path.is_file():
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return _normalize_raw_dict(raw)
        except json.JSONDecodeError:
            pass
    ex = example_path or (application_dir() / "stt_config.json.example")
    if ex.is_file():
        try:
            raw = json.loads(ex.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return _normalize_raw_dict(raw)
        except json.JSONDecodeError:
            pass
    return dict(DEFAULT_STT_CONFIG_DICT)


def save_stt_config(path: Path, cfg: SttConfig) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(stt_config_to_dict(cfg), indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def save_stt_config_from_dict(path: Path, raw: dict[str, Any]) -> SttConfig:
    cfg = _parse_config(_normalize_raw_dict(raw))
    save_stt_config(path, cfg)
    return cfg


def validate_stt_config(path: Path) -> str | None:
    if not path.is_file():
        return "尚未配置转写 API。请点击「转写 API 设置…」填写并保存。"
    try:
        cfg = load_stt_config(path)
    except (json.JSONDecodeError, ValueError, TypeError) as e:
        return f"配置文件无效：{e}"
    if cfg.provider == PROVIDER_TENCENT:
        if not cfg.secret_id.strip():
            return "请填写腾讯云 SecretId。"
        if not cfg.secret_key.strip():
            return "请填写腾讯云 SecretKey。"
        return None
    if cfg.provider == PROVIDER_OPENAI:
        if not cfg.api_key or cfg.api_key.startswith("sk-你的"):
            return "请填写有效的 API Key。"
        if not cfg.api_base.strip():
            return "请填写 API 地址（api_base）。"
        return None
    return f"不支持的 provider：{cfg.provider}"


def _normalize_raw_dict(raw: dict[str, Any]) -> dict[str, Any]:
    """合并旧版扁平配置与 providers 结构。"""
    out = dict(DEFAULT_STT_CONFIG_DICT)
    providers: dict[str, dict[str, Any]] = {
        PROVIDER_OPENAI: dict(DEFAULT_OPENAI),
        PROVIDER_TENCENT: dict(DEFAULT_TENCENT),
    }
    if isinstance(raw.get("providers"), dict):
        for key in (PROVIDER_OPENAI, PROVIDER_TENCENT):
            if isinstance(raw["providers"].get(key), dict):
                providers[key].update(raw["providers"][key])
    if raw.get("api_base") or raw.get("api_key"):
        providers[PROVIDER_OPENAI].update(
            {
                "api_base": raw.get("api_base", providers[PROVIDER_OPENAI]["api_base"]),
                "api_key": raw.get("api_key", ""),
                "model": raw.get("model", "whisper-1"),
                "language": raw.get("language", "zh"),
            }
        )
    out["providers"] = providers
    out["provider"] = str(raw.get("provider", PROVIDER_TENCENT)).strip() or PROVIDER_TENCENT
    out["export_srt"] = bool(raw.get("export_srt", False))
    try:
        out["max_upload_mb"] = float(raw.get("max_upload_mb", raw.get("max_audio_mb", 5)))
    except (TypeError, ValueError):
        out["max_upload_mb"] = 5
    return out


def _parse_config(raw: dict[str, Any]) -> SttConfig:
    norm = _normalize_raw_dict(raw)
    provider = str(norm["provider"]).strip()
    providers = {k: dict(v) for k, v in norm["providers"].items()}
    export_srt = bool(norm.get("export_srt", False))
    max_upload_mb = float(norm.get("max_upload_mb", 5))
    if max_upload_mb <= 0:
        raise ValueError("max_upload_mb 必须大于 0")

    openai = providers.get(PROVIDER_OPENAI, dict(DEFAULT_OPENAI))
    tencent = providers.get(PROVIDER_TENCENT, dict(DEFAULT_TENCENT))
    language_raw = openai.get("language")
    language = str(language_raw).strip() if language_raw else None

    return SttConfig(
        provider=provider,
        export_srt=export_srt,
        max_upload_mb=max_upload_mb,
        providers=providers,
        api_base=str(openai.get("api_base", "")).strip().rstrip("/"),
        api_key=str(openai.get("api_key", "")).strip(),
        model=str(openai.get("model", "whisper-1")).strip() or "whisper-1",
        language=language or None,
        secret_id=str(tencent.get("secret_id", "")).strip(),
        secret_key=str(tencent.get("secret_key", "")).strip(),
        region=str(tencent.get("region", "ap-shanghai")).strip() or "ap-shanghai",
        engine_model_type=str(tencent.get("engine_model_type", "16k_zh")).strip() or "16k_zh",
    )
