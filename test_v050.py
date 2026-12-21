import io
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
import core
import sound_check
from recap_review import messages, units
from test_core import Fake


class RecapTests(unittest.TestCase):
    def test_overlapping_names(self):
        with tempfile.TemporaryDirectory() as path:
            gm = core.create_campaign(Path(path),"North","GM","Test")
            party = core.create_campaign(Path(path),"South","Player","Test")
            for folder in [gm,party]:
                old = core.new_session(folder)
                core.write(old / "0000000s-output.transcript.txt","Sera knows SECRET OLD CLUE")
                core.write(folder / "library" / "old.txt","SECRET library")
            new = core.new_session(party)
            core.write(new / "0003720s-output.transcript.txt","Sera reached the gate")
            for name in ["summary.md","player-recap-edited.md","private.notes.md"]:
                core.write(new / name, "SECRET private")
            fake = Fake()
            core.player_recap(fake,"fixture",new)
            sent = fake.calls[-1][1]
            self.assertNotIn("SECRET",str(sent))
            self.assertIn("[01:02:00]",sent["input"])
            self.assertIn("Sera reached the gate",sent["input"])
            self.assertFalse(sent["store"])

    def test_discord_sections(self):
        section = "## News\n- **Sera**\n  - ||Found a key||\n" + "🗝"*500
        self.assertEqual(messages(section+"\n\n"+section),[section,section])

    def test_nested_lists(self):
        rows = ["- **Item**","  * *Detail*","  - ||secret||"] * 220
        chunks = messages("\n".join(rows))
        self.assertEqual("\n".join(chunks),"\n".join(rows))
        self.assertTrue(all(units(m)<=1900 for m in chunks))

    def test_spoiler_across_lines(self):
        protected = "||" + "S"*800 + "\n" + "D"*700 + "||"
        self.assertEqual(messages("x"*800+"\n"+protected),["x"*800,protected])

    def test_unsafe_copy(self):
        for s in ["","||unfinished","**bold","@here","@everyone","<@!123>","<@&345>","a"*1901,"🌕"*951]:
            with self.subTest(s=s[:12]), self.assertRaises(ValueError):
                messages(s)

    def test_edit_history(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"player-recap-edited.md"
            core.publish(p,"first")
            core.publish(p,"second")
            self.assertEqual(core.read(p),"second")
            self.assertEqual(core.read(next((p.parent/"versions").iterdir())),"first")


class SoundTests(unittest.TestCase):
    def test_muted_or_disconnected(self):
        self.assertIsNone(sound_check.clip(2,48000,[])[1])
        self.assertIsNone(sound_check.clip(1,16000,[bytes(1600)])[1])

    def test_stereo(self):
        clip=sound_check.clip(2,48000,[b'\x00\x00\x00\x10'*100])[1]
        with wave.open(io.BytesIO(clip)) as wav:
            self.assertEqual((wav.getnchannels(),wav.getframerate(),wav.getnframes()),(1,48000,100))

    def test_disconnect_closes_other_track(self):
        device=dict(index=1,name="A",maxInputChannels=1,defaultSampleRate=16000)
        api=MagicMock()
        api.get_device_info_by_index.side_effect=[device, OSError()]
        module=SimpleNamespace(PyAudio=lambda:api,paInt16=8)
        with patch.dict(sys.modules,{"pyaudiowpatch":module}), self.assertRaises(OSError):
            sound_check.sample([("output",device),("mic",device)],0)
        api.open.return_value.close.assert_called_once()
        api.terminate.assert_called_once()

    def test_device_restore(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            sound_check.remember(p,[("output",{"name":"Headset","index":123})])
            devices={"7":{"name":"Headset"},"2":{"name":"Headset"}}
            self.assertEqual(sound_check.restore(p,devices,["7"],[]),("7","None"))
            self.assertEqual(sound_check.restore(p,devices,["2","7"],[]),("","None"))
            self.assertEqual(sound_check.restore(p,devices,[],[]),("","None"))

    def test_space(self):
        self.assertIn("0.0 h",sound_check.space(0,2))
        self.assertIn("4.0 h",sound_check.space(4*3600*64000+256*1024**2,2))

class Estimates(unittest.TestCase):
    def test_zero_cached_audio(self):
        self.assertEqual(core.estimate(0,"",1,"0.1"),0.1)
        self.assertEqual(core.estimate(120,"0.01",6,"0.1"),1.8)

    def test_invalid(self):
        for rate in ("-1","Infinity","NaN","unknown"):
            self.assertRaises(ValueError,core.estimate,1,rate,1,"1")


class ConsentTests(unittest.TestCase):
    def test_paid_recap(self):
        with patch.dict(sys.modules,{"openai":SimpleNamespace(OpenAI=object),
                                     "pyaudiowpatch":SimpleNamespace()}):
            import app
        with tempfile.TemporaryDirectory() as tmp:
            p = core.create_campaign(Path(tmp),"Test","Player","test")
            session = core.new_session(p)
            audio = session / "0000000s-mic.wav"
            with wave.open(str(audio),"wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(b"\x00\x12"*16000)
            ui = MagicMock()
            ui.session.return_value=session
            ui.campaign.return_value=p
            fake=Fake()
            ui.credentials.return_value=(fake,"audio","text")
            ui.audio_rate.get.return_value=ui.note_rate.get.return_value=""
            ui.launch.side_effect=lambda f:f()
            with patch.object(app.messagebox,"askyesno",return_value=True),patch.object(app.messagebox,"askokcancel") as confirm:
                confirm.return_value=False
                app.App.recap(ui)
                self.assertEqual(fake.calls,[])
                confirm.return_value=True
                app.App.recap(ui)
                self.assertEqual([k for k,_ in fake.calls],["audio","text"])
                self.assertTrue((session/"player-recap-DRAFT.md").exists())
                self.assertFalse((session/"summary.md").exists())
                app.App.recap(ui)
                self.assertEqual([k for k,_ in fake.calls],["audio","text","text"])


class ReviewWindow(unittest.TestCase):
    def test_editor_review_gate(self):
        import tkinter as tk
        from tkinter import ttk
        import recap_review
        root = tk.Tk()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            core.write(folder/"player-recap-DRAFT.md","- **Arrived**")
            recap_review.review(root,folder,dict(bg="#101419",paper="#222a32",ink="white",
                                    panel="#191f26",gold="gold",muted="grey",green="green"))
            root.update()
            win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
            tabs=next(w for w in win.winfo_children() if isinstance(w,ttk.Notebook))
            def walk(widget):
                yield widget
                for child in widget.winfo_children():
                    yield from walk(child)
            buttons={w.cget("text"):w for w in walk(win) if isinstance(w,(ttk.Button,ttk.Checkbutton))}
            editor=next(w for w in walk(win) if isinstance(w,tk.Text))
            win.geometry("700x400")
            root.update()
            for name in ("Copy all", "Previous", "Next", "Copy for Discord", "Reviewed this part"):
                self.assertTrue(buttons[name].winfo_ismapped(), name)
            editor.insert("end"," safely")
            buttons["Save edits"].invoke()
            self.assertEqual(core.read(folder/"player-recap-edited.md"),"- **Arrived** safely")
            tabs.select(1)
            root.update()
            tabs.select(2)
            root.update()
            with patch.object(win,"clipboard_clear"), patch.object(win,"clipboard_append") as copied:
                buttons["Copy for Discord"].invoke()
                copied.assert_not_called()
                buttons["Reviewed this part"].invoke()
                buttons["Copy for Discord"].invoke()
                copied.assert_called_once_with("- **Arrived** safely")
                buttons["Copy for Discord"].invoke()
                self.assertEqual(copied.call_count,1)
                tabs.select(0)
                root.update()
                editor.insert("end", "\n" + "Line of text\n"*170)
                tabs.select(2)
                root.update()
                copied.reset_mock()
                buttons["Reviewed this part"].invoke()
                buttons["Copy all"].invoke()
                copied.assert_not_called()
                buttons["Next"].invoke()
                buttons["Reviewed this part"].invoke()
                buttons["Copy all"].invoke()
                self.assertEqual(copied.call_count,1)


class PollLifecycle(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        with patch.dict(sys.modules, {"openai": SimpleNamespace(OpenAI=object),
                                      "pyaudiowpatch": SimpleNamespace()}):
            import app
        ui = self.ui = app.App.__new__(app.App)
        ui.root = tk.Tcl()
        ui._poll_closed = ui.restart_requested = False
        ui._poll_id = None
        ui.drain = MagicMock()
        self.addCleanup(ui._stop_poll)

    def test_destroy_cancels_pending_timer(self):
        ui = self.ui
        ui.poll()
        token = ui._poll_id
        ui._stop_poll(SimpleNamespace(widget=object()))
        self.assertIn(token, ui.root.tk.call("after", "info"))
        ui._stop_poll(SimpleNamespace(widget=ui.root))
        self.assertNotIn(token, ui.root.tk.call("after", "info"))
        ui.poll()
        ui.drain.assert_called_once()
        self.assertIsNone(ui._poll_id)

    def test_close_during_drain(self):
        ui = self.ui
        ui.drain.side_effect = ui._stop_poll
        ui.poll()
        self.assertIsNone(ui._poll_id)
