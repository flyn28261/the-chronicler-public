"""Isolated Windows CPU integration check using synthetic speech."""
from pathlib import Path
import hashlib
import os
import sys
import contextlib
import tempfile
import urllib.request
import zipfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_ai as ai
import core

URL = "https://github.com/ggml-org/whisper.cpp/releases/download/v1.8.2/whisper-bin-x64.zip"
DIGEST = "b1514ebc099765e39fa37eb780b92a140a94c86bb0b3b3d98226b38825979732"
MODEL = "ggml-tiny.en.bin"
MODEL_SHA = "921e4cf8686fdd993dcd081a5da5b6c365bfde1162e72b08d75ac75289920b1f"


def check(wav):
    with tempfile.TemporaryDirectory(prefix="Local AI & audio ") as tmp:
        root = Path(tmp)
        archive = root / "tool.zip"
        urllib.request.urlretrieve(URL, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Unexpected whisper.cpp archive")
        with zipfile.ZipFile(archive) as z:
            z.extractall(root)
        cli, = root.rglob("whisper-cli.exe")
        turbo = os.getenv("TEST_TURBO") == "true"
        print("Checking", ai.SPEECH if turbo else MODEL, flush=True)
        config = dict(SPEECH=MODEL, SHA=MODEL_SHA, URL=ai.URL.replace(ai.SPEECH, MODEL))
        with patch.multiple(ai, **config) if not turbo else contextlib.nullcontext():
            ai.download_speech(root, print)
            model = ai.Speech(root, cli, True)
            campaign = core.create_campaign(root, "Demo", "Player", "Fantasy")
            ai.probe_speech(model, print)
            text = core.transcribe(ai.client("Local", model, None), ai.SPEECH, campaign, wav)
            print("Synthetic transcription", text)
            if not any(word in text.casefold() for word in ("silver", "castle", "key")):
                raise AssertionError("Could not recognize the sample sentence")
            print("PASS: real whisper.cpp local CPU speech recognition")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
