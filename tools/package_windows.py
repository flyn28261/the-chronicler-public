"""Build a release from explicit inputs only. No private keys or user files."""
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build_feed
import release_trust

PUBLISHER = "J6DeAW8pOn82DU7RDTrBssNsb2gQF/Akl0IxDxTONJ4="
EXTRAS = """Start.bat|tools/windowed.py|Setup.bat|TheChronicler.ico|START HERE.txt|FOUNDRY START HERE.txt|README.md|GUIDE.md|SECURITY.md|PRIVACY.md|LICENSE|LICENSE-GPL-3.0|LICENSE-MIT|ROADMAP.md|AUDIT-044.md|TEST RESULTS.txt|Foundry_Companion/INSTALL.txt|docs/settings.webp|docs/extension.webp|update.json|release-public.json|publisher.pub""".split("|")


def require(check, reason):
    if not check:
        raise ValueError(reason)


def package(root, dest, tag):
    feed = json.loads((root / "update.json").read_bytes())
    proof = json.loads((root / "release-public.json").read_bytes())
    require((root / "publisher.pub").read_text().strip() == PUBLISHER, "Publisher mismatch")
    release_trust.verify(feed, proof, root)
    version = feed["version"]
    require(tag == "v" + version == "v" + build_feed.VERSION, "Tag mismatch")
    require(build_feed.build(root, feed["notes"]) == feed, "Files differ from manifest")
    from chronicler_icon import icon_bytes
    require((root / "TheChronicler.ico").read_bytes() == icon_bytes(), "Icon differs from update")
    files = dict(feed["files"])
    for name in EXTRAS + [f"RELEASE-{version}.md"]:
        files[name] = None
    locked = {}
    for line in (root / "windows.lock").read_text().splitlines():
        match = re.fullmatch(r"([a-zA-Z0-9_.-]+)==([\w.]+) --hash=sha256:([a-f0-9]{64})", line)
        require(match, "Unexpected lock entry")
        name, ver, digest = match.groups()
        locked[digest] = name.lower().replace("-", "_") + "-" + ver + "-"
    for wheel in sorted((root / "wheels").glob("*.whl")):
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        require(digest in locked and wheel.name.lower().startswith(locked.pop(digest)), "Unlisted wheel")
        files[wheel.relative_to(root).as_posix()] = digest
    require(not locked, "Missing wheels")
    folder = f"Chronicler-Public-{version}"
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / (folder + "-Windows.zip")
    with zipfile.ZipFile(out, "w") as z:
        for name in sorted(files):
            src = root / name
            require(src.resolve() == src and src.is_file(), "Invalid package path")
            item = zipfile.ZipInfo(folder + "/" + name)
            item.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(item, src.read_bytes())
    with zipfile.ZipFile(out) as z:
        require(z.testzip() is None, "Bad archive")
        for name, expected in files.items():
            content = z.read(folder + "/" + name)
            require(content == (root / name).read_bytes(), "Archive mismatch")
            if expected:
                require(hashlib.sha256(content).hexdigest() == expected, "Bad file digest")
    checksum = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".zip.sha256").write_bytes(f"{checksum}  {out.name}\n".encode())
    return out


if __name__ == "__main__":
    print(package(ROOT, ROOT / "dist", sys.argv[1]))
