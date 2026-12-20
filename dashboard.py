"""RPG dashboard widgets; display only structured observed values, not invented stats."""

import tkinter as tk
from tkinter import ttk
import re
from structured_data import collect
import journal_markup


class Dashboard:
    def __init__(self, parent, palette):
        self.c = palette
        self.frames = {}
        self.last = {}
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill="both", expand=True)
        self.style = ttk.Style(parent)
        c = palette
        self.style.configure(
            "Codex.Treeview",
            background=c["paper"],
            fieldbackground=c["paper"],
            foreground=c["ink"],
            rowheight=29,
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "Codex.Treeview.Heading",
            background=c["panel"],
            foreground=c["gold"],
            font=("Segoe UI", 10, "bold"),
        )
        self.style.map(
            "Codex.Treeview",
            background=[("selected", "#554935")],
            foreground=[("selected", c["ink"])],
        )
        for title in ("Character", "Inventory", "Combat", "Quests & NPCs"):
            outer = ttk.Frame(self.notebook, padding=4)
            self.notebook.add(outer, text=title)
            cv = tk.Canvas(outer, bg=c["bg"], highlightthickness=0)
            cv.pack(side="left", fill="both", expand=True)
            sb = ttk.Scrollbar(outer, command=cv.yview)
            sb.pack(side="right", fill="y")
            cv.configure(yscrollcommand=sb.set)
            body = ttk.Frame(cv, padding=8)
            win = cv.create_window((0, 0), window=body, anchor="nw")
            body.bind(
                "<Configure>", lambda e, v=cv: v.configure(scrollregion=v.bbox("all"))
            )
            cv.bind(
                "<Configure>", lambda e, v=cv, w=win: v.itemconfigure(w, width=e.width)
            )
            self.frames[title] = body

    def label(self, parent, text, large=False):
        c = self.c
        return tk.Label(
            parent,
            text=text,
            bg=c["bg"],
            fg=c["gold"] if large else c["muted"],
            font=("Georgia", 16, "bold") if large else ("Segoe UI", 10),
            anchor="w",
            justify="left",
            wraplength=670,
        )

    def heading(self, parent, text):
        self.label(parent, text, True).pack(fill="x", pady=(12, 5))

    def table(self, parent, headers, rows):
        if not rows:
            return
        holder = ttk.Frame(parent)
        holder.pack(fill="x", pady=(0, 8))
        tree = ttk.Treeview(
            holder,
            columns=tuple(str(i) for i in range(len(headers))),
            show="headings",
            height=min(9, len(rows)),
            style="Codex.Treeview",
            selectmode="browse",
        )
        for i, h in enumerate(headers):
            tree.heading(str(i), text=h)
            tree.column(str(i), width=140 if i == 0 else 220, minwidth=80, stretch=True)
        tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(holder, command=tree.yview)
        sb.pack(side="right", fill="y")
        tree.configure(yscrollcommand=sb.set)
        xbar = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        xbar.pack(fill="x")
        tree.configure(xscrollcommand=xbar.set)
        for values in rows:
            tree.insert(
                "", "end", values=tuple(str(v).replace("\n", " · ") for v in values)
            )
        detail = tk.StringVar(value="Select a row to read its full details.")
        lab = tk.Label(
            parent,
            textvariable=detail,
            bg=self.c["panel"],
            fg=self.c["ink"],
            font=("Segoe UI", 10),
            justify="left",
            anchor="w",
            wraplength=650,
            padx=8,
            pady=5,
        )
        lab.pack(fill="x", pady=(0, 6))

        def select(_):
            if tree.selection():
                idx = tree.index(tree.selection()[0])
                detail.set("\n".join(f"{h}: {v}" for h, v in zip(headers, rows[idx])))

        tree.bind("<<TreeviewSelect>>", select)

    def bar(self, parent, label, value, stamp=""):
        c = self.c
        m = re.fullmatch(r"(\d+)\s*/\s*(\d+)", value)
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=3)
        tk.Label(
            row, text=label, bg=c["bg"], fg=c["ink"], font=("Segoe UI", 11, "bold")
        ).pack(side="left")
        tk.Label(
            row, text=value, bg=c["bg"], fg=c["ink"], font=("Consolas", 12, "bold")
        ).pack(side="right")
        if not m:
            return
        n, d = map(int, m.groups())
        cv = tk.Canvas(parent, height=13, bg=c["paper"], highlightthickness=0)
        cv.pack(fill="x", pady=(0, 5))
        color = {"Health": "#438b57", "Focus": "#9259d6", "Investiture": "#437ed6"}.get(
            label, c["gold"]
        )
        cv.bind(
            "<Configure>",
            lambda e: (
                cv.delete("all"),
                cv.create_rectangle(
                    0,
                    0,
                    e.width * min(1, n / d) if d else 0,
                    e.height,
                    fill=color,
                    outline="",
                ),
            ),
        )
        if stamp:
            self.label(parent, "Observed " + stamp).pack(anchor="w")

    def render(self, items, notes=""):
        rows, chat, combat = collect(items)

        def needs_update(tab, signature):
            if self.last.get(tab) == signature:
                return False
            for widget in self.frames[tab].winfo_children():
                widget.destroy()
            self.last[tab] = signature
            return True

        groups = {
            "Character": {
                "Stats",
                "Resources",
                "Abilities",
                "Skills",
                "Effects & injuries",
                "Biography",
                "Character",
            },
            "Inventory": {"Inventory"},
            "Quests & NPCs": {"Goals & connections"},
        }
        for tab, allowed in groups.items():
            f = self.frames[tab]
            selected = [r for r in rows if r["group"] in allowed]
            if not needs_update(
                tab, (selected, notes if tab == "Quests & NPCs" else "")
            ):
                continue
            self.label(
                f, "LAST OBSERVED  •  Partial captures may be stale. Verify in Foundry."
            ).pack(fill="x")
            if not selected:
                self.label(
                    f,
                    "No structured observations yet. Open the relevant Foundry tab and scroll. Older raw snapshots are available in the Foundry tab.",
                ).pack(fill="x", pady=12)
            for actor in dict.fromkeys(r["actor"] for r in selected):
                self.heading(f, actor)
                ar = [r for r in selected if r["actor"] == actor]
                for r in ar:
                    if r["group"] == "Resources":
                        self.bar(f, r["label"], r["value"], r["captured"])
                for group in (
                    "Stats",
                    "Skills",
                    "Abilities",
                    "Effects & injuries",
                    "Biography",
                    "Character",
                    "Inventory",
                    "Goals & connections",
                ):
                    g = [r for r in ar if r["group"] == group]
                    if not g:
                        continue
                    self.heading(f, group)
                    self.table(
                        f,
                        (
                            ("Item", "Quantity", "Observed details", "Observed UTC")
                            if group == "Inventory"
                            else ("Name", "Value / details", "Observed UTC")
                        ),
                        [
                            (
                                (r["label"], r["value"], r["extra"], r["captured"])
                                if group == "Inventory"
                                else (
                                    r["label"],
                                    r["value"]
                                    + (" • " + r["extra"] if r["extra"] else ""),
                                    r["captured"],
                                )
                            )
                            for r in g
                        ],
                    )
            if tab == "Quests & NPCs" and notes:
                self.heading(f, "Session notes — NPC and quest references")
                t = tk.Text(
                    f,
                    height=10,
                    wrap="word",
                    bg=self.c["paper"],
                    fg=self.c["ink"],
                    relief="flat",
                )
                t.pack(fill="both", expand=True)
                journal_markup.configure(t, self.c)
                journal_markup.render(t, notes)
        if not needs_update("Combat", (chat, combat)):
            return
        f = self.frames["Combat"]
        self.label(
            f, "Rolls are not applied damage. Capture time is not event time."
        ).pack(fill="x")
        for category, title in [
            ("session", "Confirmed session-time chat"),
            ("historical", "Earlier chat — historical"),
            ("unknown", "Chat — event time unverified"),
        ]:
            rs = [r for r in chat if r["event_class"] == category]
            self.heading(f, title)
            if rs:
                self.table(
                    f,
                    ("Event time / age", "Visible card"),
                    [
                        (r["event_time"] or r["event_age"] or "Unverified", r["value"])
                        for r in rs
                    ],
                )
            else:
                self.label(f, "No observations.").pack(fill="x")
        self.heading(f, "Combat tracker observations")
        if combat:
            self.table(
                f,
                ("Captured UTC", "Visible tracker"),
                [(r["captured"], r["value"]) for r in combat],
            )
        else:
            self.label(f, "No tracker observations.").pack(fill="x")
