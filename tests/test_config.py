import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config


class ConfigTests(unittest.TestCase):
    def test_normalize_config_discards_unknown_keys(self):
        result = config.normalize_config({"telethon_api_id": "12345", "unknown": 1})
        self.assertEqual(result["telethon_api_id"], "12345")
        self.assertEqual(result["telethon_api_hash"], "")
        self.assertNotIn("unknown", result)

    def test_normalize_config_keeps_2fa_and_legacy_wrapper(self):
        result = config.normalize_config({"config": {
            "telethon_password": "secret",
            "telethon_api_id": "99",
        }})
        self.assertEqual(result["telethon_password"], "secret")
        self.assertEqual(result["telethon_api_id"], "99")

    def test_save_and_load_config_are_atomic(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "app"
            config_file = data_dir / "monitor_config.json"
            with patch.object(config, "DATA_DIR", data_dir), patch.object(
                config, "CONFIG_FILE", config_file
            ):
                self.assertTrue(config.save_config({"telethon_api_id": "42"}))
                self.assertEqual(config.load_config()["telethon_api_id"], "42")
                self.assertFalse((data_dir / "monitor_config.tmp").exists())

    def test_import_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "broken.json"
            source.write_text("{", encoding="utf-8")
            success, message = config.import_config(str(source))
            self.assertFalse(success)
            self.assertIn("JSON", message)

    def test_import_requires_api_id(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "no_api.json"
            source.write_text('{"channels": "test"}', encoding="utf-8")
            success, message = config.import_config(str(source))
            self.assertFalse(success)
            self.assertIn("API ID", message)


if __name__ == "__main__":
    unittest.main()
