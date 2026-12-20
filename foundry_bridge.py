"""Opt-in loopback receiver; no Foundry credentials, server calls, or remote access."""

import json, secrets, threading, time, hmac, hashlib
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import structured_data

PORT = 18743
KINDS = {
    "attributes",
    "actions",
    "inventory",
    "goals",
    "biography",
    "effects",
    "character",
    "chat",
    "combat",
}
MAX = 110000

import os, copy, collections, bisect

_log_lock = threading.RLock()
_index = collections.OrderedDict()
damaged = set()


def records(session, start=None, end=None):
    if not session:
        return []
    f = Path(session) / "foundry.jsonl"
    if not f.exists():
        return []
    with _log_lock:
        stat = f.stat()
        old = _index.pop(f, None)
        if (
            not old
            or stat.st_size < old[0]
            or (stat.st_size == old[0] and stat.st_mtime_ns != old[1])
        ):
            old = (0, 0, [], [])
            damaged.discard(f)
        offset, _, items, times = old
        if offset != stat.st_size:
            with f.open("rb") as stream:
                stream.seek(offset)
                for line in stream:
                    try:
                        row = json.loads(line)
                        if (
                            row["kind"] not in KINDS
                            or not isinstance(row["text"], str)
                            or not isinstance(row["seconds"], (float, int))
                            or not isinstance(row["captured"], str)
                        ):
                            raise ValueError()
                        if "structured" in row:
                            row["structured"] = structured_data.validate_rows(
                                row["structured"]
                            )
                        if not all(
                            isinstance(row.get(k, ""), str)
                            for k in (
                                "actor",
                                "section",
                                "message_id",
                                "event_class",
                                "event_time",
                                "event_age",
                            )
                        ):
                            raise ValueError()
                        if not all(
                            isinstance(x.get("key"), str)
                            and isinstance(x.get("text"), str)
                            for x in row.get("fragments", [])
                        ):
                            raise ValueError()
                        row["session_id"] = f.parent.name
                        items.append(row)
                        times.append(row["seconds"])
                    except (ValueError, KeyError, TypeError, AttributeError):
                        damaged.add(f)
                offset = stream.tell()
        _index[f] = (offset, stat.st_mtime_ns, items, times)
        while len(_index) > 64:
            _index.popitem(last=False)
        if start is None:
            return items[:]
        return items[
            bisect.bisect_left(times, start) : (
                bisect.bisect_left(times, end) if end is not None else None
            )
        ]


class LocalServer(ThreadingHTTPServer):
    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(*args)

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        request.settimeout(5)
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            self.slots.release()


def append_records(path, rows):
    with _log_lock:
        start = path.stat().st_size if path.exists() else 0
        try:
            with path.open("ab+") as f:
                if start:
                    f.seek(-1, 2)
                    if f.read(1) != b"\n":
                        f.write(b"\n")
                f.write(
                    b"".join(
                        (json.dumps(r, ensure_ascii=False) + chr(10)).encode()
                        for r in rows
                    )
                )
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            if path.exists() and path.stat().st_size > start:
                with path.open("r+b") as f:
                    f.truncate(start)
            raise


CHARACTER_KINDS = KINDS - {"chat", "combat"}


def _identity(r):
    kind = r["kind"]
    if kind == "chat":
        return (
            kind,
            r.get("message_id")
            or ("unverified-" + hashlib.sha256(r["text"].encode()).hexdigest()[:16]),
        )
    if kind == "combat":
        return (kind,)
    return (kind, r.get("actor") or "legacy unknown actor", r.get("section") or kind)


def _merge(items):
    """Merge captured fragments; missing rows are not proof of deletion."""
    groups = {}
    for r in items:
        key = _identity(r)
        if key not in groups:
            groups[key] = {"fragments": {}, "last": r, "legacy": []}
        g = groups[key]
        g["last"] = r
        if r["kind"] == "combat":
            g["fragments"].clear()
            g["legacy"] = [r["text"]]
        elif r.get("fragments"):
            for f in r["fragments"]:
                g["fragments"][f["key"]] = f["text"]
        elif r["kind"] == "chat" and not r.get("message_id"):
            if r["text"] not in g["legacy"]:
                g["legacy"].append(r["text"])
        else:
            g["legacy"] = [r["text"]]
    return groups


def _render_group(key, g):
    r = g["last"]
    kind = r["kind"]
    label = " / ".join(key)
    if kind == "chat":
        label += (
            " ["
            + r.get("event_class", "unknown")
            + " event time; "
            + r.get("event_time", r.get("event_age", "unverified"))
            + "]"
        )
    if kind == "chat" and not r.get("message_id"):
        label += " (unverified; do not count as distinct rolls)"
    if kind in CHARACTER_KINDS:
        label += " (last observed fragments; missing rows may be stale)"
    return f"[{r['seconds']}s | {label} | {r['captured']}]\n" + "\n".join(
        g["legacy"] + list(g["fragments"].values())
    )


