import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import config


class ConfigFirstRunTests(unittest.TestCase):
    def test_missing_config_is_created_from_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            with patch.object(config, "CONFIG_FILE", path):
                loaded = config.load_config()
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text())["concurrent_downloads"], 3)
            self.assertEqual(loaded["concurrent_downloads"], 3)

    def test_example_relative_download_folder_uses_project_root(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "config.json"
            path.write_text('{"download_dir": "downloads"}', encoding="utf-8")
            with patch.object(config, "CONFIG_FILE", path), patch.object(config, "ROOT", root):
                loaded = config.load_config()
            self.assertEqual(loaded["download_dir"], str(root / "downloads"))


if __name__ == "__main__":
    unittest.main()
