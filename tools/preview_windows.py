"""Stage a disposable, clearly labeled preview for branch tests only."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile

from pathlib import Path
import package_windows as pw


def stage():
    root = pw.ROOT
    dest = root / "preview" / "Chronicler-0.6.0-Preview"
    feed = json.loads((root/"update.json").read_bytes())
    pw.require((root/"PREVIEW.txt").is_file() and feed["version"] == "0.6.0", "Wrong branch")
    pw.require(pw.build_feed.build(root, feed["notes"]) == feed, "Manifest mismatch")
    files = set(feed["files"]) | (set(pw.EXTRAS) - {"release-public.json"})
    files.update({"PREVIEW.txt", "RELEASE-0.6.0.md", "RELEASE-0.5.2.md", "PACKAGING.md"})
    hashes = {line.split("--hash=sha256:")[1] for line in (root/"windows.lock").read_text().splitlines()}
    for wheel in (root/"wheels").glob("*.whl"):
        hashes.remove(hashlib.sha256(wheel.read_bytes()).hexdigest())
        files.add(wheel.relative_to(root).as_posix())
    pw.require(not hashes, "Missing wheels")
    dest.mkdir(parents=True)
    for name in sorted(files):
        src = root/name
        pw.require(src.resolve() == src and src.is_file(), "Unexpected path")
        (dest/name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, dest/name)
    with tempfile.TemporaryDirectory() as venv:
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
        python = str(Path(venv) / "Scripts" / "python.exe")
        subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check", "--no-index",
                        "--find-links=wheels", "--require-hashes", "--only-binary=:all:", "-r", "windows.lock"],
                        check=True, cwd=dest)
        subprocess.run([python, "-B", "-c", """
import app, tkinter as tk
from unittest.mock import patch
import tempfile
from pathlib import Path
assert app.PREVIEW and app.ROOT.name == 'preview-campaigns'
with tempfile.TemporaryDirectory() as tmp, patch.object(app,'ROOT',Path(tmp)), patch.object(app.App,'refresh_devices'):
    root = tk.Tk()
    ui = app.App(root)
    root.update_idletasks()
    ui.show_local()
    assert ui.mode.get() == 'Local' and not ui.live.get() and not ui.upload.get()
    assert ui.local.model.get() == 'qwen3:8b' and 'Preview' in root.title()
    ui.close()
"""], cwd=dest, check=True, timeout=45)
    pw.require({p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()} == files,
               "Unexpected file in smoke-tested preview")
    print("PASS: preview opened with isolated campaigns, Local selected and consent off")


if __name__ == "__main__":
    stage()
