"""Settings and optional local-only work. Read all Tk fields on the UI thread."""
from pathlib import Path
import os
from tkinter import ttk, messagebox, filedialog
import tkinter as tk
import webbrowser

import core
import local_ai as ai
import model_storage


class Panel:
    def __init__(self, app, parent):
        self.app = app
        self.server = ai.Ollama()
        self.paths = {"whisper-cli.exe": None, "ollama.exe": None}
        self.labels = {}
        self.cpu = tk.BooleanVar()
        self.model = tk.StringVar(value=ai.MODELS[0])
        box = ttk.LabelFrame(parent, text="Local AI setup", padding=10)
        box.pack(fill="x", pady=6)

        def note(value):
            ttk.Label(box, text=value, wraplength=555, style="Small.TLabel").pack(anchor="w", pady=3)

        def row():
            bar = ttk.Frame(box)
            bar.pack(anchor="w", pady=3)
            return bar

        def button(bar, text, fn):
            return app.btn(bar, text, fn, True)

        note("1   Select a local model drive. Changing it leaves existing files in place.")
        app.storage_status = tk.StringVar(value=model_storage.status())
        ttk.Label(box, textvariable=app.storage_status, wraplength=510).pack(anchor="w")
        bar = row()
        app.storage_picker = button(bar, "Choose drive or folder", app.pick_model_drive)
        button(bar, "Refresh space", lambda: app.storage_status.set(model_storage.status()))
        button(bar, "Check GPU", lambda: app.launch(lambda: app.event("status", ai.hardware())))
        note("2   Install the Windows tools once. Select trusted executables each launch. "
             "Whisper handles English audio. Ollama handles local text.")
        for name, label, link in [
            ("whisper-cli.exe", "Whisper releases", "https://github.com/ggml-org/whisper.cpp/releases"),
            ("ollama.exe", "Ollama for Windows", "https://ollama.com/download/windows")]:
            bar = row()
            button(bar, label, lambda url=link: webbrowser.open(url))
            self.labels[name] = button(bar, "Select " + name, lambda n=name: self.pick(n))
        note("3   Download models once per drive. Hybrid only needs Whisper. "
             "Choose 8B for live play or try 14B after recording.")
        bar = row()
        model = ttk.Combobox(bar, textvariable=self.model, values=ai.MODELS, width=14, state="readonly")
        model.pack(side="left")
        app.locked.append((model, "readonly"))
        button(bar, "Get Whisper", lambda: self.setup("Whisper"))
        button(bar, "Get Qwen", lambda: self.setup("Qwen"))
        cpu = ttk.Checkbutton(box, text="Use CPU for Whisper (four threads)", variable=self.cpu)
        cpu.pack(anchor="w")
        app.locked.append((cpu, "normal"))
        bar = row()
        button(bar, "Test Whisper", lambda: self.setup("Speech test"))
        button(bar, "Test local AI", lambda: self.setup("Test"))
        bar = row()
        button(bar, "Transcribe locally", self.transcribe)
        button(bar, "Stop Ollama", lambda: app.launch(self.stop))
        self.result = tk.StringVar(value="Test uses generated audio and a sample sentence only.")
        ttk.Label(box, textvariable=self.result, wraplength=525).pack(anchor="w", pady=4)

    def stop(self):
        self.server.stop()
        self.app.event("local_result", "Chronicler’s Ollama service stopped.")

    def pick(self, name):
        opts = {}
        if name == "ollama.exe" and os.getenv("LOCALAPPDATA"):
            opts["initialdir"] = str(Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama")
        f = filedialog.askopenfilename(parent=self.app.root, title="Select installed " + name,
                                       filetypes=[(name, name)], **opts)
        if not f:
            return
        try:
            path = ai.validate_cli(Path(f), name)
        except ai.LocalError as error:
            messagebox.showwarning("Local AI", str(error))
            return
        if messagebox.askyesno("Trust installed tool?", f"Allow The Chronicler to run this program during this launch? Only approve your trusted installation.\n\n{path}", default="no"):
            self.paths[name] = path
            self.labels[name].configure(text="Selected • " + name)
            self.result.set("Tool selected. Test local AI again after changes.")

    def folder(self):
        try:
            return ai.require_folder(model_storage.current())
        except (ValueError, OSError):
            raise ai.LocalError("Choose a local model folder again.") from None

    def speech(self, root):
        return ai.Speech(root, self.paths["whisper-cli.exe"], self.cpu.get())

    def text(self, root):
        return ai.Text(self.server, root, self.paths["ollama.exe"])

    def setup(self, task):
        try:
            root = self.folder()
            model = self.model.get()
            exe = self.paths["ollama.exe"]
            if task in ("Test", "Qwen"):
                ai.validate_cli(exe, "ollama.exe")
        except ai.LocalError as error:
            messagebox.showwarning("Local AI", str(error))
            return
        speech, text = self.speech(root), self.text(root)
        if task in ("Whisper", "Qwen"):
            what = "Whisper Large v3 Turbo from Hugging Face (1.62 GB)" if task == "Whisper" else model + " from Ollama (about 5–10 GB)"
            if not messagebox.askyesno("Download model", f"Download {what} if missing?\n{root}\nNo campaign material is sent. Let the download finish before closing."):
                return

        def report(value):
            self.app.event("local_result", value)

        @self.app.ai_activity("Local setup • " + task)
        def work():
            report("Checking files…")
            try:
                if task == "Whisper":
                    ai.download_speech(root, report)
                    report("Whisper weights verified. Select whisper-cli.exe for transcription.")
                elif task == "Qwen":
                    self.server.install(root, exe, model, report)
                    report(model + " is installed on the selected drive.")
                elif task == "Speech test":
                    ai.probe_speech(speech, report)
                else:
                    ai.smoke_test(speech, text, model, report)
            except Exception:
                report("Setup incomplete. Check the message above and retry.")
                raise
        self.app.launch(work)

    def transcribe(self):
        app = self.app
        session = app.session()
        if not session:
            return messagebox.showinfo("Local transcript", "Select a saved session first.")
        files = [w for w in sorted(session.glob("*.wav"))
                 if not core.read(w.with_suffix(".transcript.txt")).strip()]
        if not files:
            return messagebox.showinfo("Local transcript", "No saved WAV files need transcription.")
        try:
            speech = self.speech(self.folder())
        except ai.LocalError as error:
            return messagebox.showwarning("Local AI", str(error))
        if not messagebox.askokcancel("Transcribe locally", f"Process {len(files)} missing tracks in {session.name} using Whisper only? No upload or text generation."):
            return
        campaign = app.campaign()
        client = ai.client("Local", speech, None)

        @app.ai_activity("Local transcription")
        def work():
            for i, wav in enumerate(files, 1):
                app.event("status", f"Whisper • track {i} of {len(files)}")
                target = wav.with_suffix(".transcript.txt")
                if not core.read(target).strip():
                    core.write(target, core.transcribe(client, ai.SPEECH, campaign, wav))
                app.event("refresh", None)
            app.event("local_result", "Local transcription complete. See Transcript.")
        app.launch(work)
