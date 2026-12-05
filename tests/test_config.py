import json

import config


def test_normalize_config_discards_unknown_keys():
    result = config.normalize_config({"bot_token": "secret", "unknown": 1})
    assert result["bot_token"] == "secret"
    assert result["telethon_api_id"] == ""
    assert "unknown" not in result


def test_save_and_load_config_are_atomic(tmp_path, monkeypatch):
    config_dir = tmp_path / "app"
    monkeypatch.setattr(config, "DATA_DIR", config_dir)
    monkeypatch.setattr(config, "CONFIG_FILE", config_dir / "monitor_config.json")
    assert config.save_config({"bot_token": "token"})
    assert config.load_config()["bot_token"] == "token"
    assert not (config_dir / "monitor_config.tmp").exists()


def test_import_rejects_invalid_json(tmp_path):
    source = tmp_path / "broken.json"
    source.write_text("{", encoding="utf-8")
    success, message = config.import_config(str(source))
    assert not success
    assert "JSON" in message
