import json
from pathlib import Path

from app.core.stt.config_loader import (
    PROVIDER_TENCENT,
    load_stt_config,
    save_stt_config_from_dict,
    validate_stt_config,
)


def test_load_tencent_config(tmp_path: Path) -> None:
    cfg_path = tmp_path / "stt_config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "provider": "tencent_asr",
                "providers": {
                    "tencent_asr": {
                        "secret_id": "AKIDtest",
                        "secret_key": "secret",
                        "region": "ap-shanghai",
                        "engine_model_type": "16k_zh",
                    }
                },
                "max_upload_mb": 5,
            }
        ),
        encoding="utf-8",
    )
    cfg = load_stt_config(cfg_path)
    assert cfg.provider == PROVIDER_TENCENT
    assert cfg.secret_id == "AKIDtest"
    assert cfg.max_upload_mb == 5.0


def test_load_legacy_openai_flat_config(tmp_path: Path) -> None:
    cfg_path = tmp_path / "stt_config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "provider": "openai_whisper",
                "api_base": "https://api.example.com/v1",
                "api_key": "sk-test",
                "model": "whisper-1",
            }
        ),
        encoding="utf-8",
    )
    cfg = load_stt_config(cfg_path)
    assert cfg.api_key == "sk-test"


def test_validate_missing_file(tmp_path: Path) -> None:
    err = validate_stt_config(tmp_path / "missing.json")
    assert err is not None
    assert "转写 API 设置" in err


def test_provider_memory_on_save(tmp_path: Path) -> None:
    out = tmp_path / "stt_config.json"
    save_stt_config_from_dict(
        out,
        {
            "provider": "tencent_asr",
            "providers": {
                "tencent_asr": {
                    "secret_id": "AKIDx",
                    "secret_key": "keyx",
                    "region": "ap-shanghai",
                    "engine_model_type": "16k_zh",
                },
                "openai_whisper": {
                    "api_base": "https://api.example.com/v1",
                    "api_key": "sk-remember",
                    "model": "whisper-1",
                    "language": "zh",
                },
            },
        },
    )
    raw = json.loads(out.read_text(encoding="utf-8"))
    assert raw["providers"]["openai_whisper"]["api_key"] == "sk-remember"
    assert validate_stt_config(out) is None
