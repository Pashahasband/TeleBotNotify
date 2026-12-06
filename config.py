"""
Конфигурация приложения.
Сохраняется в JSON-файл на устройстве.
"""

import json
from pathlib import Path
from typing import Any


def _data_dir() -> Path:
    """Return a writable persistent directory for the current platform."""
    # Try android.storage first (standard Kivy on Android)
    try:
        from android.storage import app_storage_path
        return Path(app_storage_path())
    except ImportError:
        pass
    
    # Try Android internal storage
    android_data = Path("/data/data/org.tgmonitor.tgmonitor")
    if android_data.exists():
        return android_data / "files"
    
    # Fallback for desktop testing
    return Path.home() / ".tgmonitor"


# Get data dir but don't create it yet - create lazily
DATA_DIR = _data_dir()
CONFIG_FILE = DATA_DIR / "monitor_config.json"
LOG_FILE = DATA_DIR / "monitor.log"


def default_config() -> dict:
    return {
        "telethon_api_id": "",
        "telethon_api_hash": "",
        "telethon_phone": "",
        "telethon_password": "",
        "bot_token": "",
        "channels": "",
        "target_phrase": "",
        "session_name": "monitor_session",
        "notify_chat_id": None,
    }


def normalize_config(data: dict[str, Any] | None) -> dict:
    """Merge persisted data with defaults and discard unknown values."""
    defaults = default_config()
    source = data if isinstance(data, dict) else {}
    # Accept exports wrapped as {"config": {...}} from older builds.
    if isinstance(source.get("config"), dict):
        source = source["config"]
    return {key: source.get(key, value) for key, value in defaults.items()}


def _ensure_dir():
    """Create data directory if it doesn't exist."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        return True
    except (IOError, OSError):
        return False


def load_config() -> dict:
    """Load config from file, create if not exists."""
    if not _ensure_dir():
        return default_config()
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return normalize_config(data)
    except (json.JSONDecodeError, IOError, OSError) as e:
        print(f"⚠️ Ошибка загрузки конфига: {e}")
    return default_config()


def save_config(data: dict) -> bool:
    """Save config to file atomically."""
    if not _ensure_dir():
        print(f"❌ Не удалось создать директорию: {DATA_DIR}")
        return False
    try:
        temporary_file = CONFIG_FILE.with_suffix(".tmp")
        with open(temporary_file, "w", encoding="utf-8") as f:
            json.dump(normalize_config(data), f, ensure_ascii=False, indent=2)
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
        data = normalize_config(data)
        if not data.get("telethon_api_id") or not data.get("bot_token"):
            return False, "❌ В конфиге отсутствуют обязательные поля"
        # Save to app storage - CHECK RESULT!
        saved = save_config(data)
        if saved:
            fields = sum(1 for value in data.values() if value not in ("", None))
            return True, f"✅ Конфиг загружен ({fields} полей)"
        else:
            return False, f"❌ Не удалось сохранить конфиг в {CONFIG_FILE}"
    except json.JSONDecodeError as e:
        return False, f"❌ Ошибка чтения JSON: {e}"
    except IOError as e:
        return False, f"❌ Ошибка файла: {e}"
    except OSError as e:
        return False, f"❌ Ошибка системы: {e}"
    except KeyError as e:
        return False, f"❌ Пропущено поле: {e}"


def reset_config() -> bool:
    """Reset config to defaults."""
    return save_config(default_config())
