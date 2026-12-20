"""Read the Chronicler update feed anonymously first. No application data goes to GitHub."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

import launcher
import release_trust

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("CHRONICLER_HOME", HERE)).resolve()
REPO = "flyn28261/the-chronicler-public"
API = "https://api.github.com/repos/" + REPO + "/contents/"
VERSION = "0.5.0"
LIMIT = 1024 * 1024
REQUIRED = {"app.py", "updater.py", "launcher.py", "windows.lock", "core.py",
            "Foundry_Companion/manifest.json", "Foundry_Companion/popup.html",
            "Foundry_Companion/popup.js", "Foundry_Companion/popup.css",
            "Foundry_Companion/capture.js", "Foundry_Companion/worker.js"}


class AccessError(Exception):
    pass


class UpdateError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise UpdateError("Unexpected redirect")


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}', value):
        raise UpdateError("Invalid version")
    return tuple(map(int, value.split(".")))


def credentials():
    for key in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(key):
            return os.environ[key].strip()
    # Only use the installed GitHub CLI, never a binary from the app directory.
    for folder in ("ProgramFiles", "LOCALAPPDATA"):
        if not os.environ.get(folder):
            continue
        exe = Path(os.environ[folder]) / ("Programs/GitHub CLI" if folder == "LOCALAPPDATA" else "GitHub CLI") / "gh.exe"
        if exe.is_file():
            out = subprocess.run([str(exe), "auth", "token", "--hostname", "github.com"],
                                 capture_output=True, timeout=12, text=True,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if out.returncode == 0 and out.stdout.strip():
                return out.stdout.strip()
    raise AccessError()


def fetch(path, token):
    if token is not None and (not token or not token.isascii() or any(ch.isspace() for ch in token)):
        raise AccessError()
    req = Request(API + path + "?ref=main", headers={
        "User-Agent": "The-Chronicler-Updater/" + VERSION,
        "Accept": "application/vnd.github.raw+json",
        "Cache-Control": "no-cache"})
    if token is not None:
        req.add_unredirected_header("Authorization", "Bearer " + token)
    try:
        with build_opener(NoRedirect).open(req, timeout=20) as response:
            data = response.read(LIMIT + 1)
    except HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise AccessError() from None
        raise
    if len(data) > LIMIT:
        raise UpdateError("Oversized update file")
    return data


def validate(feed):
    version(feed["version"])
    files = feed["files"]
    if feed.get("format") != 1 or not isinstance(files, dict) or not REQUIRED.issubset(files) or len(files) > 80:
        raise UpdateError("Unsupported release format")
    if not isinstance(feed.get("notes"), str) or len(feed["notes"]) > 1500:
        raise UpdateError("Invalid notes")
    for name, checksum in files.items():
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,63}\.py|windows\.lock|Foundry_Companion/[a-z][a-z0-9_]{0,63}\.(?:js|json|css|html)', name):
            raise UpdateError("Invalid file")
        if name.split(".")[0].upper() in {"CON","AUX","PRN","NUL",*(f"{p}{i}" for p in ("COM","LPT") for i in range(10))}:
            raise UpdateError("Invalid filename")
        if not re.fullmatch(r'[0-9a-f]{64}', checksum):
            raise UpdateError("Invalid checksum")
    return feed


def check(token=None):
    feed = validate(json.loads(fetch("update.json", token)))
    if version(feed["version"]) <= version(VERSION):
        return None
    if not (HOME / "publisher.pub").is_file():
        raise release_trust.UntrustedRelease()
    try:
        proof = json.loads(fetch("release-public.json", token))
    except AccessError:
        raise release_trust.UntrustedRelease() from None
    release_trust.verify(feed, proof, HOME)
    return {**feed, "_proof": proof}


def discover(token=None):
    if token:
        return check(token), token
    try:
        return check(), None
    except AccessError:
        access = credentials()
        return check(access), access


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare_runtime(folder, base):
    lock = folder / "windows.lock"
    python = base / ".venv" / "Scripts" / "python.exe"
    def command(*args):
        subprocess.run([str(arg) for arg in args], cwd=folder, check=True,
                       timeout=360, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if lock.read_bytes() != (base / "windows.lock").read_bytes():
        command(sys.executable, "-I", "-m", "venv", folder / ".venv")
        python = folder / ".venv" / "Scripts" / "python.exe"
        command(python, "-I", "-m", "pip", "--isolated", "install", "--require-hashes",
                "--only-binary=:all:", "--disable-pip-version-check", "-r", lock)
    command(python, "-I", "-m", "pip", "check")
    command(python, "-I", "-c", "import sys;sys.path.insert(0,'.');import app,updater;assert updater.VERSION=="+repr(folder.name[1:].split('-')[0]))


def install(feed, token, progress, base=HOME, source=HERE):
    validate(feed)
    if version(feed["version"]) <= version(VERSION):
        raise UpdateError("Version has already been installed")
    release_trust.verify(feed, feed.get("_proof"), base)
    if launcher.selected(base, launcher.pointer(base, ".active")) != source:
        raise UpdateError("Another copy was updated")
    updates = base / ".updates"
    updates.mkdir(exist_ok=True)
    if updates.resolve() != updates:
        raise UpdateError("Unsafe destination")
    folder = updates / ("v" + feed["version"] + "-" + uuid.uuid4().hex[:12])
    folder.mkdir()
    try:
        for n, (name, expected) in enumerate(feed["files"].items(), 1):
            progress(f"Verifying update files {n}/{len(feed['files'])}…")
            old = source / name
            data = old.read_bytes() if old.is_file() and old.resolve()==old else None
            if data is None or digest(data) != expected:
                data = fetch(name, token)
            if digest(data) != expected:
                raise UpdateError("The published files changed")
            dest = folder / name
            dest.parent.mkdir(exist_ok=True)
            if name.endswith(".py"):
                compile(data, name, "exec")
            dest.write_bytes(data)
        (folder / "update.json").write_text(json.dumps({k:v for k,v in feed.items() if k!="_proof"}), encoding="utf-8")
        progress("Checking dependencies and testing startup…")
        prepare_runtime(folder, base)
        launcher.save(base, ".next", folder.name)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def confirm_start():
    trial = os.environ.get("CHRONICLER_TRIAL")
    if trial and launcher.selected(HOME, trial) == HERE:
        launcher.save(HOME, ".previous", launcher.pointer(HOME, ".active"))
        launcher.save(HOME, ".active", trial)


def installation_status(home=HOME, here=HERE):
    """Describe the actual running folder without assuming a successful restart."""
    if here == home:
        return f"Running v{VERSION} • Original installation"
    current = f"Running v{VERSION} • Desktop update"
    try:
        previous = launcher.pointer(home, ".previous")
        prior = launcher.selected(home, previous)
        old = json.loads((prior / "update.json").read_text(encoding="utf-8"))["version"]
        if (isinstance(old, str) and re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2}", old)
                and version(old) < version(VERSION)):
            return f"Running v{VERSION} • Updated from v{old}"
    except (OSError, ValueError, KeyError, TypeError, UpdateError):
        pass
    return current
