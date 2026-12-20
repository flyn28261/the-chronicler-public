"""Local playback check. Audio lives in memory and never enters a campaign."""
import io
import wave
import time
import json
from contextlib import ExitStack
import numpy as np
from evidence import write


def remember(folder, devices):
    write(folder / "audio-devices.json", json.dumps({k:d["name"] for k,d in devices}))


def restore(folder, devices, outputs, inputs):
    path = folder / "audio-devices.json"
    if not path.exists():
        return None
    try:
        prefs = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(prefs, dict) or not prefs.get("output"):
            raise ValueError
    except (ValueError, OSError):
        return "", ""
    def match(label, names):
        matches = [n for n in names if devices[n]["name"] == prefs.get(label)]
        return matches[0] if len(matches)==1 else ""
    return match("output", outputs), match("mic", inputs) if "mic" in prefs else "None"


def space(free, tracks):
    hours = max(0, free - 256*1024**2) / (32000 * 3600 * tracks)
    return f"{free/1024**3:.1f} GiB free • ~{hours:.1f} h of raw audio after reserve • {tracks} track(s)"


def sample(devices, duration=5):
    import pyaudiowpatch as pa
    data = {}
    with ExitStack() as cleanup:
        audio = pa.PyAudio()
        cleanup.callback(audio.terminate)
        for label, device in devices:
            fresh = audio.get_device_info_by_index(int(device["index"]))
            if any(device.get(k)!=fresh.get(k) for k in ("name","hostApi","isLoopbackDevice")):
                raise ValueError("Device changed")
            channels, rate = int(fresh["maxInputChannels"]), int(fresh["defaultSampleRate"])
            chunks = []
            data[label] = channels, rate, chunks
            def collect(buf, count, timing, flags, dest=chunks):
                if buf:
                    dest.append(buf)
                return None, pa.paContinue
            stream = audio.open(format=pa.paInt16, channels=channels, rate=rate, input=True,
                                input_device_index=int(fresh["index"]), frames_per_buffer=1024,
                                stream_callback=collect)
            cleanup.callback(stream.close)
        time.sleep(duration)
    return {label: clip(*values) for label,values in data.items()}


def clip(channels, rate, chunks):
    if not chunks:
        return "No signal received", None
    frames = np.frombuffer(b"".join(chunks),dtype="<i2").reshape(-1,channels).astype("float32")
    if not frames.size or np.abs(frames).max() < 70:
        return "Silent or too quiet", None
    # Keep the channel with the strongest signal for multichannel headsets.
    mono = frames[:,np.argmax(np.abs(frames).max(axis=0))]
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(mono.astype("<i2").tobytes())
    return "Signal detected", out.getvalue()