def profile_text(session, kinds=None, history=False):
    if not session:
        return ""
    session = Path(session)
    items = []
    if history:
        for old in sorted(session.parent.iterdir()):
            if old.is_dir() and old.name < session.name:
                items.extend(r for r in records(old) if r["kind"] in CHARACTER_KINDS)
    items.extend(records(session))
    if kinds is not None:
        items = [r for r in items if r["kind"] in kinds]
    return "\n\n".join(_render_group(k, g) for k, g in _merge(items).items())


def evidence_parts(
    session, start=None, end=None, kinds=None, exclude_historical_chat=False
):
    items = records(session, start, end)
    if exclude_historical_chat:
        items = [
            r
            for r in items
            if r.get("kind") != "chat" or r.get("event_class") == "session"
        ]
    if start is not None:
        items = [
            x
            for x in items
            if start <= x["seconds"] < (end if end is not None else float("inf"))
        ]
    if kinds is not None:
        items = [x for x in items if x["kind"] in kinds]
    # Preserve chronological state changes; chat IDs merge into one observation per range.
    chat = {}
    out = []
    for r in items:
        if r["kind"] == "chat":
            k = _identity(r)
            if k not in chat:
                chat[k] = []
                out.append(("chat", k))
            chat[k].append(r)
        else:
            out.append(("record", r))
    parts = []
    for typ, x in out:
        if typ == "chat":
            parts.append(_render_group(x, _merge(chat[x])[x]))
        else:
            parts.append(
                f"[{x['seconds']}s | {' / '.join(_identity(x))} | {x['captured']}]\n{x['text']}"
                + (
                    "\nSTRUCTURED OBSERVATIONS:\n" + structured_data.context_text([x])
                    if structured_data.enrich_rows(x) and x["kind"] != "combat"
                    else ""
                )
            )
    return parts


