"""Shared coverage checks and output safeguards."""

import hashlib, json, os, uuid, shutil
from pathlib import Path


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def write(path, text):
    path = Path(path)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def publish(path, text):
    if path.exists() and read(path) != text:
        backup = path.parent / "versions"
        backup.mkdir(exist_ok=True)
        shutil.copyfile(
            path, backup / (path.stem + "-" + uuid.uuid4().hex[:10] + path.suffix)
        )
    write(path, text)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def complete(response):
    if getattr(response, "status", "completed") != "completed" or getattr(
        response, "incomplete_details", None
    ):
        raise ValueError("Incomplete AI response")
    text = response.output_text.strip()
    if not text:
        raise ValueError("Empty AI response")
    return text


def gaps(session, transcripts=True):
    missing = []
    marker = session / "recording.json"
    if marker.exists():
        state = json.loads(read(marker))
        if state.get("state") != "closed":
            missing.append("interrupted recording")
        if state.get("gaps"):
            missing.append("audio input interruption")
        if not list(session.glob("*.block.json")):
            missing.append("no completed blocks")
    if any((session / "pending").glob("*s")):
        missing.append("pending recovery")
    for f in session.glob("*.block.json"):
        block = json.loads(read(f))
        for label in block["tracks"]:
            wav = session / (f.name.split(".")[0] + "-" + label + ".wav")
            if not wav.is_file():
                missing.append(wav.name)
    if transcripts:
        for wav in sorted(session.glob("*.wav")):
            if not read(wav.with_suffix(".transcript.txt")).strip():
                missing.append(wav.stem + " transcript")
    return missing


def banner(session, partial):
    missing = gaps(session)
    if missing and not partial:
        raise ValueError(
            "Incomplete session. Process missing tracks or explicitly select partial draft."
        )
    return (
        ("# PARTIAL — review gaps before sharing\n" + ", ".join(missing) + "\n\n")
        if missing
        else ""
    )


def safe_error(error):
    from local_ai import LocalError
    if isinstance(error, LocalError):
        return str(error)
    name = type(error).__name__
    if name in ("AuthenticationError", "PermissionDeniedError"):
        return "API access denied. Check your key and model permissions."
    if name == "RateLimitError":
        return "API limit reached. Check billing and retry later."
    if isinstance(error, OSError):
        return "Storage or device error. Check available space and access."
    if isinstance(error, ValueError):
        return "Incomplete or invalid input or response. Review coverage, permissions and selected files."
    return "Operation failed. Check connection, model settings and available storage, then retry."
