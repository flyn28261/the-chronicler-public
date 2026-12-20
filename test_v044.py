"""Offline regression checks. No API client or real microphone."""

import json, sys, tempfile, types, unittest, wave
from pathlib import Path
from unittest.mock import patch
import core, structured_data, foundry_bridge as fb, evidence
from test_core import Fake
import numpy

with patch.dict(sys.modules, {"pyaudiowpatch": types.SimpleNamespace(paContinue=0)}):
    import recording


class Reliability(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p = core.create_campaign(Path(temp.name), "Test", "Player", "Test")
        self.s = core.new_session(self.p)
        self.fake = Fake()
        self.b = fb.Bridge(port=0)
        self.addCleanup(self.b.close)
        self.auth = "Bearer " + self.b.start(self.s)

    def put(self, x):
        return self.b.accept(self.auth, {"snapshots": [x]})

    def audio(self):
        c = recording.Capture(
            [("mic", {}), ("output", {})],
            self.s,
            lambda *a: None,
            lambda *a: None,
            lambda *a: None,
        )
        for track in c.buffers:
            c.formats[track] = (1, 16000)
            c.callback(track)(b"\x01\x02" * 160, 160, None, 0)
        return c

    def test_second_track_failure(self):
        c = self.audio()
        original = recording.atomic

        def save(p, data):
            if p.name.endswith("output.pcm"):
                raise OSError()
            original(p, data)

        with patch.object(recording, "atomic", save), self.assertRaises(OSError):
            c.flush(1)
        self.assertTrue(all(c.buffers.values()))
        c.flush(1)
        self.assertEqual(len(list(self.s.glob("*.wav"))), 2)
        for f in self.s.glob("*.wav"):
            with wave.open(str(f)) as w:
                self.assertEqual(w.getnframes(), 160)

    def test_checkpoint_recovery(self):
        c = self.audio()
        c.checkpoint()
        recording.recover(self.s)
        recording.recover(self.s)
        self.assertEqual(len(list(self.s.glob("*.wav"))), 2)
        self.assertFalse(evidence.gaps(self.s, False))

    def test_paused_audio_and_overflow(self):
        c = self.audio()
        cb = c.callback("mic")
        c.set_pause(True)
        cb(b"ab", 1, None, 0)
        c.set_pause(False)
        self.assertEqual(len(c.buffers["mic"]), 1)
        cb(b"ab", 1, None, 1)
        c.monitor(recording.time.monotonic())
        self.assertIn("mic", c.gaps)
        c.flush(61.2)
        i = json.loads(next(self.s.glob("*.block.json")).read_text())
        self.assertEqual(i["end"], 61.2)
        self.assertEqual(len(i["pauses"]), 1)

    def test_write_failure_retry(self):
        for kind in ["combat", "chat", "character"]:
            x = dict(
                kind=kind,
                message_id="event",
                text="A",
                fragments=[dict(key="a", text="A")],
            )
            with patch.object(fb.os, "fsync", side_effect=OSError()):
                self.assertEqual(self.put(x), 507)
            self.assertEqual(self.put(x), 200)
            self.put(x)
        self.assertEqual(len(fb.records(self.s)), 3)

    def test_resource_change(self):
        x = dict(
            kind="character",
            actor="A",
            text="health",
            fragments=[
                dict(key="app-actor-resource:0/" + str(i), text=v)
                for i, v in enumerate(["Health", "10", "/", "20"])
            ],
        )
        self.put(x)
        for index, v in [(1, "7"), (3, "21"), (1, "0")]:
            x["fragments"][index]["text"] = v
            self.put(x)
        self.assertEqual(
            structured_data.collect(fb.records(self.s))[0][0]["value"], "0/21"
        )

    def test_incomplete_draft(self):
        (self.s / "0000060s-output.wav").touch()
        core.write(self.s / "0000000s-output.transcript.txt", "A")
        with self.assertRaises(ValueError):
            core.player_recap(self.fake, "m", self.s)
        self.assertFalse(self.fake.calls)
        self.assertIn(
            "PARTIAL", core.player_recap(self.fake, "m", self.s, partial=True)
        )

    def test_session_boundary(self):
        self.put(dict(kind="chat", text="OLD", message_id="a"))
        self.put(
            dict(
                kind="chat",
                text="CURRENT",
                message_id="b",
                event_time=self.b.started_wall.isoformat(),
            )
        )
        core.write(self.s / "summary.md", "CURRENT PREVIOUS")
        core.player_recap(self.fake, "m", self.s, True)
        core.finalize(self.fake, "m", self.p, self.s)
        for _, call in self.fake.calls:
            self.assertNotIn("OLD", call["input"])
            self.assertNotIn("PREVIOUS", call["input"])
            self.assertIn("CURRENT", call["input"])

    def test_transcript_correction(self):
        (self.s / "0000000s-output.wav").touch()
        for text in ("old", "corrected"):
            core.write(self.s / "0000000s-output.transcript.txt", text)
            core.process_block(self.fake, "a", "m", self.p, self.s, "0000000s")
        self.assertEqual(len(self.fake.calls), 2)
        self.assertIn("corrected", self.fake.calls[-1][1]["input"])

    def test_incomplete_response(self):
        with self.assertRaises(ValueError):
            evidence.complete(
                types.SimpleNamespace(status="incomplete", output_text="cut")
            )
        self.assertNotIn("marker", evidence.safe_error(RuntimeError("marker")))

    def test_log_ranges_and_damage(self):
        f = self.s / "foundry.jsonl"
        f.write_text("invalid\n")
        self.put(dict(kind="combat", text="Round 1"))
        self.assertEqual(len(fb.records(self.s, 0, 60)), 1)
        self.assertIn(f, fb.damaged)
        self.assertFalse(fb.records(self.s, 60, 120))

    def test_private_opt_out(self):
        self.put(dict(kind="biography", text="PERSONAL"))
        core.write(self.s / "0000000s-output.transcript.txt", "Here")
        core.finalize(self.fake, "m", self.p, self.s, set())
        self.assertNotIn("PERSONAL", self.fake.calls[-1][1]["input"])

    def test_four_hours_synthetic(self):
        f = self.s / "foundry.jsonl"
        with f.open("w") as out:
            for t in range(0, 14400, 4):
                out.write(
                    json.dumps(
                        dict(kind="combat", seconds=t, text=str(t), captured="fixture")
                    )
                    + "\n"
                )
        self.assertEqual(
            [len(fb.records(self.s, t, t + 60)) for t in range(0, 14400, 60)],
            [15] * 240,
        )

    def test_versioned_edits(self):
        f = self.s / "summary.md"
        core.write(f, "my edit")
        evidence.publish(f, "new")
        self.assertEqual(next((self.s / "versions").iterdir()).read_text(), "my edit")

    def test_capture_worker_roundtrip(self):
        class Stream:
            def __init__(self, callback):
                self.callback = callback

            def start_stream(self):
                self.callback(b"\x01\x01" * 8000, 4000, None, 0)
                recorder.stop.set()

            def stop_stream(self):
                pass

            def close(self):
                pass

        device = dict(
            name="stereo",
            index=0,
            hostApi=1,
            maxInputChannels=2,
            defaultSampleRate=32000,
            isLoopbackDevice=True,
        )
        mock = types.SimpleNamespace(
            get_device_info_by_index=lambda i: device,
            open=lambda **kw: Stream(kw["stream_callback"]),
            terminate=lambda: None,
        )
        results = []
        recorder = recording.Capture(
            [("output", device)],
            self.s,
            lambda *a: None,
            results.append,
            results.append,
        )
        with patch.object(
            recording,
            "pa",
            types.SimpleNamespace(PyAudio=lambda: mock, paInt16=8, paContinue=0),
        ):
            recorder.run()
        self.assertEqual(results, ["0000000s", False])
        with wave.open(str(next(self.s.glob("*.wav")))) as w:
            self.assertEqual((w.getnframes(), w.getframerate()), (2000, 16000))
        self.assertFalse(evidence.gaps(self.s, False))

    def test_dashboard_history_separation(self):
        rows = [
            dict(
                kind="attributes",
                actor="Hero",
                session_id="1",
                fragments=[
                    dict(key="app-actor-resource:0/" + str(i), text=v)
                    for i, v in enumerate(["Health", "10", "/", "20"])
                ],
            ),
            dict(
                kind="attributes",
                actor="Hero",
                session_id="2",
                fragments=[dict(key="app-actor-resource:0/1", text="5")],
            ),
        ]
        self.assertNotIn("5/20", structured_data.context_text(rows))
