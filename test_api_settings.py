"""Offline AI setup checks. No device, credentials or API requests required."""
import numpy  # Load once outside the mocked module registry.
import sys
import tkinter as tk
import types
import unittest
from unittest.mock import MagicMock, patch


class ApiSettings(unittest.TestCase):
    def setUp(self):
        with patch.dict(sys.modules, {"pyaudiowpatch": types.SimpleNamespace(),
                                       "openai": types.SimpleNamespace(OpenAI=object)}):
            import app
        ui = self.ui = app.App.__new__(app.App)
        root = self.root = tk.Tcl()
        ui.mode = tk.StringVar(root, "Cloud")
        ui.upload = tk.BooleanVar(root)
        ui.key = tk.StringVar(root, "private-placeholder")
        ui.text_model = tk.StringVar(root, "text")
        ui.audio_model = tk.StringVar(root, "audio")
        ui.api_status = tk.StringVar(root)
        ui.tabs = MagicMock()
        ui.api_canvas = MagicMock()
        ui.api_fields = {}
        for var in (ui.key, ui.upload, ui.text_model, ui.audio_model):
            widget = ui.api_fields[str(var)] = MagicMock()
            widget.winfo_y.return_value = 120
            widget.master.winfo_height.return_value = 600
        self.warn = self.enterContext(patch.object(app.messagebox, "showwarning"))
        self.client = self.enterContext(patch.object(app, "OpenAI"))

    def test_status_is_local_and_redacted(self):
        ui = self.ui
        ui.refresh_api_status()
        self.assertIn("untested", ui.api_status.get())
        self.assertNotIn(ui.key.get(), ui.api_status.get())
        ui.upload.set(True)
        ui.key.set(" ")
        ui.refresh_api_status()
        self.assertIn("No API key", ui.api_status.get())
        self.assertIn("confirmed", ui.api_status.get())
        self.client.assert_not_called()

    def test_missing_settings_focus_and_block_client(self):
        ui = self.ui
        for var, hint, value in [(ui.upload, "consent", True), (ui.key, "API key", "k"),
                                 (ui.text_model, "text model", "t"), (ui.audio_model, "audio model", "a")]:
            if var is not ui.upload:
                var.set(" ")
            self.assertIsNone(ui.credentials(audio=True))
            self.assertIn(hint, self.warn.call_args.args[1])
            ui.api_fields[str(var)].focus_set.assert_called_once()
            ui.tabs.select.assert_called_with(4)
            ui.api_canvas.yview_moveto.assert_called_with(0.16)
            var.set(value)
        self.client.assert_not_called()
        self.assertEqual(ui.credentials(audio=True), (self.client.return_value, "a", "t"))

    def test_text_only(self):
        self.ui.upload.set(True)
        self.ui.audio_model.set("")
        self.assertEqual(self.ui.credentials(), (self.client.return_value, "", "text"))
        self.warn.assert_not_called()

    def test_client_failure_does_not_echo_exception(self):
        self.ui.upload.set(True)
        self.client.side_effect = ValueError(self.ui.key.get())
        self.assertIsNone(self.ui.credentials())
        self.assertNotIn(self.ui.key.get(), str(self.warn.call_args))

    def test_local_mode_uses_no_cloud_credentials(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import local_ai
        ui = self.ui
        ui.mode.set("Local")
        ui.key.set("")
        ui.local = MagicMock()
        root = Path(self.enterContext(TemporaryDirectory()))
        ui.local.folder.return_value = root
        ui.local.speech.return_value.cli = root / "whisper-cli.exe"
        ui.local.text.return_value.exe = root / "ollama.exe"
        for name in ("whisper-cli.exe", "ollama.exe", local_ai.SPEECH):
            (root/name).touch()
        result, audio, _ = ui.credentials(audio=True)
        self.assertEqual(audio, local_ai.SPEECH)
        self.assertIs(result.responses, ui.local.text.return_value)
        self.assertIs(result.audio.transcriptions, ui.local.speech.return_value)
        self.client.assert_not_called()

    def test_hybrid_requires_consent_and_local_audio(self):
        ui = self.ui
        ui.mode.set("Hybrid")
        ui.local = MagicMock()
        ui.show_local = MagicMock()
        ui.local.speech.return_value.cli = None
        self.assertIsNone(ui.credentials(audio=True))
        self.client.assert_not_called()
        ui.upload.set(True)
        self.assertIsNone(ui.credentials(audio=True))
        ui.show_local.assert_called_once()
        self.client.return_value.audio.transcriptions.create.assert_not_called()
        client, _, _ = ui.credentials()
        self.assertIs(client.responses, self.client.return_value.responses)
        self.assertIs(client.audio.transcriptions, ui.local.speech.return_value)
        ui.local.text.assert_not_called()
