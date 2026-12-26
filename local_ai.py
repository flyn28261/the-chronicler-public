"""Optional Windows inference engines. No automatic installs or cloud retries."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import urllib.request

MODES = ("Local", "Hybrid", "Cloud")
MODELS = ("qwen3:8b", "qwen3:14b")
SPEECH = "ggml-large-v3-turbo.bin"
SHA = "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69"
URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/" + SPEECH
BATCH = 11500
LOCK = threading.RLock()
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class LocalError(RuntimeError):
    """Only fixed, user-safe messages. Never expose command or server output."""


def require_folder(root):
    if not root or not root.is_absolute():
        raise LocalError("Choose a local drive in Settings.")
    if os.name == "nt" and root.drive.startswith("\\\\"):
        raise LocalError("Choose a local disk, not a network share.")
    if not root.is_dir() or any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)):
        raise LocalError("Choose an available local drive in Settings.")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(root.anchor) not in (2, 3):
            raise LocalError("Choose a local disk, not a network share.")
    return root


def validate_cli(path, expected):
    if not path or not path.is_absolute() or path.name.lower() != expected or not path.is_file() or path.is_symlink():
        raise LocalError("Select the installed " + expected + " in Local AI setup.")
    require_folder(path.parent)
    return path


def clean_env():
    return {k: v for k, v in os.environ.items() if k.upper() in {
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "HOME",
        "LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "PROGRAMFILES", "COMSPEC",
        "HOMEDRIVE", "HOMEPATH", "CUDA_PATH", "PATHEXT", "NUMBER_OF_PROCESSORS"}}


def hardware():
    smi = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvidia-smi.exe"
    try:
        result = subprocess.run([str(smi), "--query-gpu=name,memory.free,memory.total",
                                 "--format=csv,noheader,nounits"], timeout=6, check=True,
                                capture_output=True, text=True, creationflags=HIDDEN, env=clean_env())
        name, free, total = result.stdout.splitlines()[0].rsplit(",", 2)
        return f"{name} • {int(free):,} of {int(total):,} MiB free"
    except (ValueError, IndexError, OSError, subprocess.SubprocessError):
        return "NVIDIA memory unavailable. CPU processing may still work."


def verify(path):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != SHA:
            raise LocalError("Whisper model failed verification. Move the damaged file aside and retry setup.")


def download_speech(root, report):
    target = require_folder(root) / SPEECH
    if target.exists():
        verify(target)
        return
    if shutil.disk_usage(root).free < 3 * 1024**3:
        raise LocalError("Free at least 3 GiB for the Whisper download.")
    with tempfile.TemporaryDirectory(dir=root) as d:
        part = Path(d) / SPEECH
        with urllib.request.urlopen(URL, timeout=90) as response, part.open("wb") as out:
            if not response.geturl().startswith("https://"):
                raise LocalError("Download did not use HTTPS.")
            while block := response.read(1024**2):
                out.write(block)
                if out.tell() > 2 * 1024**3:
                    raise LocalError("Unexpected model size. Download stopped.")
                if out.tell() % (16 * 1024**2) == 0:
                    report(f"Whisper • {out.tell() // 1024**2} MiB downloaded")
        verify(part)
        if target.exists():
            verify(target)
        else:
            part.rename(target)


class Speech:
    def __init__(self, root, cli, cpu=False):
        self.root, self.cli, self.cpu = root, cli, cpu
        self.stamp = None

    def check(self):
        validate_cli(self.cli, "whisper-cli.exe")
        path = require_folder(self.root) / SPEECH
        if not path.is_file() or path.is_symlink():
            raise LocalError("Download the Whisper model in Settings first.")
        stat = path.stat()
        stamp = (stat.st_size, stat.st_mtime_ns, stat.st_ino)
        if self.stamp != stamp:
            verify(path)
            self.stamp = stamp
        return path

    def create(self, *, file, model, prompt, probe=False):
        with LOCK, tempfile.TemporaryDirectory() as folder:
            weights = self.check()
            output = Path(folder) / "speech"
            cmd = [str(self.cli), "-m", str(weights), "-f", str(Path(file.name).resolve()),
                   "-l", "en", "-nt", "-otxt", "-of", str(output), "-t", "4"]
            if self.cpu:
                cmd.append("-ng")
            try:
                subprocess.run(cmd, cwd=self.cli.parent, env=clean_env(), check=True, timeout=600,
                               creationflags=HIDDEN, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                value = output.with_suffix(".txt").read_text(encoding="utf-8-sig").strip()
            except (OSError, UnicodeError, subprocess.SubprocessError):
                raise LocalError("Whisper failed. Check its DLLs and model or try CPU mode. Audio retained.") from None
            if not value and not probe:
                raise LocalError("Whisper returned no speech. Check the recording and retry.")
            return value


def own_process_tree(proc):
    """Close only this server and its workers, including after an unexpected GUI exit."""
    if os.name != "nt":
        return None
    import ctypes as c
    from ctypes.wintypes import HANDLE, DWORD, BOOL

    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, including the nested basic limits.
    class Basic(c.Structure):
        _fields_ = [("user", c.c_int64), ("total", c.c_int64), ("flags", DWORD),
                    ("min", c.c_size_t), ("max", c.c_size_t), ("count", DWORD),
                    ("cpu", c.c_size_t), ("priority", DWORD), ("schedule", DWORD)]

    class Extended(c.Structure):
        _fields_ = [("basic", Basic), ("counters", c.c_uint64 * 6),
                    ("memory", c.c_size_t * 4)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateJobObjectW
    create.argtypes, create.restype = (c.c_void_p, c.c_wchar_p), HANDLE
    configure = kernel.SetInformationJobObject
    configure.argtypes, configure.restype = (HANDLE, c.c_int, c.c_void_p, DWORD), BOOL
    assign = kernel.AssignProcessToJobObject
    assign.argtypes, assign.restype = (HANDLE, HANDLE), BOOL
    close = kernel.CloseHandle
    close.argtypes, close.restype = (HANDLE,), BOOL
    job = create(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    try:
        limits = Extended()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not configure(job, 9, c.byref(limits), c.sizeof(limits)):
            raise c.WinError(c.get_last_error())
        if not assign(job, int(proc._handle)):  # CPython Windows process handle
            raise c.WinError(c.get_last_error())
    except BaseException:
        close(job)
        raise
    return lambda: close(job)


class Ollama:
    """A separate loopback-only server for the selected model directory."""
    def __init__(self):
        self.process = self.root = self.exe = self.port = None
        self.close_job = None

    def stop(self):
        with LOCK:
            proc = self.process
            close_job, self.close_job = self.close_job, None
            if close_job:
                close_job()
            if proc and proc.poll() is None:
                if not close_job:
                    proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            self.process = None

    def request(self, endpoint, payload=None, timeout=600, progress=None):
        if not self.process or self.process.poll() is not None:
            raise LocalError("Local Ollama stopped. Check its installation.")
        # Direct socket only. No environmental proxies, redirects or cloud destinations.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            conn.request("GET" if payload is None else "POST", "/api/" + endpoint,
                         None if payload is None else json.dumps(payload).encode(),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise LocalError("Ollama rejected the request. Check the model, memory and installation.")
            while True:
                raw = response.readline(2**21) if progress else response.read(2**21)
                if not raw or len(raw) >= 2**21:
                    raise LocalError("Incomplete Ollama response. Retry locally.")
                item = json.loads(raw)
                if not isinstance(item, dict) or "error" in item:
                    raise LocalError("Local model error. Check disk space and try the smaller model.")
                if not progress or item.get("status") == "success":
                    return item
                if item.get("total"):
                    progress(f"Ollama layer • {100*item.get('completed',0)/item['total']:.0f}%")
        except (OSError, ValueError, http.client.HTTPException):
            raise LocalError("Could not reach local Ollama. Retry setup or select a smaller model.") from None
        finally:
            conn.close()

    def start(self, root, exe):
        require_folder(root)
        validate_cli(exe, "ollama.exe")
        if self.process and self.process.poll() is None and (root, exe) == (self.root, self.exe):
            return
        self.stop()
        models = root / "ollama"
        models.mkdir(exist_ok=True)
        require_folder(models)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        env = dict(clean_env(), OLLAMA_HOST=f"127.0.0.1:{self.port}", OLLAMA_NO_CLOUD="1",
                   OLLAMA_MODELS=str(models), OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_NUM_PARALLEL="1")
        self.process = subprocess.Popen([str(exe), "serve"], env=env, cwd=exe.parent,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, creationflags=HIDDEN)
        try:
            self.close_job = own_process_tree(self.process)
        except OSError:
            self.stop()
            raise LocalError("Windows could not supervise the local Ollama service. Check desktop permissions.") from None
        self.root, self.exe = root, exe
        for _ in range(40):
            if self.process.poll() is not None:
                break
            try:
                self.request("version", timeout=1)
                return
            except LocalError:
                time.sleep(.25)
        self.stop()
        raise LocalError("Local Ollama could not start. Check the installed Windows version.")

    def ready(self, model):
        if model not in MODELS:
            raise LocalError("Choose a supported local text model.")
        tags = self.request("tags").get("models", [])
        if not any(t.get("name") == model and not t.get("remote_model") for t in tags):
            raise LocalError("Download the selected Qwen model on this drive first.")
        info = self.request("show", {"model": model})
        if info.get("remote_model") or info.get("remote_host") or not info.get("model_info"):
            raise LocalError("This model could not be verified as local.")

    def install(self, root, exe, model, report):
        with LOCK:
            if model not in MODELS:
                raise LocalError("Unsupported model.")
            self.start(root, exe)
            if not any(t.get("name") == model for t in self.request("tags").get("models", [])):
                need = 12 if model == MODELS[1] else 7
                if shutil.disk_usage(root).free < need * 1024**3:
                    raise LocalError(f"Free at least {need} GiB for this model.")
                self.request("pull", {"model": model, "stream": True}, progress=report)
            self.ready(model)


class Text:
    def __init__(self, server, root, exe):
        self.server, self.root, self.exe = server, root, exe

    def create(self, *, model, instructions, input, max_output_tokens, store=False):
        with LOCK:
            self.server.start(self.root, self.exe)
            self.server.ready(model)
            count = min(max_output_tokens, 3072)
            if len((instructions + input).encode()) + count + 256 > 24576:
                raise LocalError("Request too large for local context. Shorten the question or disable references.")
            data = self.server.request("chat", {
                "model": model, "stream": False, "think": False, "keep_alive": "60s",
                "messages": [{"role":"system", "content":instructions},
                             {"role":"user", "content":input}],
                "options": {"temperature":0.1, "num_ctx":24576, "num_predict":count}})
            value = (data.get("message") or {}).get("content")
            if data.get("done") is not True or data.get("done_reason") != "stop" or not isinstance(value,str) or not value.strip():
                raise LocalError("Incomplete local answer. No report was replaced. Try shorter input.")
            return SimpleNamespace(output_text=value)


def client(mode, speech, responses):
    if mode not in MODES[:2]:
        raise LocalError("Choose a processing mode.")
    return SimpleNamespace(mode=mode, audio=SimpleNamespace(transcriptions=speech), responses=responses)


def probe_speech(speech, report):
    import wave
    report("Verifying Whisper and decoding a synthetic silent WAV…")
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "check.wav"
        with wave.open(str(wav), "wb") as stream:
            stream.setparams((1, 2, 16000, 0, "NONE", "NONE"))
            stream.writeframes(bytes(32000))
        with wav.open("rb") as stream:
            speech.create(file=stream, model=SPEECH, prompt="", probe=True)
    report("Whisper decoded the test file. Try a short recording to check speech quality.")


def smoke_test(speech, text, model, report):
    probe_speech(speech, report)
    report("Checking local Qwen generation…")
    text.create(model=model, instructions="Answer briefly in English.",
                input="A crawler finds a key. What did they find?", max_output_tokens=80)
    report("Whisper decoded the test file and Qwen answered. " + hardware())
