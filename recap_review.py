"""Local session review and explicit clipboard export. No network calls."""
import re
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
import journal_markup
from evidence import read, publish


def units(text):
    return len(text.encode("utf-16-le")) // 2


def messages(text, limit=1900):
    """Prefer section and paragraph boundaries. Never break a protected span."""
    text = text.strip("\n")
    if not text.strip():
        raise ValueError("Write a recap first.")
    if re.search(r"@(everyone|here)\b|<@(?:!|&)?[0-9]+>", text, re.I):
        raise ValueError("Remove Discord mentions before copying.")
    boundaries = []
    open_marks = set()
    start = 0
    offset = 0
    result = []
    lines = text.split("\n")
    for i, line in enumerate(lines):
        scan = re.sub(r"^\s*\*\s+", "", line)
        for mark in re.findall(r"(?<!\\)(?:`{3}|`|\|\||\*\*|__|~~|\*)", scan):
            if "```" in open_marks and mark != "```":
                continue
            if "`" in open_marks and mark != "`":
                continue
            open_marks.symmetric_difference_update({mark})
        end = offset + len(line)
        if units(text[start:end]) > limit:
            valid = [(rank, pos) for rank, pos in boundaries if start < pos <= offset and text[start:pos].strip()]
            if not valid:
                raise ValueError("Shorten the long line or formatted block before copying.")
            _, cut = max(valid)
            if units(text[cut:end]) > limit:
                cut = max(pos for _, pos in valid)
            if units(text[cut:end]) > limit:
                raise ValueError("Shorten the long line or formatted block before copying.")
            result.append(text[start:cut].strip("\n"))
            start = cut
            boundaries = [(r, p) for r, p in boundaries if p > cut]
        offset = end + 1
        if not open_marks and i + 1 < len(lines):
            rank = 3 if lines[i+1].startswith("#") else 2 if not line.strip() else 1
            boundaries.append((rank, offset))
    if open_marks:
        raise ValueError("Close unmatched bold, spoiler, strike or code markers first.")
    result.append(text[start:].strip("\n"))
    return [m for m in result if m.strip()]


def review(root, session, palette, fresh=False):
    draft = session / "player-recap-DRAFT.md"
    edited = session / "player-recap-edited.md"
    if not draft.exists() and not edited.exists():
        messagebox.showinfo("Player recap", "Choose Draft player recap first.")
        return
    original = read(draft if fresh or not edited.exists() else edited)
    win = tk.Toplevel(root)
    win.title("Player recap • " + session.name)
    win.geometry("900x620")
    win.transient(root)
    win.grab_set()
    win.configure(bg=palette["bg"])
    ttk.Label(win, text="Review names, spoilers and private details before copying. Nothing is posted automatically.").pack(pady=8)
    tabs = ttk.Notebook(win)
    tabs.pack(fill="both", expand=True, padx=12)
    def box(label):
        widget = ScrolledText(tabs, wrap="word", undo=True, bg=palette["paper"], fg=palette["ink"],
                              insertbackground=palette["gold"], padx=14, pady=12, font=("Segoe UI", 11))
        tabs.add(widget.frame, text=label)
        return widget
    edit = box("Edit Markdown")
    preview = box("Preview")
    part = box("Discord messages")
    journal_markup.configure(preview, palette)
    edit.insert("1.0", original)
    edit.edit_reset()
    approved = tk.BooleanVar(win)
    status = tk.StringVar(win, "Review the draft, then select Discord messages.")
    ttk.Label(win, textvariable=status, wraplength=800).pack(pady=5)
    tools = ttk.Frame(win)
    tools.pack(pady=8)
    def value():
        return edit.get("1.0", "end-1c")
    def save():
        nonlocal original
        try:
            publish(edited, value())
        except OSError:
            messagebox.showerror("Save failed", "Check free space and folder access.", parent=win)
            return False
        original = value()
        status.set("Saved locally. Your generated draft is unchanged.")
        return True
    def close():
        if value() != original:
            yes = messagebox.askyesnocancel("Unsaved edits", "Save before closing?", parent=win)
            if yes is None or (yes and not save()):
                return
        win.destroy()
    def show(delta=0):
        nonlocal index
        index = min(max(0, index + delta), max(0, len(parts)-1))
        approved.set(False)
        part.configure(state="normal")
        part.delete("1.0", "end")
        if parts:
            part.insert("1.0", parts[index])
            status.set(f"Message {index+1} of {len(parts)} • {units(parts[index])} of 1900 • Check each part before copying.")
        part.configure(state="disabled")
    def changed(event=None):
        nonlocal parts, index
        parts, index = [], 0
        show()
        tab = tabs.index("current")
        if tab == 1:
            journal_markup.render(preview, value())
            status.set("Local preview. Check the exact Markdown in Discord messages.")
        elif tab == 2:
            try:
                parts = messages(value())
                show()
            except ValueError as error:
                status.set(str(error))
        else:
            status.set("Edit this session only. Use ||text|| for spoilers.")
    def copy():
        if not parts or not approved.get() or tabs.index("current") != 2:
            status.set("Open Discord messages and confirm review of the displayed part.")
            return
        win.clipboard_clear()
        win.clipboard_append(parts[index])
        approved.set(False)
        status.set(f"Copied message {index+1} of {len(parts)}. Paste it into Discord yourself.")
    parts, index = [], 0
    ttk.Button(tools, text="Save edits", command=save).pack(side="left")
    if edited.exists() and draft.exists():
        def switch():
            nonlocal original
            if value()!=original and not messagebox.askyesno("Replace unsaved text", "Discard unsaved changes?", parent=win):
                return
            target = edited if value()==read(draft) else draft
            original = read(target)
            edit.delete("1.0", "end")
            edit.insert("1.0", original)
            edit.edit_reset()
            tabs.select(0)
            changed()
        ttk.Button(tools, text="Draft / edits", command=switch).pack(side="left")
    ttk.Button(tools, text="Previous", command=lambda:show(-1)).pack(side="left")
    ttk.Button(tools, text="Next", command=lambda:show(1)).pack(side="left")
    ttk.Checkbutton(tools, text="Reviewed this part", variable=approved).pack(side="left")
    ttk.Button(tools, text="Copy for Discord", command=copy).pack(side="left")
    tabs.bind("<<NotebookTabChanged>>", changed)
    win.protocol("WM_DELETE_WINDOW", close)
