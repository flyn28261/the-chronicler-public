import queue
import sys
import tkinter as tk
import types
import unittest
from unittest.mock import patch

class Activity(unittest.TestCase):
    def setUp(self):
        with patch.dict(sys.modules, {"pyaudiowpatch": types.SimpleNamespace(),
                                       "openai": types.SimpleNamespace(OpenAI=object)}):
            import app
        ui = self.ui = app.App.__new__(app.App)
        self.root = tk.Tcl()
        ui.chamber = tk.StringVar(self.root)
        ui.record_state = tk.StringVar(self.root)
        ui.events = queue.Queue()
        ui.ai_tasks = {}
        ui.installing_update = ui.capture = ui.busy = False

    def test_elapsed_and_overlap(self):
        ui = self.ui
        with patch("time.monotonic", return_value=10):
            with ui.ai_activity("Recap"):
                with ui.ai_activity("Answer"):
                    ui.drain()
                    self.assertIn("Recap (+1)", ui.chamber.get())
                with patch("time.monotonic", return_value=75):
                    ui.drain()
                    self.assertIn("Recap  01:05", ui.chamber.get())
        ui.drain()
        self.assertEqual(ui.chamber.get(), "SESSION CHAMBER")

    def test_failure(self):
        ui = self.ui
        with self.assertRaises(ValueError):
            with ui.ai_activity("Live notes"):
                ui.drain()
                self.assertIn("Live notes", ui.chamber.get())
                raise ValueError()
        ui.drain()
        self.assertEqual(ui.chamber.get(), "SESSION CHAMBER")
