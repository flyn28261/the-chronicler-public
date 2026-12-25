import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import model_storage as storage


class Storage(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.base = Path(folder)
        self.enterContext(patch.dict(os.environ, {"LOCALAPPDATA": folder}))

    def test_choice_and_reselection(self):
        self.assertIsNone(storage.current())
        root = self.base / "My drive Ω"
        root.mkdir()
        path = storage.select(root)
        self.assertEqual(path, root / "Chronicler Models")
        self.assertTrue(path.is_dir())
        self.assertEqual(storage.select(path), path)
        self.assertEqual(storage.current(), path)
        self.assertIn("GiB free", storage.status())

    def test_switch_preserves_data_and_no_fallback(self):
        old = storage.select(self.base)
        data = old / "model"
        data.write_bytes(b"sample")
        other = self.base / "Other"
        other.mkdir()
        new = storage.select(other)
        new.rmdir()
        self.assertIn("Unavailable", storage.status())
        self.assertEqual(storage.current(), new)
        self.assertEqual(data.read_bytes(), b"sample")

    def test_save_failure_preserves_choice(self):
        old = storage.select(self.base)
        with patch.object(os, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                storage.select(storage.preference().parent)
        self.assertEqual(storage.current(), old)

    def test_missing_and_relative_paths(self):
        for path in [self.base / "missing", Path("relative")]:
            with self.assertRaises(ValueError):
                storage.select(path)
        self.assertIsNone(storage.current())

    def test_invalid_config(self):
        storage.preference().parent.mkdir()
        storage.preference().write_text("[]")
        self.assertIn("Could not read", storage.status())
