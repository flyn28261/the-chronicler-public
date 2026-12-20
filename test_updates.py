"""Offline update channel, installation, restart and UI checks."""
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch,Mock,MagicMock
from urllib.error import HTTPError
import build_feed
import launcher
import release_trust
from tools.sign_release import sign
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import updater


class Updates(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.feed=json.loads((updater.HERE/"update.json").read_text(encoding="utf-8"))
        self.data={name:(updater.HERE/name).read_bytes() for name in self.feed["files"]}
        for name,data in self.data.items():
            f=self.base/name
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(data)

    def newer(self):
        self.feed["version"]="0.5.10"
        self.data["updater.py"]=self.data["updater.py"].replace(updater.VERSION.encode(),b"0.5.10")
        self.feed["files"]["updater.py"]=updater.digest(self.data["updater.py"])
        proof=sign(self.base,Ed25519PrivateKey.generate(),self.feed)
        self.feed["_proof"]=json.loads(proof.read_text())

    def test_installation_info(self):
        self.assertIn("Original installation", updater.installation_status(self.base,self.base))
        here=self.base/"new"
        self.assertIn("Desktop update",updater.installation_status(self.base,here))
        (self.base/"update.json").write_text(json.dumps({"version":"0.4.6"}))
        self.assertIn("Updated from v0.4.6",updater.installation_status(self.base,here))
        prior="v0.4.5-aaaaaaaaaaaa"
        old=self.base/".updates"/prior
        old.mkdir(parents=True)
        (old/"app.py").touch()
        launcher.save(self.base,".previous",prior)
        (old/"update.json").write_text(json.dumps({"version":"0.4.5"}))
        self.assertIn("Updated from v0.4.5",updater.installation_status(self.base,here))
        for bad in ("..","invalid", "v1.0.0-bbbbbbbbbbbb"):
            launcher.save(self.base,".previous",bad)
            self.assertIn("Desktop update",updater.installation_status(self.base,here))

    def test_feed_matches_packaged_files(self):
        self.assertEqual(build_feed.build(updater.HERE,self.feed["notes"]),self.feed)

    def test_check(self):
        with patch.object(updater,"fetch",side_effect=lambda *_:json.dumps(self.feed).encode()):
            self.assertIsNone(updater.check("fixture"))
            self.feed["version"]="0.4.3"
            self.assertIsNone(updater.check("fixture"))
            self.newer()
            with patch.object(updater,"HOME",self.base),patch.object(updater,"fetch",side_effect=lambda name,_: json.dumps(self.feed["_proof"] if name=="release-public.json" else self.feed).encode()):
                self.assertEqual(updater.check("fixture")["version"],"0.5.10")

    def test_downgrade_blocked(self):
        self.feed["version"]="0.4.4"
        with self.assertRaises(updater.UpdateError):
            updater.install(self.feed,"fixture",print,self.base,self.base)

    def test_bad_manifest(self):
        for name in ("../evil.py","foo/evil.py","CON.py","nul.py","C:/bad","app.py:bad",".active"):
            with self.subTest(name=name),self.assertRaises(updater.UpdateError):
                updater.validate({**self.feed,"files":{**self.feed["files"],name:"a"*64}})
        with self.assertRaises(updater.UpdateError):updater.version("0.4.5rc")

    def test_no_redirect_or_credentials_leak(self):
        opener=MagicMock()
        opener.open.side_effect=HTTPError("",401,"",{},None)
        with patch.object(updater,"build_opener",return_value=opener):
            with self.assertRaises(updater.AccessError):updater.fetch("update.json","dummy")
            req=opener.open.call_args.args[0]
            self.assertEqual(req.full_url,"https://api.github.com/repos/flyn28261/the-chronicler-public/contents/update.json?ref=main")
            self.assertNotIn("Authorization",req.headers)
            self.assertEqual(req.get_header("Authorization"),"Bearer dummy")
        with self.assertRaises(updater.UpdateError):updater.NoRedirect().redirect_request()

    def test_bad_download_leaves_current_untouched(self):
        self.newer()
        with patch.object(updater,"fetch",return_value=b"wrong"),self.assertRaises(updater.UpdateError):
            updater.install(self.feed,"stub",lambda _:None,self.base,self.base)
        self.assertFalse((self.base/".next").exists())
        self.assertFalse(list((self.base/".updates").iterdir()))

    def test_dependency_failure(self):
        self.newer()
        with patch.object(updater,"fetch",side_effect=lambda path,_:self.data[path]),patch.object(updater,"prepare_runtime",side_effect=RuntimeError),self.assertRaises(RuntimeError):
            updater.install(self.feed,"stub",lambda _:None,self.base,self.base)
        self.assertFalse((self.base/".active").exists())
        self.assertFalse((self.base/".next").exists())

    def stage(self):
        self.newer()
        with patch.object(updater,"fetch",side_effect=lambda path,_:self.data[path]) as download,patch.object(updater,"prepare_runtime"):
            folder=updater.install(self.feed,"fixture",lambda _:None,self.base,self.base)
            download.assert_called_once_with("updater.py","fixture")
        self.assertNotEqual((folder/"updater.py").read_bytes(),(self.base/"updater.py").read_bytes())
        self.assertFalse((self.base/".active").exists())
        return folder

    def test_restart_and_persistence(self):
        folder=self.stage()
        launches=[]
        def run(args,cwd,env):
            launches.append(cwd)
            if len(launches)==1:return types.SimpleNamespace(returncode=75)
            with patch.dict(os.environ,env),patch.object(updater,"HOME",self.base),patch.object(updater,"HERE",cwd):
                updater.confirm_start()
            return types.SimpleNamespace(returncode=0)
        self.assertEqual(launcher.launch(self.base,run),0)
        self.assertEqual(launcher.launch(self.base,run),0)
        self.assertEqual(launches,[self.base,folder,folder])

    def test_failed_start_reopens_current(self):
        folder=self.stage()
        calls=[]
        def run(args,cwd,env):
            calls.append(cwd)
            return types.SimpleNamespace(returncode=[75,1,0][len(calls)-1])
        with patch("builtins.print") as notice:
            self.assertEqual(launcher.launch(self.base,run),0)
            notice.assert_called_once_with("The update could not start. Reopening the previous version.")
        self.assertEqual(calls,[self.base,folder,self.base])
        self.assertFalse((self.base/".active").exists())

    def test_ui_and_recording_guard(self):
        import tkinter as tk
        with patch.dict(sys.modules,{"pyaudiowpatch":types.SimpleNamespace(),"openai":types.SimpleNamespace(OpenAI=object)}):
            import app
            with patch.object(app,"ROOT",self.base/"campaigns"),patch.object(app.App,"refresh_devices",lambda _:None),patch.object(updater,"HOME",self.base):
                root=tk.Tk()
                try:
                    ui=app.App(root)
                    self.assertFalse(ui.check_on_launch.get())
                    ui.auto_check.invoke()
                    self.assertTrue((self.base/".check-updates").is_file())
                    ui.capture=object()
                    ui.check_updates()
                    self.assertFalse(ui.update_running)
                    ui.capture=None
                    ui.update_event("update_result",(False,None,None))
                    self.assertIn("Up to date",ui.update_status.get())
                    self.newer()
                    with patch.object(app.messagebox,"askyesno",return_value=False) as ask:
                        ui.update_event("update_result",(False,self.feed,"fixture"))
                        ask.assert_called_once()
                    self.assertFalse(ui.restart_requested)
                    self.assertFalse(ui.busy)
                    ui.bridge.close()
                finally:root.destroy()

    @unittest.skipIf(os.name=="nt","Uses a temporary POSIX interpreter symlink for the Windows layout")
    def test_real_child_restart(self):
        # Isolated synthetic desktop processes exercise the launcher exit code and pointer.
        new=self.stage()
        interpreter=self.base/".venv"/"Scripts"/"python.exe"
        interpreter.parent.mkdir(parents=True)
        interpreter.symlink_to(sys.executable)
        (self.base/"app.py").write_text("raise SystemExit(75)")
        (new/"app.py").write_text("import updater\nfrom pathlib import Path\nupdater.confirm_start()\nwith Path('started').open('a') as f:f.write('ok')\n")
        self.assertEqual(launcher.launch(self.base),0)
        self.assertEqual(launcher.launch(self.base),0)
        self.assertEqual((new/"started").read_text(),"okok")

    def test_public_uses_no_token(self):
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=json.dumps(self.feed).encode()
        with patch.object(updater,"build_opener",return_value=opener),patch.object(updater,"credentials",side_effect=AssertionError):
            self.assertEqual(updater.discover(),(None,None))
            self.assertFalse(opener.open.call_args.args[0].has_header("Authorization"))

    def test_private_fallback(self):
        with patch.object(updater,"check",side_effect=[updater.AccessError(),None]),patch.object(updater,"credentials",return_value="stub"):
            self.assertEqual(updater.discover(),(None,"stub"))

    def test_modified_feed_blocked_before_download(self):
        self.newer()
        self.feed['notes']='Different release'
        with patch.object(updater,'fetch',side_effect=AssertionError),self.assertRaises(release_trust.UntrustedRelease):
            updater.install(self.feed,None,print,self.base,self.base)

    def test_wrong_publisher_rejected(self):
        self.newer()
        (self.base/'publisher.pub').unlink()
        sign(self.base,Ed25519PrivateKey.generate(),self.feed)
        with self.assertRaises(release_trust.UntrustedRelease):
            release_trust.verify(self.feed,self.feed['_proof'],self.base)

    def test_unsigned_blocked(self):
        self.newer()
        self.feed.pop('_proof')
        with self.assertRaises(release_trust.UntrustedRelease):
            updater.install(self.feed,None,print,self.base,self.base)
