"""Per-user model location, independent of the app install and campaign data."""
import json
import os
from pathlib import Path
import shutil
import tempfile


def preference():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "RPGCompanion" / "model-storage.json"


def current():
    try:
        value = json.loads(preference().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(value, str) or not Path(value).is_absolute() or "\x00" in value:
        raise ValueError("Invalid model location")
    return Path(value)


def select(parent):
    parent = Path(parent)
    if not parent.is_absolute() or not parent.is_dir():
        raise ValueError("Select an available drive or folder.")
    target = parent if parent.name.casefold() == "chronicler models" else parent / "Chronicler Models"
    if target.is_symlink() or target.is_junction():
        raise ValueError("Select a direct folder.")
    target.mkdir(exist_ok=True)
    with tempfile.TemporaryFile(dir=target) as probe:
        probe.write(b"ok")
        probe.flush()
    shutil.disk_usage(target)
    pref = preference()
    pref.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=pref.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_text(json.dumps(str(target)), encoding="utf-8")
        os.replace(temp, pref)
    finally:
        temp.unlink(missing_ok=True)
    return target


def status():
    try:
        location = current()
    except (ValueError, OSError):
        return "Could not read the saved location. Choose a folder again."
    if location is None:
        return "No model drive selected."
    try:
        if location.is_dir():
            free = shutil.disk_usage(location).free / 2**30
            return f"{location}\n{free:.1f} GiB free"
    except OSError:
        pass
    return f"{location}\nUnavailable. Reconnect this drive or choose another folder."
