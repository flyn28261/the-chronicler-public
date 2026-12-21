import hashlib
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import package_windows as pw


class Package(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.tag = "v" + pw.build_feed.VERSION
        feed = json.loads((pw.ROOT / "update.json").read_bytes())
        for file in set(feed["files"]) | set(pw.EXTRAS) | {"RELEASE-" + feed["version"] + ".md"}:
            (self.root / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pw.ROOT / file, self.root / file)
        shutil.copytree(pw.ROOT / "wheels", self.root / "wheels")

    def build(self):
        return pw.package(self.root, self.root / "dist", self.tag)

    def test_windowed_entry_point(self):
        with zipfile.ZipFile(self.build()) as archive:
            folder = "Chronicler-Public-" + self.tag[1:] + "/"
            self.assertIn(b"pythonw.exe", archive.read(folder + "Start.bat"))
            self.assertEqual(archive.read(folder + "tools/windowed.py"),
                             (self.root / "tools/windowed.py").read_bytes())

    def test_patch_matches_full_archive_and_checksums(self):
        full = self.build()
        patch_zip = full.with_name("Chronicler-Windowed-Start.zip")
        with zipfile.ZipFile(full) as archive, zipfile.ZipFile(patch_zip) as patch_files:
            folder = "Chronicler-Public-" + self.tag[1:] + "/"
            self.assertEqual(patch_files.namelist(), ["Start.bat", "tools/windowed.py"])
            for filename in patch_files.namelist():
                self.assertEqual(patch_files.read(filename), archive.read(folder + filename))
        for path in (full, patch_zip):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(path.with_suffix(".zip.sha256").read_bytes(),
                             (digest + "  " + path.name + "\n").encode("ascii"))

    def test_changed_file(self):
        (self.root / "app.py").write_bytes(b"changed")
        self.assertRaises(ValueError, self.build)

    def test_changed_icon(self):
        (self.root / "TheChronicler.ico").write_bytes(b"changed")
        self.assertRaises(ValueError, self.build)

    def test_unexpected_key(self):
        with patch.object(pw, "PUBLISHER", "untrusted"):
            self.assertRaises(ValueError, self.build)

    def test_missing_wheel(self):
        next((self.root / "wheels").glob("*.whl")).unlink()
        self.assertRaises(ValueError, self.build)

    def test_extra_wheel(self):
        (self.root / "wheels" / "extra.whl").touch()
        self.assertRaises(ValueError, self.build)

    def test_tag(self):
        self.tag = "v0.0.0"
        self.assertRaises(ValueError, self.build)

    def test_repeatable_and_private(self):
        (self.root / "private.pem").write_text("dummy")
        first = self.build().read_bytes()
        self.assertNotIn(b"private.pem", first)
        self.assertEqual(first, self.build().read_bytes())


if __name__ == "__main__":
    unittest.main()
