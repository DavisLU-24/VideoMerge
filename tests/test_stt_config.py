import json
from pathlib import Path

from app.core.stt.config_loader import load_stt_config, validate_stt_config


def test_load_stt_config(tmp_path: Path) -> None:
    cfg_path = tmp_path / "stt_config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "provider": "openai_whisper",
                "api_base": "https://api.example.com/v1",
                "api_key": "sk-test",
                "model": "whisper-1",
                "language": "zh",
                "max_audio_mb": 10,
            }
        ),
        encoding="utf-8",
    )
    cfg = load_stt_config(cfg_path)
    assert cfg.provider == "openai_whisper"
    assert cfg.api_base == "https://api.example.com/v1"
    assert cfg.max_audio_mb == 10.0


def test_validate_missing_file(tmp_path: Path) -> None:
    err = validate_stt_config(tmp_path / "missing.json")
    assert err is not None
    assert "转写 API 设置" in err


def test_save_stt_config_from_dict(tmp_path: Path) -> None:
    from app.core.stt.config_loader import save_stt_config_from_dict

    out = tmp_path / "stt_config.json"
    cfg = save_stt_config_from_dict(
        out,
        {
            "provider": "openai_whisper",
            "api_base": "https://api.example.com/v1",
            "api_key": "sk-secret",
            "model": "whisper-1",
            "language": "zh",
            "max_audio_mb": 20,
        },
    )
    assert cfg.api_key == "sk-secret"
    assert validate_stt_config(out) is None


def test_validate_placeholder_key(tmp_path: Path) -> None:
    cfg_path = tmp_path / "stt_config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "provider": "openai_whisper",
                "api_base": "https://api.example.com/v1",
                "api_key": "sk-你的密钥",
            }
        ),
        encoding="utf-8",
    )
    err = validate_stt_config(cfg_path)
    assert err is not None
