"""Local recording checkpoints. The last complete minute remains playable on its own."""

import json, os, shutil, time, wave, threading
from pathlib import Path
import numpy as np
import pyaudiowpatch as pa


def atomic(path, data):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    tmp.replace(path)


def metadata(path, data):
    atomic(path, json.dumps(data).encode())


def assemble(folder, session, end=None):
    prefix = folder.name
    info = json.loads((folder / "info.json").read_text())
    parts = sorted(folder.glob("*.pcm"))
    if not parts:
        raise ValueError("No complete checkpoints")
    counts = {}
    for track in info["tracks"]:
        files = sorted(folder.glob("*-" + track + ".pcm"))
        if not files:
            continue
        dest = session / (prefix + "-" + track + ".wav")
        tmp = dest.with_suffix(".wav.part")
        with tmp.open("wb") as file:
            with wave.open(file, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                for f in files:
                    w.writeframesraw(f.read_bytes())
                counts[track] = w.getnframes()
            file.flush()
            os.fsync(file.fileno())
        tmp.replace(dest)
    info.update(
        end=end if end is not None else info["start"] + max(counts.values()) / 16000,
        samples=counts,
    )
    metadata(session / (prefix + ".block.json"), info)
    # Move the committed checkpoint directory out of recovery before deleting it.
    completed = folder.with_name(folder.name + ".committed")
    folder.rename(completed)
    shutil.rmtree(completed, ignore_errors=True)
    return prefix


def recover(session):
    for folder in sorted((session / "pending").glob("*s")):
        if (
            folder.is_dir()
            and (folder / "info.json").exists()
            and any(folder.glob("*.pcm"))
        ):
            assemble(folder, session)


class Capture:
    def __init__(
        self,
        devices,
        session,
        event,
        on_block,
        on_end,
        origin=None,
        on_failure=lambda: None,
    ):
        self.on_failure = on_failure
        self.devices = devices
        self.session = session
        self.event = event
        self.on_block = on_block
        self.on_end = on_end
        self.stop = threading.Event()
        self.pause = threading.Event()
        self.lock = threading.Lock()
        self.buffers = {k: [] for k, _ in devices}
        self.formats = {}
        self.streams = []
        self.failed = False
        self.retry_save = threading.Event()
        self.save_failed = False
        self.discard = False
        self.origin = origin or time.monotonic()
        self.last = {}
        self.levels = {}
        self.voice = {}
        self.overflow = set()
        self.index = 0
        self.block_start = 0.0
        self.folder = None
        self.pauses = []
        self.track_start = {}
        self.gaps = set()

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()

    def elapsed(self):
        return time.monotonic() - self.origin

    def set_pause(self, paused):
        with self.lock:
            if paused:
                self.pause.set()
                self.pauses.append([self.elapsed(), None])
            else:
                self.pauses[-1][1] = self.elapsed()
                self.pause.clear()
                self.voice = {k: time.monotonic() for k in self.buffers}

    def callback(self, label):
        def cb(data, frames, timing, status):
            with self.lock:
                now = time.monotonic()
                self.last[label] = now
                if not self.pause.is_set() and not self.stop.is_set():
                    if status:
                        self.overflow.add(label)
                    if data:
                        self.track_start.setdefault(label, now - self.origin)
                        self.buffers[label].append(data)
                        a = np.frombuffer(data, dtype="<i2")
                        peak = max(abs(int(a.max())), abs(int(a.min())))
                        self.levels[label] = max(peak, self.levels.get(label, 0))
                        if peak >= 70:
                            self.voice[label] = now
            return None, pa.paContinue

        return cb

    def checkpoint(self):
        with self.lock:
            batches = {k: v[:] for k, v in self.buffers.items()}
            pauses = [p[:] for p in self.pauses]
            starts = dict(self.track_start)
        if not any(batches.values()):
            return
        if self.folder is None:
            self.folder = self.session / "pending" / f"{int(self.block_start):07d}s"
        self.folder.mkdir(exist_ok=True, parents=True)
        metadata(
            self.folder / "info.json",
            dict(
                start=self.block_start,
                tracks=list(batches),
                first_frames=starts,
                pauses=pauses,
                gaps=sorted(self.gaps),
            ),
        )
        for label, frames in batches.items():
            if not frames:
                continue
            ch, rate = self.formats[label]
            samples = (
                np.frombuffer(b"".join(frames), dtype="<i2")
                .reshape(-1, ch)
                .mean(axis=1)
            )
            count = max(1, round(len(samples) * 16000 / rate))
            pcm = (
                np.interp(
                    np.arange(count) * rate / 16000, np.arange(len(samples)), samples
                )
                .clip(-32768, 32767)
                .astype("<i2")
            )
            atomic(self.folder / f"{self.index:06d}-{label}.pcm", pcm.tobytes())
        with self.lock:
            for label, v in batches.items():
                del self.buffers[label][: len(v)]
        self.index += 1

    def flush(self, end):
        self.checkpoint()
        if self.folder is not None:
            prefix = assemble(self.folder, self.session, end)
            self.folder = None
            self.on_block(prefix)
            self.event("status", f"Saved audio block {prefix}.")
        with self.lock:
            self.track_start = {k: end for k, buf in self.buffers.items() if buf}
        self.block_start = end
        self.index = 0

    def monitor(self, now):
        with self.lock:
            levels = self.levels
            self.levels = {}
            over = self.overflow
            self.overflow = set()
            for label, _ in self.devices:
                if now - self.last.get(label, self.origin) > 8:
                    raise RuntimeError("Audio device stopped sending frames")
        if over:
            self.gaps.update(over)
            self.event("status", "Audio interruption on " + ", ".join(over))

        def meter(k):
            if self.pause.is_set():
                return k + " paused"
            if now - self.voice.get(k, self.origin) > 20:
                return k + " SILENT — check device"
            return (
                k
                + " "
                + ("▮" * min(10, int((levels.get(k, 0) / 32768) ** 0.5 * 14))).ljust(
                    10, "·"
                )
            )

        self.event("levels", "     ".join(meter(k) for k in self.buffers))

    def run(self):
        audio = None
        marker = self.session / "recording.json"
        try:
            metadata(marker, dict(tracks=list(self.buffers), state="open"))
            audio = pa.PyAudio()
            for label, d in self.devices:
                fresh = audio.get_device_info_by_index(int(d["index"]))
                if any(
                    d.get(k) != fresh.get(k)
                    for k in ("name", "hostApi", "isLoopbackDevice")
                ):
                    raise ValueError("Device changed")
                ch = int(fresh["maxInputChannels"])
                rate = int(fresh["defaultSampleRate"])
                self.formats[label] = (ch, rate)
                self.streams.append(
                    audio.open(
                        format=pa.paInt16,
                        channels=ch,
                        rate=rate,
                        input=True,
                        input_device_index=int(fresh["index"]),
                        frames_per_buffer=1024,
                        stream_callback=self.callback(label),
                        start=False,
                    )
                )
            for stream in self.streams:
                stream.start_stream()
            self.event("status", "Recording locally. Check both audio levels.")
            check = monitor = 0
            while not self.stop.wait(0.1):
                t = self.elapsed()
                if t >= monitor:
                    self.monitor(time.monotonic())
                    monitor = t + 0.5
                    if any(not st.is_active() for st in self.streams):
                        raise RuntimeError("Stream inactive")
                if t - self.block_start >= 60:
                    self.flush(t)
                    check = t + 5
                elif t >= check:
                    if shutil.disk_usage(self.session).free < 128 * 1024**2:
                        raise OSError("Low disk space")
                    self.checkpoint()
                    check = t + 5
            self.flush(self.elapsed())
            metadata(
                marker,
                dict(
                    tracks=list(self.buffers),
                    state="closed",
                    gaps=sorted(self.gaps),
                    pauses=self.pauses,
                ),
            )
        except Exception as exc:
            self.failed = True
            self.stop.set()
            self.on_failure()
            self.event(
                "error",
                (
                    "Storage error. Free disk space and retry saved audio."
                    if isinstance(exc, OSError)
                    and len(self.streams) == len(self.devices)
                    else "Recording interrupted. Check devices and storage."
                )
                + " Review the session for gaps.",
            )
            try:
                self.flush(self.elapsed())
            except Exception:
                self.event(
                    "error",
                    "Unsaved audio remains in memory. Restore storage and click Stop & finish to retry, or explicitly discard the unsaved tail.",
                )
                self.save_failed = True
                while not self.retry_save.wait(0.25):
                    pass
                while not self.discard:
                    self.retry_save.clear()
                    try:
                        self.flush(self.elapsed())
                        break
                    except Exception:
                        self.event(
                            "error",
                            "Save still failed. Restore storage and click Stop & finish to retry.",
                        )
                        self.retry_save.wait()
        finally:
            for stream in self.streams:
                try:
                    stream.stop_stream()
                except Exception:
                    pass
                try:
                    stream.close()
                except Exception:
                    pass
            if audio:
                try:
                    audio.terminate()
                except Exception:
                    pass
            self.on_end(self.failed)
