"""RPG Companion 0.4 — Windows desktop client."""

from contextlib import contextmanager
import os, queue, threading, time, wave, traceback
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from tkinter.scrolledtext import ScrolledText
import numpy as np
import pyaudiowpatch as pa
from openai import OpenAI
import core
import updater
import shortcut
import subprocess
import sound_check, recap_review
import model_storage
import local_ai
import local_panel
import journal_markup
import foundry_bridge
from dashboard import Dashboard

PREVIEW = (updater.HOME / "PREVIEW.txt").is_file()
ROOT = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    / "RPGCompanion"
    / ("preview-campaigns" if PREVIEW else "campaigns")
)
from recording import Capture, recover
from evidence import safe_error, gaps
import shutil, json


def text_route(mode):
    return "on this PC" if mode == "Local" else "with OpenAI"


def audio_route(mode):
    return "with OpenAI (paid)" if mode == "Cloud" else "on this PC"


def processing_notice(mode):
    if mode == "Local":
        return "Only this PC. No OpenAI charge or automatic fallback."
    if mode == "Hybrid":
        return "Audio stays here. Text, including transcripts, goes to OpenAI. Multiple paid calls possible."
    return "Audio and text go to OpenAI. Multiple paid calls possible."


class App:
    def __init__(self, root):
        self.root = root
        root.report_callback_exception = lambda typ, error, tb: messagebox.showwarning(
            "The Chronicler", safe_error(error)
        )
        ROOT.mkdir(parents=True, exist_ok=True)
        self.events = queue.Queue()
        self.capture = None
        self.busy = False
        self.campaigns = {}
        self.sessions = {}
        self.devices = {}
        self.active_session = None
        self.ask_running = False
        root.title("The Chronicler | Preview • Separate test campaigns" if PREVIEW else "RPG Companion | The Chronicler")
        if os.name == "nt":
            try:
                root.iconbitmap(default=str(shortcut.icon_path(updater.HOME)))
            except (OSError, tk.TclError):
                pass  # The recorder still works without shell integration.
        root.geometry("1240x820")
        root.minsize(1050, 740)
        self.started_at = None
        self.preview_cache = {}
        self.history_session = None
        self.history = []
        self.bridge = foundry_bridge.Bridge(lambda: self.event("foundry", None))
        self.locked = []
        self.views = {}
        self.palette = {
            "bg": "#101419",
            "panel": "#191f26",
            "paper": "#222a32",
            "border": "#39434b",
            "gold": "#d6b878",
            "ink": "#eee6d5",
            "muted": "#a6b0b6",
            "green": "#80c8ad",
            "red": "#e79285",
        }
        c = self.palette
        root.configure(bg=c["bg"])
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            ".",
            background=c["bg"],
            foreground=c["ink"],
            font=("Segoe UI", 10),
            bordercolor=c["border"],
            lightcolor=c["border"],
            darkcolor=c["border"],
        )
        style.configure("TFrame", background=c["bg"])
        style.configure("Panel.TFrame", background=c["panel"])
        style.configure("TLabel", background=c["bg"], foreground=c["ink"])
        style.configure("Panel.TLabel", background=c["panel"], foreground=c["ink"])
        style.configure(
            "Title.TLabel", font=("Georgia", 25, "bold"), foreground=c["gold"]
        )
        style.configure(
            "Hero.TLabel",
            font=("Georgia", 22, "bold"),
            background=c["panel"],
            foreground=c["ink"],
        )
        style.configure("Small.TLabel", font=("Segoe UI", 9), foreground=c["muted"])
        style.configure(
            "PanelSmall.TLabel",
            font=("Segoe UI", 9),
            background=c["panel"],
            foreground=c["muted"],
        )
        style.configure(
            "Section.TLabel",
            font=("Segoe UI", 9, "bold"),
            background=c["panel"],
            foreground=c["gold"],
        )
        style.configure(
            "Mode.TLabel",
            font=("Segoe UI", 10, "bold"),
            background=c["panel"],
            foreground=c["green"],
        )
        style.configure(
            "Clock.TLabel",
            font=("Consolas", 21, "bold"),
            background=c["panel"],
            foreground=c["gold"],
        )
        style.configure(
            "TButton",
            background=c["paper"],
            foreground=c["ink"],
            padding=(10, 8),
            relief="flat",
            borderwidth=1,
        )
        style.map(
            "TButton",
            background=[
                ("disabled", c["panel"]),
                ("pressed", "#343d45"),
                ("active", "#343d45"),
            ],
            foreground=[("disabled", "#77818a")],
        )
        for name, bg, fg, hover in [
            ("Gold.TButton", "#c8a96c", "#171a1d", "#e5c98f"),
            ("Stop.TButton", "#603833", "#f4d6ca", "#824840"),
        ]:
            style.configure(
                name, background=bg, foreground=fg, font=("Segoe UI", 10, "bold")
            )
            style.map(
                name,
                background=[("disabled", c["paper"]), ("active", hover)],
                foreground=[("disabled", "#77818a")],
            )
        style.configure(
            "TEntry",
            fieldbackground=c["paper"],
            foreground=c["ink"],
            insertcolor=c["ink"],
            padding=7,
        )
        style.configure(
            "TCombobox",
            fieldbackground=c["paper"],
            background=c["paper"],
            foreground=c["ink"],
            arrowcolor=c["gold"],
            padding=6,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", c["paper"]), ("disabled", c["panel"])],
            foreground=[("readonly", c["ink"]), ("disabled", c["muted"])],
            selectbackground=[("readonly", c["paper"])],
            selectforeground=[("readonly", c["ink"])],
        )
        root.option_add("*TCombobox*Listbox.background", c["paper"])
        root.option_add("*TCombobox*Listbox.foreground", c["ink"])
        root.option_add("*TCombobox*Listbox.selectBackground", "#645437")
        root.option_add("*TCombobox*Listbox.selectForeground", c["ink"])
        style.configure(
            "TNotebook", background=c["bg"], borderwidth=0, tabmargins=(0, 0, 0, 0)
        )
        style.configure(
            "TNotebook.Tab",
            background=c["panel"],
            foreground=c["muted"],
            padding=(7, 9),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", c["paper"]), ("active", "#303941")],
            foreground=[("selected", c["gold"])],
        )
        style.configure(
            "TCheckbutton",
            background=c["bg"],
            foreground=c["ink"],
            indicatorbackground=c["paper"],
            indicatorforeground=c["gold"],
            padding=4,
        )
        style.map(
            "TCheckbutton",
            background=[("active", c["bg"])],
            indicatorbackground=[("selected", "#bfa16a")],
            foreground=[("disabled", c["muted"])],
        )
        style.configure("TSeparator", background=c["border"])
        style.configure("TLabelframe", background=c["bg"], bordercolor=c["border"])
        style.configure(
            "TLabelframe.Label",
            background=c["bg"],
            foreground=c["gold"],
            font=("Georgia", 12, "bold"),
        )
        outer = ttk.Frame(root, padding=(20, 16))
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 13))
        crest = tk.Canvas(header, width=54, height=54, bg=c["bg"], highlightthickness=0)
        crest.pack(side="left", padx=(0, 12))
        crest.create_polygon(
            27,
            3,
            49,
            16,
            49,
            38,
            27,
            51,
            5,
            38,
            5,
            16,
            outline=c["gold"],
            fill=c["panel"],
            width=2,
        )
        crest.create_polygon(
            27, 12, 40, 27, 27, 42, 14, 27, outline=c["gold"], fill="", width=1
        )
        crest.create_line(27, 17, 27, 37, fill=c["gold"], width=2)
        crest.create_line(20, 24, 34, 24, fill=c["gold"], width=2)
        brand = ttk.Frame(header)
        brand.pack(side="left")
        ttk.Label(brand, text="The Chronicler", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            brand,
            text="RPG COMPANION   /   YOUR PRIVATE CAMPAIGN JOURNAL",
            style="Small.TLabel",
        ).pack(anchor="w")
        ttk.Label(header, text=f"WINDOWS EDITION  /  v{updater.VERSION}", style="Small.TLabel").pack(
            side="right", anchor="n", pady=5
        )
        ttk.Separator(outer).pack(fill="x", pady=(0, 13))
        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(body, style="Panel.TFrame", padding=14, width=282)
        sidebar.pack(side="left", fill="y", padx=(0, 14))
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="I   /   CAMPAIGN VAULT", style="Section.TLabel").pack(
            anchor="w", pady=(0, 12)
        )
        ttk.Label(sidebar, text="Active campaign", style="PanelSmall.TLabel").pack(
            anchor="w"
        )
        self.camp = ttk.Combobox(sidebar, state="readonly", width=24)
        self.camp.pack(fill="x", pady=(4, 8))
        self.camp.bind("<<ComboboxSelected>>", lambda _: self.select_campaign())
        self.locked.append((self.camp, "readonly"))
        self.mode_label = tk.StringVar(value="")
        ttk.Label(
            sidebar, textvariable=self.mode_label, style="Mode.TLabel", wraplength=250
        ).pack(anchor="w", pady=(0, 12))

        def sidebutton(text, fn):
            b = ttk.Button(sidebar, text=text, command=fn)
            b.pack(fill="x", pady=2)
            self.locked.append((b, "normal"))
            return b

        sidebutton("+  New campaign", self.new_campaign)
        sidebutton("Import PDF / notes", self.import_files)
        sidebutton("Open campaign folder", self.open_folder)
        ttk.Separator(sidebar).pack(fill="x", pady=10)
        ttk.Label(
            sidebar, text="II   /   SESSION ARCHIVE", style="Section.TLabel"
        ).pack(anchor="w", pady=(0, 12))
        ttk.Label(sidebar, text="Saved session", style="PanelSmall.TLabel").pack(
            anchor="w"
        )
        self.sess = ttk.Combobox(sidebar, state="readonly", width=24)
        self.sess.pack(fill="x", pady=(4, 9))
        self.sess.bind("<<ComboboxSelected>>", lambda _: self.load_session())
        self.locked.append((self.sess, "readonly"))
        sidebutton("Recover audio locally", self.recover_local)
        sidebutton("Process saved audio / retry", self.retry)
        sidebutton("Open session folder", self.open_session)
        ttk.Separator(sidebar).pack(fill="x", pady=10)
        ttk.Label(sidebar, text="III   /   TOOLS", style="Section.TLabel").pack(
            anchor="w", pady=(0, 8)
        )
        ttk.Button(
            sidebar, text="Audio & API settings", command=lambda: self.tabs.select(4)
        ).pack(fill="x", pady=3)
        ttk.Label(
            sidebar,
            text="Campaigns are stored separately. Review AI output before sharing.",
            style="PanelSmall.TLabel",
            wraplength=246,
            justify="left",
        ).pack(side="bottom", anchor="w", pady=(8, 0))
        main = ttk.Frame(body)
        main.pack(side="left", fill="both", expand=True)
        hero = ttk.Frame(main, style="Panel.TFrame", padding=(15, 12))
        hero.pack(fill="x", pady=(0, 10))
        titlebar = ttk.Frame(hero, style="Panel.TFrame")
        titlebar.pack(fill="x")
        left = ttk.Frame(titlebar, style="Panel.TFrame")
        left.pack(side="left", fill="x", expand=True)
        self.ai_tasks = {}
        self.chamber = tk.StringVar(value="SESSION CHAMBER")
        ttk.Label(left, textvariable=self.chamber, style="Section.TLabel").pack(anchor="w")
        self.campaign_title = tk.StringVar(value="Campaign journal")
        ttk.Label(left, textvariable=self.campaign_title, style="Hero.TLabel").pack(
            anchor="w", pady=(4, 0)
        )
        right = ttk.Frame(titlebar, style="Panel.TFrame")
        right.pack(side="right", padx=(10, 0))
        self.clock = tk.StringVar(value="00:00:00")
        self.record_state = tk.StringVar(value="IDLE")
        ttk.Label(right, textvariable=self.record_state, style="Section.TLabel").pack(
            anchor="e"
        )
        ttk.Label(right, textvariable=self.clock, style="Clock.TLabel").pack(anchor="e")
        controls = ttk.Frame(hero, style="Panel.TFrame")
        controls.pack(fill="x", pady=(12, 0))
        self.start_btn = self.btn(
            controls, "Start new session", self.start, True, "Gold.TButton"
        )
        self.pause_btn = self.btn(controls, "Pause", self.toggle_pause)
        self.pause_btn.configure(state="disabled")
        self.stop_btn = self.btn(
            controls, "Stop & finish", self.stop, False, "Stop.TButton"
        )
        self.stop_btn.configure(state="disabled")
        self.pair_foundry_btn = self.btn(
            controls, "Pair Foundry", lambda: self.tabs.select(ft), True
        )
        self.levels = tk.StringVar(
            value="Local recording • check the selected playback device"
        )
        ttk.Label(hero, textvariable=self.levels, style="PanelSmall.TLabel").pack(
            anchor="w"
        )
        self.status = tk.StringVar(
            value="Ready. Open settings to select audio devices and consent."
        )
        ttk.Label(
            hero, textvariable=self.status, style="PanelSmall.TLabel", wraplength=610
        ).pack(anchor="w", pady=(8, 0))
        self.tabs = ttk.Notebook(main)
        descriptions = {
            "Live notes": "THE CHRONICLE  /  Events, discoveries and unresolved threads",
            "Transcript": "THE ECHOES  /  Recorded speech converted to text",
            "Session report": "THE LEDGER  /  Session summary and future preparation",
            "Ask AI": "THE ORACLE  /  Private answers from your campaign knowledge",
        }
        for title in ["Live notes", "Transcript", "Session report", "Ask AI"]:
            frame = ttk.Frame(self.tabs, padding=12)
            self.tabs.add(frame, text=title)
            ttk.Label(frame, text=descriptions[title], style="Small.TLabel").pack(
                anchor="w", pady=(0, 9)
            )
            view = ScrolledText(
                frame,
                wrap="word",
                font=("Segoe UI", 11),
                height=10,
                bg=c["paper"],
                fg=c["ink"],
                insertbackground=c["ink"],
                selectbackground="#685738",
                selectforeground=c["ink"],
                relief="flat",
                borderwidth=0,
                highlightthickness=1,
                highlightbackground=c["border"],
                padx=16,
                pady=13,
                spacing1=2,
                spacing3=4,
            )
            view.pack(fill="both", expand=True)
            journal_markup.configure(view, c)
            view.config(state="disabled")
            self.views[title] = view
        settings_tab = ttk.Frame(self.tabs)
        self.tabs.add(settings_tab, text="Settings")
        settings_canvas = tk.Canvas(settings_tab, bg=c["bg"], highlightthickness=0)
        settings_canvas.pack(side="left", fill="both", expand=True)
        settings_scroll = ttk.Scrollbar(
            settings_tab, orient="vertical", command=settings_canvas.yview
        )
        settings_scroll.pack(side="right", fill="y")
        settings_canvas.configure(yscrollcommand=settings_scroll.set)
        settings = ttk.Frame(settings_canvas, padding=15)
        settings_window = settings_canvas.create_window(
            (0, 0), window=settings, anchor="nw"
        )
        settings.columnconfigure(1, weight=1)
        settings.bind(
            "<Configure>",
            lambda _: settings_canvas.configure(
                scrollregion=settings_canvas.bbox("all")
            ),
        )
        settings_canvas.bind(
            "<Configure>",
            lambda e: settings_canvas.itemconfigure(settings_window, width=e.width),
        )
        self.update_running = False
        self.restart_requested = False
        self.installing_update = False
        self.update_status = tk.StringVar(value=f"The Chronicler v{updater.VERSION} • GitHub updates")
        self.check_on_launch = tk.BooleanVar(value=(updater.HOME / ".check-updates").is_file())
        updates = ttk.Frame(settings)
        updates.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0,12))
        ttk.Label(updates, text="Application updates", style="Title.TLabel").pack(anchor="w")
        self.installation_info = tk.StringVar(value=updater.installation_status())
        ttk.Label(updates, textvariable=self.installation_info, wraplength=550).pack(anchor="w")
        self.check_button = ttk.Button(updates, text="Check for updates", command=self.check_updates)
        self.check_button.pack(anchor="w", pady=5)
        if os.name == "nt":
            link_button = ttk.Button(updates, text="Create desktop shortcut",
                                     command=lambda: self.make_shortcut(desktop=True))
            link_button.pack(anchor="w", pady=(0, 5))
            self.locked.append((link_button, "normal"))
        self.auto_check = ttk.Checkbutton(updates, text="Check on startup (ask before installing)",
                                          variable=self.check_on_launch, command=self.save_update_preference)
        self.auto_check.pack(anchor="w")
        self.locked.extend([(self.check_button, "normal"), (self.auto_check,"normal")])
        ttk.Label(updates,textvariable=self.update_status,wraplength=550,justify="left").pack(anchor="w",pady=5)
        ttk.Separator(updates).pack(fill="x", pady=6)
        ttk.Label(updates,text="Audio & API settings",style="Title.TLabel").pack(anchor="w")
        self.mode = tk.StringVar(value="Local")
        modes = ttk.Frame(updates)
        modes.pack(anchor="w", pady=4)
        ttk.Label(modes, text="AI processing  ").pack(side="left")
        choice = ttk.Combobox(modes, textvariable=self.mode, state="readonly",
                              values=local_ai.MODES, width=10)
        choice.pack(side="left")
        self.locked.append((choice, "readonly"))
        self.btn(modes, "Local AI setup", self.show_local)
        self.mode_hint = tk.StringVar()
        ttk.Label(updates, textvariable=self.mode_hint, wraplength=550).pack(anchor="w")
        self.upload = tk.BooleanVar()
        self.key = tk.StringVar(value=os.getenv("OPENAI_API_KEY", ""))
        self.text_model = tk.StringVar(value=core.DEFAULT_TEXT)
        self.audio_model = tk.StringVar(value=core.DEFAULT_AUDIO)
        self.api_status = tk.StringVar()
        for variable in (self.key, self.upload):
            variable.trace_add("write", self.refresh_api_status)
        self.refresh_api_status()
        ttk.Label(updates, textvariable=self.api_status, style="Small.TLabel",
                  wraplength=560).pack(anchor="w", pady=4)
        self.api_fields = {}
        self.api_canvas = settings_canvas
        for r, label, var, secret in [
            (1, "API key", self.key, True),
            (2, "Text model", self.text_model, False),
            (3, "Audio model", self.audio_model, False),
        ]:
            ttk.Label(settings, text=label).grid(row=r, column=0, sticky="w", pady=4)
            e = ttk.Entry(settings, textvariable=var, show="*" if secret else "")
            self.api_fields[str(var)] = e
            e.grid(row=r, column=1, sticky="ew", padx=(12, 0), pady=4)
            self.locked.append((e, "normal"))
        for r, label, attr in [(4, "Playback device", "out"), (5, "Microphone", "mic")]:
            ttk.Label(settings, text=label).grid(row=r, column=0, sticky="w", pady=4)
            w = ttk.Combobox(settings, state="readonly")
            w.grid(row=r, column=1, sticky="ew", padx=(12, 0), pady=4)
            setattr(self, attr, w)
            self.locked.append((w, "readonly"))
        refresh = ttk.Button(
            settings, text="Refresh audio devices", command=self.refresh_devices
        )
        refresh.grid(row=6, column=1, sticky="w", padx=(12, 0), pady=5)
        self.locked.append((refresh, "normal"))
        check = ttk.Button(settings, text="Test audio (5 seconds)", command=self.test_audio)
        check.grid(row=6, column=0, sticky="w")
        self.locked.append((check, "normal"))
        self.audio_space = tk.StringVar()
        ttk.Label(settings,textvariable=self.audio_space,wraplength=560).grid(row=7,column=0,columnspan=2,sticky="w")
        self.mic.bind("<<ComboboxSelected>>",lambda _:self.show_space())

        self.consent = tk.BooleanVar()
        self.live = tk.BooleanVar(value=False)
        for i, (text, var) in enumerate(
            [
                ("Everyone has agreed to audio recording.", self.consent),
                (
                    "Everyone agrees to OpenAI receiving text in Hybrid or audio and text in Cloud.",
                    self.upload,
                ),
                (
                    "Process live in the selected mode. Hybrid and Cloud may incur charges.",
                    self.live,
                ),
            ],
            8,
        ):
            ch = ttk.Checkbutton(settings, text=text, variable=var)
            if var is self.upload:
                self.api_fields[str(var)] = ch
            ch.grid(row=i, column=0, columnspan=2, sticky="w", pady=2)
            self.locked.append((ch, "normal"))
        ttk.Label(
            settings,
            text="Playback capture includes all sounds on the selected device. API billing is separate from ChatGPT.",
            style="Small.TLabel",
            wraplength=580,
        ).grid(row=11, column=0, columnspan=2, sticky="w", pady=(12, 0))
        self.audio_rate = tk.StringVar()
        self.note_rate = tk.StringVar()
        self.send_chat = tk.BooleanVar()
        self.send_sheet = tk.BooleanVar()
        self.send_refs = tk.BooleanVar()
        for i, (label, var) in enumerate(
            [
                (
                    "Include confirmed Foundry chat and visible combat in private AI requests",
                    self.send_chat,
                ),
                (
                    "Include approved character sheets, including visible notes, in private AI requests",
                    self.send_sheet,
                ),
                (
                    "Use imported references and earlier summaries for Ask AI only",
                    self.send_refs,
                ),
            ],
            12,
        ):
            w = ttk.Checkbutton(settings, text=label, variable=var)
            w.grid(row=i, column=0, columnspan=2, sticky="w", pady=3)
            self.locked.append((w, "normal"))
        ttk.Label(
            settings,
            text="Recaps use transcripts with optional confirmed chat and combat. Review all drafts. Audio is saved locally in plain files. Back up sessions and delete unwanted session folders after closing.",
            wraplength=560,
        ).grid(row=15, column=0, columnspan=2, sticky="w")
        for row, title, var in [
            (16, "Optional $ per audio minute", self.audio_rate),
            (17, "Estimated $ per text call", self.note_rate),
        ]:
            ttk.Label(settings, text=title).grid(row=row, column=0, sticky="w")
            ttk.Entry(settings, textvariable=var).grid(row=row, column=1, sticky="ew")
        local_frame = ttk.Frame(settings)
        local_frame.grid(row=18, column=0, columnspan=2, sticky="ew", pady=10)
        self.local = local_panel.Panel(self, local_frame)
        self.local_frame = local_frame
        self.mode.trace_add("write", self.change_mode)
        self.change_mode()
        ft = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(ft, text="Foundry")
        ttk.Label(
            ft,
            text="THE WATCH TOWER  /  Read-only Foundry capture",
            style="Small.TLabel",
        ).pack(anchor="w")
        self.foundry_enabled = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(
            ft,
            text="Enable Foundry capture for next session (GM approved)",
            variable=self.foundry_enabled,
        )
        cb.pack(anchor="w", pady=(8, 2))
        self.locked.append((cb, "normal"))
        ttk.Label(
            ft,
            text="Open your Foundry VTT game in Chrome. Paste the code into The Watch Tower, select approved sources and start monitoring. Capture begins with Start new session and stops on pause or finish.",
            style="Small.TLabel",
            wraplength=600,
        ).pack(anchor="w")
        pair = ttk.Frame(ft)
        pair.pack(fill="x", pady=5)
        self.pair_code = tk.StringVar(value="")
        ttk.Entry(pair, textvariable=self.pair_code, state="readonly").pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(pair, text="Copy code", command=self.copy_pair).pack(side="right")
        self.foundry_status = tk.StringVar(
            value="Enable GM-approved Foundry capture to prepare a pairing code."
        )
        ttk.Label(
            ft, textvariable=self.foundry_status, style="Small.TLabel", wraplength=600
        ).pack(anchor="w", pady=(0, 5))
        view = ScrolledText(
            ft,
            wrap="word",
            height=8,
            bg=c["paper"],
            fg=c["ink"],
            font=("Segoe UI", 11),
            padx=12,
            pady=10,
        )
        view.pack(fill="both", expand=True)
        journal_markup.configure(view, c)
        view.config(state="disabled")
        self.views["Foundry"] = view
        # Keep the original tab indices and group the new dashboard pages under one tab.
        dashboard = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(dashboard, text="Dashboard")
        ttk.Label(
            dashboard,
            text="THE COMPANION  /  Last observed information, not authoritative live stats",
            style="Small.TLabel",
            wraplength=650,
        ).pack(anchor="w", pady=(0, 8))
        self.codex = Dashboard(dashboard, c)
        self.dashboard_tabs = self.codex.notebook
        row = ttk.Frame(main)
        row.pack(side="bottom", fill="x", pady=(0, 5))
        self.question = ttk.Entry(row)
        self.question.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.question.bind(
            "<Return>",
            lambda _: (
                self.ask() if str(self.ask_btn.cget("state")) != "disabled" else None
            ),
        )
        self.ask_btn = self.btn(row, "Ask campaign AI", self.ask, True, "Gold.TButton")
        self.btn(row, "Draft player recap", self.recap, True)
        self.btn(row, "Review / copy", self.review_recap, True)
        ttk.Label(
            main,
            text="PRIVATE JOURNAL   /   No automatic posting to Discord or Foundry VTT.",
            style="Small.TLabel",
        ).pack(side="bottom", anchor="w", pady=(0, 8))
        self.tabs.pack(fill="both", expand=True, pady=(0, 8))
        self.refresh_devices()
        self.refresh_campaigns()
        self.foundry_enabled.trace_add("write", lambda *_: self.prepare_pair())
        self._poll_closed = False
        self._poll_id = root.after(150, self.poll)
        root.bind("<Destroy>", self._stop_poll, add="+")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def btn(self, parent, text, fn, lock=False, style="TButton"):
        b = ttk.Button(parent, text=text, command=fn, style=style)
        b.pack(side="left", padx=3)
        if lock:
            self.locked.append((b, "normal"))
        return b

    def event(self, kind, payload):
        self.events.put((kind, payload))

    def set_busy(self, value):
        self.busy = value
        for w, state in self.locked:
            w.configure(state="disabled" if value else state)
        if not value and not self.capture:
            self.prepare_pair()

    def text(self, tab, value):
        if self.preview_cache.get(tab) != value:
            journal_markup.render(self.views[tab], value)
            self.preview_cache[tab] = value

    def _stop_poll(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        self._poll_closed = True
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
            self._poll_id = None

    @contextmanager
    def ai_activity(self, label):
        token = object()
        self.event("ai_start", (token, label, time.monotonic()))
        try:
            yield
        finally:
            self.event("ai_end", token)

    def show_activity(self):
        title = "SESSION CHAMBER"
        if self.ai_tasks:
            label, start = next(iter(self.ai_tasks.values()))
            elapsed = max(0, int(time.monotonic() - start))
            extra = len(self.ai_tasks) - 1
            suffix = f" (+{extra})" if extra else ""
            title = f"AI • {label}{suffix}  {elapsed//60:02d}:{elapsed%60:02d}" + "." * (1 + elapsed % 3)
        if self.chamber.get() != title:
            self.chamber.set(title)

    def poll(self):
        self._poll_id = None
        if self._poll_closed:
            return
        try:
            self.drain()
        except Exception as exc:
            self.status.set(safe_error(exc))
        finally:
            if not self._poll_closed and not self.restart_requested:
                self._poll_id = self.root.after(150, self.poll)

    def drain(self):
        refresh = False
        foundry = False
        try:
            while True:
                kind, val = self.events.get_nowait()
                if kind == "ai_start":
                    token, label, start = val
                    self.ai_tasks[token] = (label, start)
                    self.show_activity()
                elif kind == "ai_end":
                    self.ai_tasks.pop(val, None)
                    self.show_activity()
                elif kind.startswith("update_"):
                    self.update_event(kind,val)
                    if self.restart_requested:return
                elif kind == "local_result":
                    self.local.result.set(val)
                    self.status.set(val)
                    self.storage_status.set(model_storage.status())
                elif kind == "status":
                    self.status.set(val)
                elif kind == "error":
                    if self.capture and self.capture.failed:
                        self.bridge.stop()
                        self.pause_btn.configure(state="disabled")
                    if self.capture and self.capture.save_failed:
                        self.stop_btn.configure(state="normal", text="Retry save")
                    self.status.set(val)
                    messagebox.showwarning("RPG Companion", val)
                elif kind == "refresh":
                    refresh = True
                elif kind == "levels":
                    self.levels.set(val)
                elif kind == "foundry":
                    foundry = True
                elif kind == "bridge_end":
                    self.pair_code.set("")
                    self.foundry_status.set(
                        "Capture stopped. Local snapshots retained."
                    )
                elif kind == "sound_check":
                    self.samples(val)
                elif kind == "review_recap":
                    if val == self.session():
                        recap_review.review(self.root, val, self.palette, fresh=True)
                elif kind == "answer":
                    self.text("Ask AI", val)
                    self.tabs.select(3)
                elif kind == "capture_end":
                    self.levels.set("Recording stopped")
                    self.stop_btn.configure(text="Stop & finish")
                    self.pair_code.set("")
                    self.pause_btn.configure(state="disabled")
                    self.stop_btn.configure(state="disabled")
                    self.ask_btn.configure(state="disabled")
                    self.capture = None
                elif kind == "ask_done":
                    self.ask_running = False
                    if self.capture or not self.busy:
                        self.ask_btn.configure(state="normal")
                    elif self.active_session == "pending_unlock":
                        self.active_session = None
                        self.set_busy(False)
                        self.load_session()
                elif kind == "done":
                    if self.ask_running:
                        self.active_session = "pending_unlock"
                    else:
                        self.set_busy(False)
                        self.load_session()
        except queue.Empty:
            pass
        self.show_activity()
        if refresh:
            self.load_session()
        elif foundry:
            self.refresh_foundry()
        if self.installing_update:
            self.record_state.set("UPDATING")
        elif self.capture:
            self.record_state.set(
                "SAVE FAILED"
                if self.capture.save_failed
                else (
                    "PAUSED"
                    if self.capture.pause.is_set()
                    else ("FINISHING" if self.capture.stop.is_set() else "● RECORDING")
                )
            )
            elapsed = int(time.monotonic() - self.started_at) if self.started_at else 0
            self.clock.set(f"{elapsed//3600:02d}:{elapsed//60%60:02d}:{elapsed%60:02d}")
        else:
            self.record_state.set("PROCESSING" if self.busy else "IDLE")

    def make_shortcut(self, *, desktop=False):
        def work():
            try:
                created = shortcut.create(updater.HOME, desktop=desktop)
            except (OSError, subprocess.SubprocessError, KeyError):
                if desktop:
                    self.event("status", "Shortcut unavailable. Open Start.bat in the installation folder.")
                return
            if desktop:
                self.event("status", "The Chronicler shortcut created on your desktop." if created
                           else "The Chronicler is already on your desktop. Existing shortcut kept.")

        if desktop:
            self.launch(work)
        elif os.name == "nt":
            threading.Thread(target=work, daemon=True).start()

    def show_local(self):
        self.tabs.select(4)
        self.api_canvas.update_idletasks()
        self.api_canvas.yview_moveto(self.local_frame.winfo_y() /
                                    max(1, self.local_frame.master.winfo_height()))

    def change_mode(self, *_):
        self.upload.set(False)
        self.live.set(False)
        self.mode_hint.set({
            "Local": "Whisper and Ollama on this PC. OpenAI fields below are unused.",
            "Hybrid": "Whisper on this PC. Approved text goes to OpenAI for paid processing.",
            "Cloud": "Approved audio and text go to OpenAI for paid processing."
        }[self.mode.get()])
        self.status.set(self.mode.get() + " AI selected. Live processing is off.")

    def pick_model_drive(self):
        folder = filedialog.askdirectory(parent=self.root, mustexist=True,
            title="Choose where to store the Chronicler Models folder")
        if not folder:
            return
        try:
            local_ai.require_folder(Path(folder))
            self.local.server.stop()
            model_storage.select(folder)
        except (OSError, ValueError, local_ai.LocalError):
            messagebox.showwarning("Local AI storage",
                "Could not save this location. Choose a writable drive or folder. "
                "Your previous choice is unchanged.", parent=self.root)
        self.storage_status.set(model_storage.status())

    def save_update_preference(self):
        path = updater.HOME / ".check-updates"
        try:
            if self.check_on_launch.get():
                path.write_text("enabled", encoding="ascii")
            else:
                path.unlink(missing_ok=True)
        except OSError:
            self.check_on_launch.set(path.exists())
            self.update_status.set("Could not save this setting. Check folder permissions.")

    def check_updates(self, automatic=False, token=None):
        if self.capture or self.busy or self.ask_running or self.update_running:
            return
        self.update_running = True
        self.check_button.configure(state="disabled")
        self.update_status.set("Checking GitHub for a new version…")

        def work():
            try:
                feed, access = updater.discover(token)
                self.event("update_result", (automatic, feed, access if feed else None))
            except updater.release_trust.UntrustedRelease:
                self.event("update_failure", "Update blocked. The publisher key is missing or the release signature could not be verified. Keep your current version.")
            except updater.AccessError:
                self.event("update_access", (automatic, bool(token)))
            except Exception:
                self.event("update_failure", "Could not verify the GitHub release. Check the connection and try again.")
        threading.Thread(target=work,daemon=True).start()

    def update_event(self, kind, value):
        if kind == "update_progress":
            self.update_status.set(value)
            return
        if kind == "update_ready":
            self.restart_requested = True
            self.bridge.close()
            self._stop_poll()
            self.root.quit()
            return
        self.update_running = False
        if self.busy and kind == "update_failure" and self.installing_update:
            self.installing_update = False
            self.set_busy(False)
        if not self.busy:
            self.check_button.configure(state="normal")
        if kind == "update_failure":
            self.update_status.set(value)
            if not self.capture:
                messagebox.showwarning("Updates", value)
            return
        if kind == "update_access":
            automatic, rejected = value
            self.update_status.set("GitHub access required. Click Check for updates to connect.")
            if automatic or self.busy or self.capture:
                return
            if rejected:
                self.update_status.set("GitHub access denied. Check token expiry and repository Contents read access.")
                return
            token = simpledialog.askstring("Private GitHub repository",
                "Enter a GitHub fine-grained token for flyn28261/the-chronicler-public with Contents read access. "
                "It is used only for this update and is not saved. Do not use your OpenAI key. "
                "You can also sign in through GitHub CLI and try again.",show="*",parent=self.root)
            if token and token.strip():
                if not token.strip().startswith("github_pat_"):
                    self.update_status.set("Use a fine-grained GitHub token or the signed-in GitHub CLI.")
                    return
                self.check_updates(token=token.strip())
            return
        automatic, feed, access = value
        if not feed:
            self.update_status.set(f"Up to date • The Chronicler v{updater.VERSION}")
            return
        note = f"v{feed['version']} is available"
        self.update_status.set(note + ". Check again when idle to install.")
        if self.busy or self.capture or self.ask_running or self.root.grab_current():
            self.status.set(note + " in Settings.")
            return
        self.tabs.select(4)
        if not messagebox.askyesno("Install update and restart?",
            f"The Chronicler {updater.VERSION} → {feed['version']}\n\n{feed['notes']}\n\n"
            "Install from flyn28261/the-chronicler-public and restart now? Your campaigns and previous version remain in place. Chrome extensions are managed separately.",
            default=messagebox.NO,parent=self.root):
            return
        if self.busy or self.capture or self.ask_running:
            return
        if "CHRONICLER_HOME" not in os.environ:
            self.update_status.set("Open the application using Start.bat to install updates.")
            return
        self.set_busy(True)
        self.update_running = True
        self.installing_update = True
        self.update_status.set("Preparing the update…")
        def install():
            try:
                updater.install(feed, access, lambda msg:self.event("update_progress",msg))
                self.event("update_ready",None)
            except Exception:
                self.event("update_failure","Update stopped. The current version is unchanged. Check disk space, folder access and GitHub connectivity.")
        threading.Thread(target=install,daemon=True).start()

    def startup_permissions(self):
        """Ask on every launch; no consent is carried over from a previous launch."""
        dialog = tk.Toplevel(self.root)
        dialog.title("The Chronicler | Session permissions")
        dialog.transient(self.root)
        dialog.configure(bg=self.palette["bg"])
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Permission to chronicle", style="Title.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            frame,
            text="Confirm only permissions you actually have. Nothing records or uploads until you start or request processing. Reconfirm whenever participants or permissions change.",
            wraplength=515,
            justify="left",
        ).pack(anchor="w", pady=(8, 12))
        recording = tk.BooleanVar(master=dialog, value=False)
        upload = tk.BooleanVar(master=dialog, value=False)
        foundry = tk.BooleanVar(master=dialog, value=False)
        live = tk.BooleanVar(master=dialog, value=False)
        for label, var in [
            ("Everyone has agreed to audio recording.", recording),
            (
                "Everyone has agreed to sending audio and relevant notes to OpenAI.",
                upload,
            ),
            (
                "GM has approved read-only capture of visible Foundry information.",
                foundry,
            ),
            ("Use paid Cloud mode for live notes (requires both consents).", live),
        ]:
            ttk.Checkbutton(frame, text=label, variable=var).pack(anchor="w", pady=3)
        ttk.Label(
            frame,
            text="Playback includes other sounds on the selected device. Cloud processing is separately billed. Foundry pairing alone does not capture anything.",
            style="Small.TLabel",
            wraplength=515,
            justify="left",
        ).pack(anchor="w", pady=(10, 12))
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")

        def apply():
            self.consent.set(recording.get())
            self.mode.set("Cloud" if live.get() and upload.get() and recording.get() else "Local")
            self.upload.set(upload.get() and self.mode.get() == "Cloud")
            self.live.set(live.get() and upload.get() and recording.get())
            self.foundry_enabled.set(foundry.get())
            dialog.destroy()
            if self.foundry_enabled.get():
                self.tabs.select(5)

        ttk.Button(
            buttons,
            text="Continue with selected permissions",
            style="Gold.TButton",
            command=apply,
        ).pack(side="left")
        ttk.Button(buttons, text="Skip for now", command=dialog.destroy).pack(
            side="right"
        )
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.grab_set()
        dialog.focus_set()
        return dialog

    def prepare_pair(self):
        if self.busy or self.capture:
            return
        if not self.foundry_enabled.get():
            self.bridge.close()
            self.pair_code.set("")
            self.foundry_status.set(
                "Enable GM-approved Foundry capture to prepare a pairing code."
            )
            return
        try:
            self.pair_code.set(self.bridge.prepare())
            self.foundry_status.set(
                "Ready to pair before recording. Chrome waits until you start the session."
            )
        except OSError as e:
            self.pair_code.set("")
            self.foundry_status.set("Foundry unavailable: " + safe_error(e))

    def select_campaign(self):
        self.mode.set("Local")
        self.bridge.close()
        self.pair_code.set("")
        for var in (
            self.consent,
            self.upload,
            self.live,
            self.send_chat,
            self.send_sheet,
            self.send_refs,
            self.foundry_enabled,
        ):
            var.set(False)
        self.question.delete(0, "end")
        self.status.set("Campaign changed. Confirm permissions in Settings and Foundry.")
        self.changed()

    def copy_pair(self):
        if self.pair_code.get():
            self.root.clipboard_clear()
            self.root.clipboard_append(self.pair_code.get())

    def refresh_foundry(self):
        s = self.session()
        text = foundry_bridge.evidence(s, latest=True)
        self.text("Foundry", text or "No Foundry snapshots for this session.")
        notes = (core.read(s / "summary.md") or core.block_notes(s)) if s else ""
        if self.history_session != s:
            self.history_session = s
            self.history = (
                [
                    r
                    for old in sorted(s.parent.iterdir())
                    if old.is_dir() and old.name < s.name
                    for r in foundry_bridge.records(old)
                    if r["kind"] in foundry_bridge.CHARACTER_KINDS
                ]
                if s
                else []
            )
        self.codex.render(self.history + foundry_bridge.records(s), notes)
        if self.capture and self.pair_code.get() and text:
            self.foundry_status.set(
                "Foundry data received. Merged fragments may include older values; check in-game before acting."
            )

    def review_recap(self):
        session = self.session()
        if session:
            recap_review.review(self.root, session, self.palette)
        else:
            messagebox.showinfo("Player recap","Select a saved session first.")

    def show_space(self):
        free = shutil.disk_usage(ROOT).free
        self.audio_space.set(sound_check.space(free, 1 if self.mic.get()=="None" else 2))

    def restore_audio(self):
        self.show_space()
        if not self.devices or not self.campaigns:
            return
        prefs = sound_check.restore(self.campaign(),self.devices,self.out["values"],self.mic["values"][1:])
        if prefs is None:
            self.out.set(self.default_audio[0])
            self.mic.set(self.default_audio[1])
        else:
            self.out.set(prefs[0])
            self.mic.set(prefs[1])
            if not all(prefs):
                self.status.set("Saved device missing or ambiguous. Select devices again before recording.")
        self.show_space()

    def selected_audio(self):
        if self.out.get() not in self.devices or self.mic.get() not in self.devices and self.mic.get()!="None":
            self.tabs.select(4)
            messagebox.showwarning("Audio","Choose playback and a microphone, or select None to omit your voice.")
            return []
        devices = [("output",self.devices[self.out.get()])]
        if self.mic.get()!="None":
            devices.append(("mic",self.devices[self.mic.get()]))
        return devices

    def test_audio(self):
        if self.busy:
            return
        self.show_space()
        devices = self.selected_audio()
        if not devices:
            return
        if not self.consent.get():
            messagebox.showinfo("Consent","Confirm everyone's recording consent before testing.")
            return
        if not messagebox.askokcancel("Five-second audio check",
                "Play a sound on your Discord output and speak after clicking OK. "
                "All output sounds are captured. Clips stay in memory for local playback only."):
            return
        self.status.set("Testing audio for five seconds…")
        self.launch(lambda:self.event("sound_check",sound_check.sample(devices)))

    def samples(self, results):
        import winsound
        self.status.set("Audio check complete. Review each track.")
        box = tk.Toplevel(self.root)
        box.title("Local audio check")
        box.transient(self.root)
        box.grab_set()
        for label,(result,data) in results.items():
            title = "Microphone" if label=="mic" else "Discord playback"
            ttk.Label(box,text=title+" • "+result).pack(padx=24,pady=6)
            if data:
                ttk.Button(box,text="Listen on default speakers",command=lambda d=data:
                    winsound.PlaySound(d,winsound.SND_MEMORY)).pack(padx=24,pady=4)
        ttk.Button(box,text="Close and discard",command=box.destroy).pack(pady=12)

    def refresh_devices(self):
        self.devices = {}
        self.out.set("")
        self.mic.set("")
        audio = None
        try:
            audio = pa.PyAudio()
            was = audio.get_host_api_info_by_type(pa.paWASAPI)
            host = was["index"]
            self.devices = {}
            outs = []
            mics = []
            for i in range(audio.get_device_count()):
                d = audio.get_device_info_by_index(i)
                if d["hostApi"] != host or not d["maxInputChannels"]:
                    continue
                name = f"{i}: {d['name']}"
                self.devices[name] = d
                (outs if d.get("isLoopbackDevice") else mics).append(name)
            self.out["values"] = outs
            self.mic["values"] = ["None"] + mics
            try:
                default_out = audio.get_default_wasapi_loopback()["index"]
            except (OSError, ValueError, KeyError):
                default_out = None
            default_mic = was["defaultInputDevice"]
            self.out.set(
                next(
                    (x for x in outs if self.devices[x]["index"] == default_out),
                    outs[0] if outs else "",
                )
            )
            self.mic.set(
                next(
                    (x for x in mics if self.devices[x]["index"] == default_mic),
                    mics[0] if mics else "None",
                )
            )
        except Exception as e:
            self.devices = {}
            self.status.set("Audio device detection: " + safe_error(e))
        finally:
            if audio is not None:
                audio.terminate()
        self.default_audio = self.out.get(), self.mic.get()
        self.restore_audio()

    def refresh_campaigns(self):
        if not any(ROOT.glob("*/profile.json")):
            core.create_campaign(
                ROOT, "Dungeon Crawler Carl", "GM", "Dungeon Crawler Carl RPG"
            )
            core.create_campaign(ROOT, "Cosmere RPG", "Player", "Cosmere RPG")
        old = self.camp.get()
        self.campaigns = {}
        for f in sorted(ROOT.glob("*/profile.json")):
            p = f.parent
            try:
                info = core.profile(p)
                if not all(
                    isinstance(info[k], str) for k in ("name", "mode", "system")
                ) or info["mode"] not in ("GM", "Player"):
                    raise ValueError()
                (p / "sessions").mkdir(exist_ok=True)
                (p / "library").mkdir(exist_ok=True)
            except (ValueError, KeyError, TypeError, OSError):
                self.status.set(
                    "Skipped a damaged campaign. Check profile.json in the campaign folder."
                )
                continue
            label = f"{info['name']} [{info['mode']}]"
            if label in self.campaigns:
                label += f" ({p.name[-8:]})"
            self.campaigns[label] = p
        if not self.campaigns:
            p = core.create_campaign(ROOT, "Recovery", "Player", "RPG")
            self.campaigns["Recovery [Player]"] = p
        self.camp["values"] = list(self.campaigns)
        self.camp.set(old if old in self.campaigns else next(iter(self.campaigns)))
        self.changed()

    def campaign(self):
        return self.campaigns[self.camp.get()]

    def session(self):
        return self.sessions.get(self.sess.get())

    def changed(self):
        if getattr(self,"device_campaign",None) != self.campaign():
            self.device_campaign = self.campaign()
            self.restore_audio()
        info = core.profile(self.campaign())
        self.campaign_title.set(info["name"])
        self.mode_label.set(
            "GM MODE  /  PRIVATE VAULT"
            if info["mode"] == "GM"
            else "PLAYER MODE  /  KNOWN LORE"
        )
        self.sessions = {
            p.name: p
            for p in sorted((self.campaign() / "sessions").iterdir(), reverse=True)
            if p.is_dir()
        }
        self.sess["values"] = list(self.sessions)
        self.sess.set(next(iter(self.sessions), ""))
        self.text("Ask AI", "")
        self.load_session()

    def load_session(self):
        self.refresh_foundry()
        s = self.session()
        if s and not self.capture:
            if (s / "foundry.jsonl") in foundry_bridge.damaged:
                self.status.set(
                    "Some Foundry records could not be read. Review before sharing."
                )
            if (s / "recording.json").exists() and gaps(s, False):
                self.status.set(
                    "Audio gaps or interrupted recording. Use Process saved audio / retry to recover."
                )
        for tab, val in [
            ("Live notes", core.block_notes(s) if s else ""),
            ("Transcript", core.transcript(s) if s else ""),
            ("Session report", core.read(s / "summary.md") if s else ""),
        ]:
            self.text(
                tab,
                val
                or (
                    "Your chronicle awaits.\n\nStart a session to record the party’s adventures. Live notes appear as audio is processed.\n\nBefore your first session\n• Open Settings and choose your playback device and microphone.\n• Confirm recording consent. Cloud processing requires separate consent.\n• For Foundry VTT, choose Pair Foundry and connect The Watch Tower in Chrome.\n• Import relevant rulebooks and campaign notes into the vault.\n\nNothing is posted automatically to Discord or Foundry VTT."
                    if tab == "Live notes" and not s
                    else "No content yet."
                ),
            )

    def new_campaign(self):
        name = simpledialog.askstring("New campaign", "Campaign name:")
        if not name:
            return
        system = simpledialog.askstring(
            "New campaign", "RPG system:", initialvalue=name
        )
        if not system:
            return
        gm = messagebox.askyesnocancel(
            "Campaign role",
            "Are you the GM? Yes = GM mode, No = Player mode. Role cannot be changed.",
        )
        if gm is None:
            return
        p = core.create_campaign(ROOT, name, "GM" if gm else "Player", system)
        self.refresh_campaigns()
        self.camp.set(next(k for k, v in self.campaigns.items() if v == p))
        self.select_campaign()

    def import_files(self):
        p = self.campaign()
        if core.profile(p)["mode"] == "Player" and not messagebox.askyesno(
            "Player mode",
            "Import only material your GM has approved for players. Continue?",
        ):
            return
        files = filedialog.askopenfilenames(
            filetypes=[("PDF and text", "*.pdf *.txt *.md")]
        )
        if not files:
            return

        def work():
            for f in files:
                try:
                    n = core.import_reference(p, f)
                    self.event("status", f"Imported {Path(f).name}: {n} excerpts.")
                except Exception as e:
                    self.event("error", safe_error(e))

        self.launch(work)

    def open_folder(self):
        os.startfile(self.campaign())

    def open_session(self):
        if self.session():
            os.startfile(self.session())

    def approved(self):
        kinds = set()
        if self.send_sheet.get():
            kinds.update(foundry_bridge.CHARACTER_KINDS)
        if self.send_chat.get():
            kinds.update(("chat", "combat"))
        return kinds

    def refresh_api_status(self, *_):
        key = "Key present (untested)" if self.key.get().strip() else "No API key"
        consent = "Cloud consent confirmed" if self.upload.get() else "Cloud consent off"
        self.api_status.set(f"{key}  •  {consent}  •  Local recording needs no key")

    def api_warning(self, variable, message):
        self.tabs.select(4)
        canvas = self.api_canvas
        canvas.update_idletasks()
        field = self.api_fields[str(variable)]
        height = field.master.winfo_height()
        canvas.yview_moveto(max(0, field.winfo_y() - 24) / max(1, height))
        field.focus_set()
        messagebox.showwarning("Audio & API settings", message)

    def credentials(self, *, audio=False):
        mode = self.mode.get()
        if mode == "Cloud":
            return self.cloud_credentials(audio=audio)
        if mode not in ("Local", "Hybrid"):
            return None
        if mode == "Hybrid":
            cloud = self.cloud_credentials(audio=False)
            if not cloud:
                return None
            responses, model = cloud[0].responses, cloud[2]
        try:
            root = self.local.folder()
            speech = self.local.speech(root)
            has_audio = bool(speech.cli and speech.cli.is_file() and (root / local_ai.SPEECH).is_file())
            if audio and not has_audio:
                raise local_ai.LocalError("Select whisper-cli.exe and download Whisper first.")
            if mode == "Local":
                responses = self.local.text(root)
                local_ai.validate_cli(responses.exe, "ollama.exe")
                model = self.local.model.get()
            client = local_ai.client(mode, speech, responses)
            return client, local_ai.SPEECH if has_audio else "", model
        except local_ai.LocalError as exc:
            self.show_local()
            messagebox.showwarning("Local AI setup", str(exc))
            return None

    def cloud_credentials(self, *, audio=False):
        if not self.upload.get():
            return self.api_warning(self.upload, "Cloud consent is off. Only check the OpenAI consent box if everyone agrees to sharing the selected material.")
        key = self.key.get().strip()
        if not key:
            return self.api_warning(self.key, "Enter an OpenAI API key for this launch or set OPENAI_API_KEY before starting The Chronicler.")
        model = self.text_model.get().strip()
        if not model:
            return self.api_warning(self.text_model, "Enter a text model for AI notes and answers.")
        speech = self.audio_model.get().strip()
        if audio and not speech:
            return self.api_warning(self.audio_model, "Enter an audio model for transcription.")
        try:
            client = OpenAI(api_key=key, timeout=90, max_retries=1)
        except Exception:
            messagebox.showwarning("API", "The OpenAI client could not start. Check your installation and connection settings.")
            return None
        return client, speech, model

    def launch(self, fn):
        if self.busy:
            return
        self.set_busy(True)

        def worker():
            try:
                fn()
            except Exception as e:
                self.event("error", safe_error(e))
            finally:
                self.event("done", None)

        threading.Thread(target=worker, daemon=True).start()

    def start(self):
        if self.busy:
            return
        if shutil.disk_usage(self.campaign()).free < 256 * 1024**2:
            messagebox.showwarning("Storage", "Free at least 256 MB before starting.")
            return
        if not self.consent.get():
            self.tabs.select(4)
            messagebox.showinfo("Consent", "Get everyone’s consent before recording.")
            return
        devices = self.selected_audio()
        if not devices:
            return
        self.show_space()
        if shutil.disk_usage(self.campaign()).free < 256*1024**2 + len(devices)*32000*4*3600:
            if not messagebox.askyesno("Low recording space",self.audio_space.get()+"\nLess than four hours available. Continue?"):
                return
        live = self.live.get()
        creds = None
        if live:
            creds = self.credentials(audio=True)
            if creds is None:
                return
        p = self.campaign()
        s = core.new_session(p)
        self.changed()
        self.sess.set(s.name)
        self.load_session()
        self.set_busy(True)
        try:
            sound_check.remember(p, devices)
        except OSError:
            self.status.set("Could not remember audio choices.")
        kinds = self.approved()
        self.started_at = time.monotonic()
        if self.foundry_enabled.get():
            try:
                self.pair_code.set(
                    self.bridge.start(
                        s,
                        prepared_token=self.pair_code.get() or None,
                        origin=self.started_at,
                    )
                )
                self.foundry_status.set(
                    "Recording active. Pre-paired Chrome can now send observations."
                )
            except (OSError, ValueError) as e:
                self.bridge.stop()
                self.pair_code.set("")
                self.foundry_status.set("Foundry unavailable: " + safe_error(e))
                messagebox.showwarning(
                    "Foundry",
                    "Local bridge could not start; audio recording will continue. "
                    + safe_error(e),
                )
        q = queue.Queue()

        def processor():
            errors = []
            while True:
                item = q.get()
                if item is None or item is False:
                    break
                if not live:
                    continue
                try:
                    with self.ai_activity("Processing live notes"):
                        core.process_block(*creds, p, s, item)
                    self.event("refresh", None)
                except Exception as e:
                    errors.append(item)
                    self.event(
                        "status",
                        f"Processing failed for {item}: {safe_error(e)}. Audio retained; retry after stop.",
                    )
            if item is False:
                self.event(
                    "status",
                    "Recording failed. Any captured audio is retained; review the error message.",
                )
            elif live and not errors:
                try:
                    with self.ai_activity("Writing session report"):
                        core.finalize(creds[0], creds[2], p, s, kinds)
                    self.event(
                        "status", "Session report complete. Review before sharing."
                    )
                except Exception as e:
                    self.event("error", f"Report unavailable: {safe_error(e)}")
            else:
                self.event(
                    "status",
                    "Audio saved locally. "
                    + (
                        "Some blocks failed; use Process saved audio / retry."
                        if errors
                        else "Use Process saved audio when ready."
                    ),
                )
            self.event("done", None)

        def ended(failed):
            self.bridge.stop()
            self.event("bridge_end", None)
            self.event("capture_end", None)
            q.put(False if failed else None)

        threading.Thread(target=processor, daemon=True).start()
        self.clock.set("00:00:00")
        self.capture = Capture(
            devices,
            s,
            self.event,
            q.put,
            ended,
            self.started_at,
            on_failure=self.bridge.stop,
        )
        self.pause_btn.configure(state="normal", text="Pause")
        self.stop_btn.configure(state="normal")
        self.capture.start()
        self.ask_btn.configure(state="normal" if live else "disabled")

    def toggle_pause(self):
        if not self.capture:
            return
        if self.capture.pause.is_set():
            self.bridge.pause(False)
            self.capture.set_pause(False)
            self.pause_btn.configure(text="Pause")
            self.status.set("Recording resumed.")
        else:
            self.bridge.pause(True)
            self.capture.set_pause(True)
            self.pause_btn.configure(text="Resume")
            self.status.set(
                "Paused: incoming audio discarded; previous blocks may still process."
            )

    def stop(self):
        if self.capture and self.capture.save_failed:
            choice = messagebox.askyesnocancel(
                "Save interrupted",
                "Yes retries the save. No discards only the unsaved audio in memory. Cancel keeps waiting.",
            )
            if choice is not None:
                self.capture.discard = not choice
                self.capture.retry_save.set()
            return
        if self.capture:
            self.bridge.stop()
            self.pair_code.set("")
            self.capture.stop.set()
            self.stop_btn.configure(state="disabled")
            self.pause_btn.configure(state="disabled")
            self.status.set("Finishing saved audio and notes…")

    def recover_local(self):
        session = self.session()
        if not session:
            return
        recover(session)
        issues = gaps(session, False)
        self.status.set(
            "Local recovery finished. "
            + (
                "Review gaps: " + ", ".join(issues[:3])
                if issues
                else "No pending checkpoints."
            )
        )

    def missing_speech(self):
        if self.mode.get() == "Cloud":
            self.api_warning(self.audio_model, "Enter an audio model for transcription.")
        else:
            self.show_local()
            messagebox.showwarning("Local AI setup", "Select whisper-cli.exe and download Whisper first.")

    def retry(self):
        s = self.session()
        p = self.campaign()
        if not s:
            return
        creds = self.credentials()
        if creds is None:
            return
        try:
            recover(s)
        except Exception as exc:
            messagebox.showwarning("Recovery", safe_error(exc))
            return
        kinds = self.approved()
        partial = bool(gaps(s, False))
        if partial and not messagebox.askyesno(
            "Audio gaps",
            "Recording interrupted or missing tracks. Generate a clearly marked partial report?",
        ):
            return
        files = list(s.glob("*.wav"))
        prefixes = sorted({f.stem.rsplit("-", 1)[0] for f in files})
        minutes = 0
        for file in files:
            if not core.read(file.with_suffix(".transcript.txt")).strip():
                with wave.open(str(file), "rb") as src:
                    minutes += src.getnframes() / src.getframerate()
        if minutes and not creds[1]:
            self.missing_speech()
            return
        mode = self.mode.get()
        estimate = processing_notice(mode)
        billable = minutes if mode == "Cloud" else 0
        if mode != "Local" and (not billable or self.audio_rate.get().strip()) and self.note_rate.get().strip():
            try:
                total = core.estimate(billable, self.audio_rate.get() if billable else "0", len(prefixes)+1, self.note_rate.get())
            except ValueError as e:
                messagebox.showwarning("Estimated cost",str(e))
                return
            estimate += f"\nRough estimate ${total:.2f} before cache, silence, retries and extra synthesis calls."
        if not messagebox.askokcancel(
            mode + " processing",
            f"Up to {minutes:.1f} new audio minutes, {len(prefixes)} blocks and a final report.\nFoundry sources: "
            + (", ".join(sorted(kinds)) or "none")
            + "\n"
            + estimate,
        ):
            return

        @App.ai_activity(self, "Processing saved audio and report")
        def work():
            for i, prefix in enumerate(prefixes, 1):
                self.event("status", f"Processing {i}/{len(prefixes)} · {prefix}…")
                core.process_block(*creds, p, s, prefix)
                self.event("refresh", None)
            core.finalize(creds[0], creds[2], p, s, kinds, partial)
            self.event("status", "Report complete.")

        self.launch(work)

    def ask(self):
        p = self.campaign()
        s = self.session()
        question = self.question.get().strip()
        if not question or self.ask_running:
            return
        creds = self.credentials()
        if creds is None:
            return
        c, a, m = creds
        kinds = self.approved()
        refs = self.send_refs.get()

        @App.ai_activity(self, "Answering question")
        def work():
            observed = core.transcript(s) if s else ""
            if s and kinds:
                observed += "\nAPPROVED OBSERVATIONS:\n" + "\n".join(
                    foundry_bridge.evidence_parts(
                        s, kinds=kinds, exclude_historical_chat=True
                    )
                )
            if len(observed) > core.batch_size(c):
                observed = core.reduce_evidence(
                    c,
                    m,
                    [observed],
                    "Extract evidence relevant to this question, preserving earlier observations and uncertainty: "
                    + question,
                )
            self.event(
                "answer", core.ask(c, m, p, question, observed, refs=refs, before=s)
            )
            self.event("status", "Answer ready.")

        if self.capture:
            self.ask_running = True
            self.ask_btn.configure(state="disabled")

            def live_question():
                try:
                    work()
                except Exception as e:
                    self.event("error", safe_error(e))
                finally:
                    self.event("ask_done", None)

            threading.Thread(target=live_question, daemon=True).start()
        else:
            self.launch(work)

    def recap(self):
        p = self.campaign()
        s = self.session()
        if not s:
            messagebox.showinfo("Player recap", "Choose a saved session first.")
            return
        creds = self.credentials()
        if creds is None:
            return
        c, a, m = creds
        wavs = [w for w in sorted(s.glob("*.wav"))
                if not core.read(w.with_suffix(".transcript.txt")).strip()]
        mode = self.mode.get()
        if wavs and messagebox.askyesno("Transcribe for player recap",
                f"{len(wavs)} audio files have no transcript. Transcribe them {audio_route(mode)}? "
                "No keeps existing transcripts only."):
            if wavs and not a:
                self.missing_speech()
                return
            minutes = 0
            for file in wavs:
                with wave.open(str(file), "rb") as src:
                    minutes += src.getnframes() / src.getframerate()
        else:
            wavs, minutes = [], 0
        missing = gaps(s, transcripts=not wavs)
        if missing and not messagebox.askyesno("Partial recap",
                f"{len(missing)} coverage issues. Recover audio locally first if possible. Continue with a marked partial draft?"):
            return
        include_foundry = bool(foundry_bridge.records(s)) and messagebox.askyesno(
            "Recap evidence", f"Use approved player-visible chat and combat {text_route(mode)} for this recap? "
            "Choose No for transcripts only. Private sheet sections are excluded.")
        if not wavs and not include_foundry and not core.transcript(s).strip():
            messagebox.showinfo("No sources","Select a session with audio or transcripts, or approve visible Foundry events.")
            return
        sources = "Transcripts and approved chat/combat" if include_foundry else "Transcripts only"
        price = processing_notice(mode)
        billable = minutes if mode == "Cloud" else 0
        if mode != "Local" and self.note_rate.get().strip() and (not billable or self.audio_rate.get().strip()):
            try:
                total = core.estimate(billable, self.audio_rate.get() if billable else "0", 1, self.note_rate.get())
                price += f"\nRough estimate ${total:.2f} for audio and one text call. Extra calls and retries cost more."
            except ValueError as e:
                messagebox.showwarning("Estimated cost",str(e))
                return
        if not messagebox.askokcancel(mode + " session recap",
                f"{s.name}\n{sources}. New audio up to {minutes:.1f} minutes.\n{price}\n"
                "Continue with this recap? "
                "Previous sessions, campaign references and private reports are excluded."):
            return

        @App.ai_activity(self, "Preparing player recap")
        def work():
            for i, wav in enumerate(wavs, 1):
                self.event("status", f"Transcribing {i} of {len(wavs)} for player recap…")
                target = wav.with_suffix(".transcript.txt")
                if not core.read(target).strip():
                    text = core.transcribe(c, a, p, wav)
                    if not text.strip():
                        raise ValueError("Empty transcript")
                    core.write(target, text)
            r = core.player_recap(c, m, s, include_foundry, partial=bool(missing))
            self.event("answer", "DRAFT — REVIEW FOR SPOILERS BEFORE SHARING\n\n" + r)
            self.event("status", "Player recap draft saved locally.")
            self.event("review_recap", s)

        self.launch(work)

    def close(self):
        if self.busy or self.ask_running:
            messagebox.showinfo(
                "Working",
                "Stop recording if active, and allow processing to finish before closing.",
            )
            return
        self.bridge.close()
        self.local.server.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    ui = App(root)
    def on_start():
        dialog = ui.startup_permissions()
        updater.confirm_start()
        ui.make_shortcut()
        ui.installation_info.set(updater.installation_status())
        if os.environ.get("CHRONICLER_TRIAL"):
            ui.status.set(f"Updated successfully to The Chronicler v{updater.VERSION}.")
        if ui.check_on_launch.get():
            dialog.bind("<Destroy>", lambda event: root.after_idle(lambda: ui.check_updates(automatic=True)) if event.widget is dialog else None)
    root.after_idle(on_start)
    try:
        root.mainloop()
    finally:
        ui.local.server.stop()
    if ui.restart_requested:
        raise SystemExit(updater.launcher.RESTART)
