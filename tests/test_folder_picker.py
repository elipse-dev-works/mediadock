import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core.folder_picker import choose_directory


class FolderPickerTests(unittest.TestCase):
    def test_native_picker_returns_selected_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch("core.folder_picker.sys.platform", "linux"), \
                 patch("core.folder_picker.load_config", return_value={"download_dir": folder}), \
                 patch("core.folder_picker.shutil.which", return_value="/usr/bin/zenity"), \
                 patch("core.folder_picker.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=folder + "\n", stderr="")):
                self.assertEqual(choose_directory(), folder)

    def test_cancel_keeps_current_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch("core.folder_picker.sys.platform", "linux"), \
                 patch("core.folder_picker.load_config", return_value={"download_dir": folder}), \
                 patch("core.folder_picker.shutil.which", return_value="/usr/bin/zenity"), \
                 patch("core.folder_picker.subprocess.run", return_value=SimpleNamespace(returncode=1, stdout="", stderr="")):
                self.assertIsNone(choose_directory())


if __name__ == "__main__":
    unittest.main()
