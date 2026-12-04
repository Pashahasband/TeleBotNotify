"""
Конфигурация приложения.
Сохраняется в JSON-файл на устройстве.
"""

import json
from pathlib import Path


def _data_dir() -> Path:
    """Return a writable persistent directory for the current platform."""
    try:
        from android.storage import app_storage_path
        return Path(app_storage_path())
    except ImportError:
        # Fallback for desktop testing
        return Path.home() / ".tgmonitor"


DATA_DIR = _data_dir()
DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = DATA_DIR / "monitor_config.json"


def default_config() -> dict:
    return {
        "telethon_api_id": "",
        "telethon_api_hash": "",
        "telethon_phone": "",
        "bot_token": "",
        "channels": "",
        "target_phrase": "",
        "session_name": "monitor_session",
    }


def load_config() -> dict:
    """Load config from file, create if not exists."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Merge with defaults to ensure all keys exist
                defaults = default_config()
                for key, value in defaults.items():
                    if key not in data:
                        data[key] = value
                return data
    except (json.JSONDecodeError, IOError, OSError) as e:
        print(f"⚠️ Ошибка загрузки конфига: {e}")
    return default_config()


def save_config(data: dict) -> bool:
    """Save config to file atomically."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temporary_file = CONFIG_FILE.with_suffix(".tmp")
        with open(temporary_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        temporary_file.replace(CONFIG_FILE)
        return True
    except (IOError, OSError) as e:
        print(f"❌ Ошибка сохранения конфига: {e}")
        return False


def export_config(filepath: str) -> tuple[bool, str]:
    """Export current config to a JSON file."""
    try:
        data = load_config()
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True, f"✅ Конфиг сохранён в {filepath}"
    except (IOError, OSError) as e:
        return False, f"❌ Ошибка экспорта: {e}"


def import_config(filepath: str) -> tuple[bool, str]:
    """Import config from a JSON file."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Validate and merge with defaults
        defaults = default_config()
        for key, value in defaults.items():
            if key not in data:
                data[key] = value
        # Save to app storage
        save_config(data)
        return True, f"✅ Конг загружен из {filepath}"
    except (json.JSONDecodeError, IOError, OSError, KeyError) as e:
        return False, f"❌ Ошибка импорта: {e}"


def reset_config() -> bool:
    """Reset config to defaults."""
    return save_config(default_config())
