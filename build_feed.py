"""Run after changing updater.VERSION and before committing a new desktop release."""
import json
from pathlib import Path
from updater import VERSION, digest, validate


def build(root, notes):
    files = [root / "windows.lock"]
    files.extend(f for f in root.glob("*.py") if not f.name.startswith("test_") and f.name != "build_feed.py")
    files.extend(f for f in (root / "Foundry_Companion").iterdir() if f.suffix in {".js", ".json", ".css", ".html"})
    return validate(dict(format=1,version=VERSION,notes=notes,
                         files={f.relative_to(root).as_posix():digest(f.read_bytes()) for f in sorted(files)}))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("notes")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    (root / "update.json").write_bytes((json.dumps(build(root,args.notes), indent=2)+"\n").encode("utf-8"))
