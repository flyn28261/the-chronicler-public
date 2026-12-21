"""Launcher checks never write to the user's desktop or start the application."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import shortcut
import chronicler_icon


class LauncherIcon(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "Adventurer's Guild & Games"
        self.home.mkdir()
        (self.home / "Start.bat").write_text("@exit /b 0\n", encoding="ascii")

    def test_standalone_icon_and_signed_resource(self):
        data = Path(__file__).with_name(shortcut.ICON).read_bytes()
        self.assertEqual(data, chronicler_icon.icon_bytes())
        self.assertEqual(struct.unpack_from("<HHH", data), (0, 1, 10))
        sizes = set()
        for i in range(10):
            width, height, _, _, _, _, size, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16*i)
            self.assertEqual(width, height)
            self.assertGreater(size, 0)
            self.assertLessEqual(offset + size, len(data))
            sizes.add(width or 256)
        self.assertEqual(sizes, {16, 20, 24, 32, 40, 48, 64, 96, 128, 256})

    def test_old_installation_and_existing_icon(self):
        icon = shortcut.icon_path(self.home)
        self.assertEqual(shortcut.icon_path(self.home), icon)
        self.assertEqual(icon.read_bytes(), chronicler_icon.icon_bytes())
        icon.write_bytes(b"custom icon")
        with self.assertRaises(OSError):
            shortcut.icon_path(self.home)
        self.assertEqual(icon.read_bytes(), b"custom icon")

    def test_no_overwrite(self):
        link = self.home / shortcut.LINK
        link.write_bytes(b"existing")
        with patch("shortcut.subprocess.run") as run:
            self.assertFalse(shortcut.create(self.home))
            run.assert_not_called()
        self.assertEqual(link.read_bytes(), b"existing")

    def test_no_launch_target(self):
        (self.home / "Start.bat").unlink()
        with self.assertRaises(FileNotFoundError):
            shortcut.create(self.home)

    def test_desktop_is_opt_in(self):
        with patch.dict(os.environ, {"SystemRoot": str(self.home.parent), "OPENAI_API_KEY": "dummy"}), \
                patch("shortcut.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0)
            self.assertTrue(shortcut.create(self.home))
            opts = run.call_args.kwargs
            self.assertEqual(opts["env"]["CHRONICLER_LINK_DESKTOP"], "0")
            self.assertNotIn("OPENAI_API_KEY", opts["env"])
            self.assertEqual(opts["env"]["CHRONICLER_LINK_BASE"], str(self.home))
            self.assertNotIn(self.home.name, run.call_args.args[0][-1])
            run.return_value = subprocess.CompletedProcess([], 10)
            self.assertFalse(shortcut.create(self.home, desktop=True))
            self.assertEqual(run.call_args.kwargs["env"]["CHRONICLER_LINK_DESKTOP"], "1")

    @unittest.skipUnless(os.name == "nt", "Needs the Windows shell")
    def test_windows_link_round_trip(self):
        # create() reopens the shortcut and verifies target, working folder and icon.
        self.assertTrue(shortcut.create(self.home))
        link = self.home / shortcut.LINK
        self.assertEqual(link.read_bytes()[:4], b"L\0\0\0")
        self.assertFalse(shortcut.create(self.home))
