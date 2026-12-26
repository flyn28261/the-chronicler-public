"""Offline regression suite. No installed models, real audio, secrets, or paid API."""
import hashlib
import io
import json
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import core
import local_ai as ai
from evidence import safe_error
from test_core import Fake


class Engines(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "RPG & Notes"
        self.root.mkdir()
        self.exe = self.root / "ollama.exe"
        self.cli = self.root / "whisper-cli.exe"
        self.exe.touch()
        self.cli.touch()
        self.speech = ai.Speech(self.root, self.cli)
        self.server = ai.Ollama()
        self.text = ai.Text(self.server, self.root, self.exe)
        self.model = ai.MODELS[0]
        self.weights = self.root / ai.SPEECH
        self.weights.write_bytes(b"weights")
        self.enterContext(patch.object(ai, "SHA", hashlib.sha256(b"weights").hexdigest()))

    def test_corrupt_weights_block_execution(self):
        self.weights.write_bytes(b"invalid")
        with self.assertRaises(ai.LocalError):
            self.speech.check()

    def test_missing_drive(self):
        with self.assertRaises(ai.LocalError):
            ai.require_folder(self.root / "missing")

    def test_reject_other_executables(self):
        with self.assertRaises(ai.LocalError):
            ai.validate_cli(self.exe, "whisper-cli.exe")

    def test_verified_download_and_reuse(self):
        self.weights.unlink()
        source = io.BytesIO(b"weights")
        source.geturl = lambda: "https://example.org/model"
        with patch.object(ai.urllib.request, "urlopen", return_value=source) as fetch, \
                patch.object(ai.shutil, "disk_usage", return_value=MagicMock(free=9*1024**3)):
            ai.download_speech(self.root, print)
            ai.download_speech(self.root, print)
            fetch.assert_called_once()
            self.assertEqual(self.weights.read_bytes(), b"weights")

    def test_invalid_download_never_published(self):
        self.weights.unlink()
        source = io.BytesIO(b"wrong")
        source.geturl = lambda: "https://example.org/model"
        with patch.object(ai.urllib.request, "urlopen", return_value=source), \
                patch.object(ai.shutil, "disk_usage", return_value=MagicMock(free=9*1024**3)):
            with self.assertRaises(ai.LocalError):
                ai.download_speech(self.root, print)
        self.assertFalse(self.weights.exists())

    @patch.object(ai, "own_process_tree", return_value=None)
    def test_isolated_server_and_cleanup(self, own):
        with patch.dict(os.environ, {"OPENAI_API_KEY":"private", "OLLAMA_HOST":"external", "HTTPS_PROXY":"private"}), \
                patch.object(ai.subprocess, "Popen") as start, patch.object(self.server, "request"):
            start.return_value.poll.return_value = None
            self.server.start(self.root, self.exe)
            self.server.start(self.root, self.exe)
            start.assert_called_once()
            own.assert_called_once_with(start.return_value)
            env = start.call_args.kwargs["env"]
            self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
            self.assertEqual(env["OLLAMA_MODELS"], str(self.root / "ollama"))
            self.assertTrue(env["OLLAMA_HOST"].startswith("127.0.0.1:"))
            self.assertNotIn("private", str(env))
            self.server.stop()
            start.return_value.terminate.assert_called_once()

    def test_no_redirect(self):
        self.server.process = MagicMock()
        self.server.process.poll.return_value = None
        self.server.port = 32768
        with patch.object(ai.http.client, "HTTPConnection") as conn:
            conn.return_value.getresponse.return_value.status = 307
            with self.assertRaises(ai.LocalError):
                self.server.request("chat", {"input":"sample"})
            conn.assert_called_once_with("127.0.0.1", 32768, timeout=600)
            conn.return_value.request.assert_called_once()

    def test_remote_model_blocked(self):
        with patch.object(self.server, "request", side_effect=[
                {"models":[{"name":self.model}]}, {"model_info":{"ok":1},"remote_host":"cloud"}]):
            with self.assertRaises(ai.LocalError):
                self.server.ready(self.model)
        with self.assertRaises(ai.LocalError):
            self.server.ready("qwen3:cloud")

    def test_missing_text_model_never_downloads(self):
        with patch.object(self.server, "request", return_value={"models":[]}) as request:
            with self.assertRaises(ai.LocalError):
                self.server.ready(self.model)
            request.assert_called_once_with("tags")

    def test_no_partial_generation(self):
        with patch.object(self.server, "start"), patch.object(self.server, "ready"), \
                patch.object(self.server, "request", return_value={"done":True,"done_reason":"length","message":{"content":"partial"}}):
            with self.assertRaises(ai.LocalError):
                self.text.create(model=self.model, instructions="test", input="hello", max_output_tokens=20)

    def test_no_silent_context_truncation(self):
        with patch.object(self.server, "start"), patch.object(self.server, "ready"), \
                patch.object(self.server, "request") as request:
            with self.assertRaises(ai.LocalError):
                self.text.create(model=self.model, instructions="test", input="æ"*18000, max_output_tokens=100)
            request.assert_not_called()

    def decode(self, cmd, **kwargs):
        self.assertEqual(cmd[0], str(self.cli))
        self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
        self.assertFalse(kwargs.get("shell"))
        Path(cmd[cmd.index("-of")+1]+".txt").write_text("The party found a silver key.", encoding="utf-8")

    def test_smoke_and_cpu_mode(self):
        self.speech.cpu = True
        with patch.object(ai.subprocess, "run", side_effect=self.decode) as decode, \
                patch.object(ai, "hardware", return_value="No GPU"), patch.object(self.text,"create"):
            ai.smoke_test(self.speech,self.text,self.model,lambda msg: None)
            self.assertIn("-ng",decode.call_args.args[0])

    def sample(self):
        p = core.create_campaign(self.root, "Practice", "Player", "Test")
        session = core.new_session(p)
        audio = session / "0000000s-output.wav"
        with wave.open(str(audio),"wb") as out:
            out.setparams((1,2,16000,0,"NONE","NONE"))
            out.writeframes(b"\\x00\\x12"*16000)
        return p, session

    def test_local_pipeline_and_cache(self):
        p, session = self.sample()
        local = ai.client("Local",self.speech,self.text)
        result = {"message":{"content":"Silver key [00:00]"}, "done":True,"done_reason":"stop"}
        with patch.object(ai.subprocess,"run",side_effect=self.decode) as decode, \
                patch.object(self.server,"start"), patch.object(self.server,"ready"), \
                patch.object(self.server,"request",return_value=result) as requests:
            for _ in range(2):
                core.process_block(local,ai.SPEECH,self.model,p,session,"0000000s")
            decode.assert_called_once()
            requests.assert_called_once()
            self.assertIn("Silver key", core.finalize(local,self.model,p,session))
            self.assertIn("Silver key", core.player_recap(local,self.model,session))
            self.assertIn("Silver key", core.ask(local,self.model,p,"What loot?"))
            self.assertTrue((session/"player-recap-DRAFT.md").exists())
            self.assertTrue(all(call.args[0]=="chat" for call in requests.call_args_list))

    def test_hybrid_uses_only_text_api(self):
        p, session = self.sample()
        fake = Fake()
        hybrid = ai.client("Hybrid",self.speech,fake.responses)
        with patch.object(ai.subprocess,"run",side_effect=self.decode):
            core.process_block(hybrid,ai.SPEECH,"text",p,session,"0000000s")
        self.assertEqual([kind for kind,_ in fake.calls],["text"])
        self.assertIn("silver key", fake.calls[0][1]["input"])

    def test_hybrid_speech_failure_no_upload(self):
        p, session = self.sample()
        fake = Fake()
        hybrid = ai.client("Hybrid",self.speech,fake.responses)
        with patch.object(ai.subprocess,"run",side_effect=OSError("private-detail")):
            with self.assertRaises(ai.LocalError) as err:
                core.process_block(hybrid,ai.SPEECH,"text",p,session,"0000000s")
            self.assertNotIn("private-detail",safe_error(err.exception))
        self.assertEqual(fake.calls,[])
        self.assertTrue(list(session.glob("*.wav")))
        self.assertFalse(list(session.glob("*.transcript.txt")))

    def test_local_long_session(self):
        fake = Fake()
        fake.mode = "Local"
        data = ["minute %s " % i + "A"*900 for i in range(240)]
        core.reduce_evidence(fake,self.model,data,"Summarize")
        payloads = [kw["input"] for _,kw in fake.calls]
        self.assertTrue(all(len(t)<12000 for t in payloads))
        for i in range(240):
            self.assertIn(f"minute {i} ", "\n".join(payloads))

    def test_real_loopback_and_streamed_pull(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        import threading
        calls = []
        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                size = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(size)) if size else None
                calls.append((self.path, body))
                responses = {
                    "/api/tags": [{"models": [{"name": "qwen3:8b"}]}],
                    "/api/show": [{"model_info": {"general.architecture": "qwen3"}}],
                    "/api/pull": [{"completed":5, "total":10}, {"status":"success"}],
                    "/api/chat": [{"done":True, "done_reason":"stop", "message":{"content":"A key."}}]
                }
                self.send_response(200)
                self.end_headers()
                for value in responses[self.path]:
                    self.wfile.write(json.dumps(value).encode() + b"\n")
            do_POST = do_GET

        with HTTPServer(("127.0.0.1", 0), Endpoint) as endpoint:
            self.server.port = endpoint.server_port
            self.server.process = MagicMock()
            self.server.process.poll.return_value = None
            thread = threading.Thread(target=endpoint.serve_forever, args=(.02,), daemon=True)
            thread.start()
            try:
                with patch.object(self.server, "start"), patch.dict(os.environ, {"HTTP_PROXY":"http://127.0.0.1:1"}):
                    progress = []
                    self.server.request("pull", {"model":self.model},progress=progress.append)
                    response = self.text.create(model=self.model, instructions="Brief", input="Loot?", max_output_tokens=20)
                    self.assertEqual(response.output_text, "A key.")
                    self.assertIn("50%",progress[0])
                    self.assertEqual([p for p,_ in calls],["/api/pull","/api/tags","/api/show","/api/chat"])
                    self.assertEqual(calls[-1][1]["messages"][1]["content"],"Loot?")
            finally:
                endpoint.shutdown()
                thread.join(2)

    def test_job_does_not_target_other_processes(self):
        proc = self.server.process = MagicMock()
        proc.poll.return_value = None
        close = self.server.close_job = MagicMock()
        self.server.stop()
        self.server.stop()
        close.assert_called_once()
        proc.terminate.assert_not_called()
        proc.wait.assert_called_once()

    def test_supervision_failure_stops_child(self):
        with patch.object(ai.subprocess, "Popen") as start, patch.object(ai, "own_process_tree", side_effect=OSError), patch.object(self.server, "request") as request:
            start.return_value.poll.return_value = None
            with self.assertRaises(ai.LocalError):
                self.server.start(self.root, self.exe)
            start.return_value.terminate.assert_called_once()
            request.assert_not_called()
            self.assertIsNone(self.server.process)

    @unittest.skipUnless(os.name == "nt", "Windows job object")
    def test_windows_runner_exits_with_server(self):
        import sys, subprocess
        with subprocess.Popen([sys.executable, "-c", "import subprocess,sys; input(); p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(12)']);print(p.pid,flush=True);p.wait()"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
            self.server.process = proc
            try:
                self.server.close_job = ai.own_process_tree(proc)
                proc.stdin.write("go\n")
                proc.stdin.flush()
                import _winapi
                child = _winapi.OpenProcess(0x100000, False, int(proc.stdout.readline()))
                try:
                    self.server.stop()
                    self.assertEqual(_winapi.WaitForSingleObject(child, 4000), 0)
                finally:
                    _winapi.CloseHandle(child)
            finally:
                self.server.stop()
