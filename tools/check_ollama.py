"""Opt-in Windows CPU smoke test using disposable model storage and made-up data."""
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import time
import urllib.request
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_ai as ai

URL = "https://github.com/ollama/ollama/releases/download/v0.40.26/ollama-windows-amd64.zip"
DIGEST = "29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891"


def check():
    with tempfile.TemporaryDirectory(prefix="Ollama test ") as tmp:
        root = Path(tmp)
        if shutil.disk_usage(root).free < 9 * 2**30:
            raise RuntimeError("The temporary drive needs 9 GiB for this test.")
        archive = root / "ollama.zip"
        print("Fetching the Windows runtime", flush=True)
        with urllib.request.urlopen(URL, timeout=90) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out, 2**20)
        with archive.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != DIGEST:
                raise ValueError("Unexpected Ollama archive")
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                if any(tag in entry.filename.lower() for tag in ("cuda", "vulkan", "rocm")):
                    continue
                z.extract(entry, root)
        archive.unlink()
        exe, = root.rglob("ollama.exe")
        models = root / "Chronicler Models"
        models.mkdir()
        model = ai.MODELS[0]
        server = ai.Ollama()
        try:
            print("Installing", model, flush=True)
            server.install(models, exe, model, lambda _: None)
            print("Checking the text model", flush=True)
            result = ai.Text(server, models, exe).create(
                model=model, instructions="Answer with one word.",
                input="The party found a silver key. What color was the key?", max_output_tokens=32)
            if "silver" not in result.output_text.casefold():
                raise RuntimeError("Expected the key color in the answer")
            print("PASS: local Qwen answered the campaign question on Windows CPU")
        finally:
            server.stop()
            # A worker can still be releasing its mapped DLLs after the server exits.
            # Confirm the directory can actually be removed on Windows.
            for attempt in range(30):
                try:
                    shutil.rmtree(root / "lib")
                    break
                except PermissionError:
                    if attempt == 29:
                        raise
                    time.sleep(.1)
            print("PASS: released Ollama runtime files")


if __name__ == "__main__":
    check()