def evidence(session, start=None, end=None, limit=42000, latest=False):
    out = (
        profile_text(session)
        if latest
        else "\n\n".join(evidence_parts(session, start, end))
    )
    if limit is not None and len(out) > limit:
        out = (
            "[Context exceeds preview limit; use session report for full batched history.]\n"
            + out[: limit // 2]
            + "\n[... middle omitted ...]\n"
            + out[-limit // 2 :]
        )
    return out


class Bridge:
    def __init__(self, notify=lambda: None, port=PORT):
        self.notify = notify
        self.port = port
        self.lock = threading.Lock()
        self.session = None
        self.token = ""
        self.paused = False
        self.server = None
        self.last = {}
        self.begin = 0
        self.merged = {}
        self.structured_last = {}
        self.chat_classes = {}
        self.started_wall = None

    def _listen(self):
        if self.server is None:
            owner = self

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *args):
                    pass

                def do_POST(self):
                    self.connection.settimeout(5)
                    if (
                        self.path != "/capture"
                        or self.headers.get("Host")
                        != f"127.0.0.1:{owner.server.server_port}"
                    ):
                        self.reply(404)
                        return
                    # Extension fetches from its service worker, not the web page.
                    origin = self.headers.get("Origin", "")
                    if origin and not origin.startswith("chrome-extension://"):
                        self.reply(403)
                        return
                    try:
                        auth = self.headers.get("Authorization", "")
                        if not owner.token or not hmac.compare_digest(
                            auth, "Bearer " + owner.token
                        ):
                            self.reply(401)
                            return
                        size = int(self.headers.get("Content-Length", "0"))
                        if not 0 < size <= MAX:
                            self.reply(413)
                            return
                        if (
                            self.headers.get("Content-Type", "").split(";")[0]
                            != "application/json"
                        ):
                            self.reply(415)
                            return
                        data = json.loads(self.rfile.read(size))
                        code = owner.accept(self.headers.get("Authorization", ""), data)
                    except OSError:
                        code = 507
                    except (ValueError, TypeError):
                        code = 400
                    self.reply(code)

                def reply(self, code):
                    self.send_response(code)
                    self.send_header("Content-Type", "text/plain")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(str(code).encode())

            self.server = LocalServer(("127.0.0.1", self.port), Handler)
            self.server.daemon_threads = True
            threading.Thread(
                target=self.server.serve_forever, args=(0.05,), daemon=True
            ).start()

    def prepare(self):
        """Reserve a pairing code without opening a capture session."""
        self._listen()
        with self.lock:
            if self.session is not None:
                raise RuntimeError("Cannot prepare during capture")
            if not self.token:
                self.token = secrets.token_urlsafe(24)
            return self.token

    def start(self, session, prepared_token=None, origin=None):
        self._listen()
        with self.lock:
            if prepared_token is not None:
                if (
                    self.session is not None
                    or not self.token
                    or not hmac.compare_digest(self.token, prepared_token)
                ):
                    raise ValueError("Pairing code expired")
            else:
                self.token = secrets.token_urlsafe(24)
            self.session = Path(session)
            self.paused = False
            self.last = {}
            self.merged = {}
            self.begin = origin or time.monotonic()
            self.started_wall = datetime.now(timezone.utc)
            self.structured_last = {}
            self.chat_classes = {}
            return self.token

    def pause(self, value):
        with self.lock:
            self.paused = value

    def stop(self):
        with self.lock:
            self.session = None
            self.token = ""
            self.paused = False

    def close(self):
        self.stop()
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def accept(self, auth, data):
        changed = False
        with self.lock:
            if not self.token or not hmac.compare_digest(auth, "Bearer " + self.token):
                return 401
            if self.session is None:
                return 425  # paired, waiting for explicit start
            if self.paused:
                return 409
            if (
                not isinstance(data, dict)
                or not isinstance(data.get("snapshots"), list)
                or len(data["snapshots"]) > 10
            ):
                return 400
            if not data["snapshots"]:
                return 200  # readiness probe; never writes
            clean = []
            for x in data["snapshots"]:
                if (
                    not isinstance(x, dict)
                    or x.get("kind") not in KINDS
                    or not isinstance(x.get("text"), str)
                    or len(x["text"]) > 16000
                ):
                    return 400
                r = {"kind": x["kind"], "text": x["text"].strip()}
                for field, size in [
                    ("actor", 100),
                    ("section", 100),
                    ("message_id", 150),
                ]:
                    val = x.get(field, "")
                    if not isinstance(val, str) or len(val) > size:
                        return 400
                    if val:
                        r[field] = val
                fs = x.get("fragments", [])
                if not isinstance(fs, list) or len(fs) > 280:
                    return 400
                for f in fs:
                    if (
                        not isinstance(f, dict)
                        or not isinstance(f.get("key"), str)
                        or len(f["key"]) > 1000
                        or not isinstance(f.get("text"), str)
                        or len(f["text"]) > 1000
                    ):
                        return 400
                if fs:
                    r["fragments"] = [{"key": f["key"], "text": f["text"]} for f in fs]
                try:
                    r["structured"] = structured_data.validate_rows(
                        x.get("structured", [])
                    )
                except ValueError:
                    return 400
                for field, size in [("event_time", 80), ("event_age", 100)]:
                    val = x.get(field, "")
                    if not isinstance(val, str) or len(val) > size:
                        return 400
                    if val:
                        r[field] = val
                if r["text"]:
                    clean.append(r)
            if clean:
                keys = {_identity(r) for r in clean}
                stage = {
                    name: {k: copy.deepcopy(cache[k]) for k in keys if k in cache}
                    for name in ("last", "merged", "structured_last", "chat_classes")
                    for cache in [getattr(self, name)]
                }
                pending = []
                for r in clean:
                    k = _identity(r)
                    fs = r.get("fragments", [])
                    sr = r.get("structured", [])
                    prevsr = stage["structured_last"].setdefault(k, {})
                    newrows = [v for v in sr if prevsr.get(v["key"]) != v]
                    prevsr.update((v["key"], v) for v in newrows)
                    if r["kind"] == "chat":
                        r["event_class"] = stage["chat_classes"].setdefault(
                            k,
                            structured_data.chat_class(
                                r, self.started_wall, datetime.now(timezone.utc)
                            ),
                        )
                    # Per-fragment changes prevent repeated scroll snapshots and chat replays.
                    if (
                        fs
                        and r["kind"] != "combat"
                        and not (r["kind"] == "chat" and not r.get("message_id"))
                    ):
                        prev = stage["merged"].setdefault(k, {})
                        delta = [v for v in fs if prev.get(v["key"]) != v["text"]]
                        if not delta and not newrows:
                            continue
                        prev.update((v["key"], v["text"]) for v in delta)
                        # Log only changed fragments, retaining full first-seen message content.
                        r["fragments"] = delta
                        r["text"] = (
                            "\n".join(v["text"] for v in delta)[:16000] or r["text"]
                        )
                    else:
                        if stage["last"].get(k) == r["text"] and not newrows:
                            continue
                        stage["last"][k] = r["text"]
                    r["structured"] = (
                        newrows if r["kind"] not in {"chat", "combat"} else sr
                    )
                    r.update(
                        seconds=int(time.monotonic() - self.begin),
                        captured=datetime.now(timezone.utc).isoformat(
                            timespec="seconds"
                        ),
                    )
                    pending.append(r)
                if pending:
                    try:
                        append_records(self.session / "foundry.jsonl", pending)
                    except OSError:
                        return 507
                    for name, updates in stage.items():
                        getattr(self, name).update(updates)
                    changed = True
        if changed:
            self.notify()
        return 200


def dashboard_records(session, history=True):
    if not session:
        return []
    session = Path(session)
    items = []
    if history:
        for old in sorted(session.parent.iterdir()):
            if old.is_dir() and old.name < session.name:
                items.extend(
                    r for r in records(old) if r.get("kind") in CHARACTER_KINDS
                )
    return items + records(session)


def structured_context(session, history=True):
    return structured_data.context_text(dashboard_records(session, history))
