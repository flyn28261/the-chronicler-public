"""Stable launcher. Start.bat keeps using this entry point across desktop upgrades."""
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
RESTART = 75


def selected(base, name):
    if not name:
        return base
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-[0-9a-f]{12}", name):
        raise ValueError("Invalid update selection")
    child = base / ".updates" / name
    if child.resolve() != child or not (child / "app.py").is_file():
        raise ValueError("Missing update")
    return child


def pointer(base, filename):
    path = base / filename
    return path.read_text(encoding="ascii").strip() if path.exists() else ""


def save(base, filename, value):
    tmp = base / (filename + "." + uuid.uuid4().hex + ".tmp")
    tmp.write_text(value, encoding="ascii")
    tmp.replace(base / filename)


def launch(base=BASE, run=subprocess.run):
    pending = ""
    while True:
        try:
            current = pointer(base, ".active")
            directory = selected(base, pending or current)
        except (OSError, ValueError):
            if pending:
                pending = ""
                continue
            (base / ".active").unlink(missing_ok=True)
            current, directory = "", base
        python = directory / ".venv" / "Scripts" / "python.exe"
        if not python.is_file() and directory != base and (directory / "windows.lock").read_bytes() == (base / "windows.lock").read_bytes():
            python = base / ".venv" / "Scripts" / "python.exe"
        env = dict(os.environ, CHRONICLER_HOME=str(base), CHRONICLER_TRIAL=pending)
        try:
            status = run([str(python), str(directory / "app.py")], cwd=directory, env=env).returncode
        except OSError:
            status = 1
        # A trial becomes active only after Tk has built its main window.
        if pending and pointer(base, ".active") != pending:
            print("The update could not start. Reopening the previous version.")
            pending = ""
            continue
        if status != RESTART:
            return status
        pending = pointer(base, ".next")
        (base / ".next").unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(launch())
