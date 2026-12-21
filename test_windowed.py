"""Check the stable folder entry point without opening a user's journal."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from tools import windowed

ROOT = Path(__file__).resolve().parent


class Windowed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "RPG & Notes!"
        (self.home / "tools").mkdir(parents=True)
        for file in ("launcher.py", "Start.bat", "tools/windowed.py"):
            shutil.copyfile(ROOT / file, self.home / file)
        (self.home / "windows.lock").write_bytes(b"test")
        self.trial = "v0.5.10-0123456789ab"

    def test_batch_dispatch(self):
        bat = (self.home / "Start.bat").read_text().lower()
        self.assertIn('start "" ".venv\\scripts\\pythonw.exe" -i "tools\\windowed.py"', bat)
        self.assertNotIn("/wait", bat)
        self.assertLess(bat.index("fc /b windows.lock"), bat.index('start ""'))
        self.assertIn("setup.bat", bat)

    def test_child_has_no_console(self):
        with patch.object(subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True), \
                patch.object(subprocess, "run") as run:
            windowed.run_app(["python.exe", "app.py"], cwd=self.home, env={"X":"1"})
            self.assertEqual(run.call_args.kwargs["creationflags"], 0x08000000)
            for handle in ["stdin","stdout","stderr"]:
                self.assertEqual(run.call_args.kwargs[handle], subprocess.DEVNULL)
            self.assertEqual(run.call_args.kwargs["env"], {"X":"1"})

    def test_failure_shows_dialog(self):
        with patch.object(windowed, "BASE", self.home), patch.object(windowed, "notice") as notice, \
                patch.object(windowed, "run_app", side_effect=OSError("private detail")):
            self.assertEqual(windowed.main(), 1)
            notice.assert_called_once()
            self.assertNotIn("private detail", notice.call_args.args[0])

    def test_failed_trial_reopens_original(self):
        folder = self.home / ".updates" / self.trial
        folder.mkdir(parents=True)
        (folder / "app.py").touch()
        shutil.copyfile(self.home / "windows.lock", folder / "windows.lock")
        (self.home / ".next").write_text(self.trial)
        results = [subprocess.CompletedProcess([], n) for n in (75, 1, 0)]
        with patch.object(windowed, "BASE", self.home), patch.object(windowed, "notice") as notice, \
                patch.object(windowed, "run_app", side_effect=results) as run, patch("builtins.print"):
            self.assertEqual(windowed.main(), 0)
            self.assertEqual([c.kwargs["cwd"] for c in run.call_args_list], [self.home, folder, self.home])
            notice.assert_called_once()
            self.assertIn("previous version", notice.call_args.args[0])

    @unittest.skipIf(os.name == "nt", "Uses a POSIX symlink as a test interpreter")
    def test_real_isolated_start_and_restart(self):
        exe = self.home / ".venv/Scripts/python.exe"
        exe.parent.mkdir(parents=True)
        exe.symlink_to(sys.executable)
        folder = self.home / ".updates" / self.trial
        folder.mkdir(parents=True)
        shutil.copyfile(self.home / "windows.lock", folder / "windows.lock")
        (self.home / ".next").write_text(self.trial)
        (self.home / "app.py").write_text("raise SystemExit(75)")
        (folder / "app.py").write_text(
            "from pathlib import Path\nimport os\n"
            "home=Path(os.environ['CHRONICLER_HOME'])\n"
            "assert home == Path.cwd().parents[1]\n"
            "if os.environ['CHRONICLER_TRIAL']:\n"
            "    (home/'.active').write_text(os.environ['CHRONICLER_TRIAL'])\n"
            "with open('starts','a') as f: f.write('ok')\n")
        for _ in range(2):
            subprocess.run([sys.executable, "-I", str(self.home/"tools/windowed.py")],
                           cwd=self.home.parent, check=True, timeout=12)
        self.assertEqual((folder/"starts").read_text(), "okok")

    @unittest.skipUnless(os.name == "nt", "Runs Windows batch and checks the Windows console")
    def test_windows_batch_exits_while_app_remains_open(self):
        import venv
        venv.EnvBuilder(with_pip=False).create(self.home/".venv")
        (self.home/".venv/ready-046.flag").touch()
        shutil.copyfile(self.home/"windows.lock", self.home/".venv/installed.lock")
        (self.home/"app.py").write_text(
            "import ctypes,time\nfrom pathlib import Path\n"
            "Path('console').write_text(str(ctypes.windll.kernel32.GetConsoleWindow()))\n"
            "end=time.monotonic()+25\n"
            "while time.monotonic()<end and not Path('stop').exists(): time.sleep(.05)\n"
            "Path('done').touch()\n")
        try:
            subprocess.run([os.environ["COMSPEC"],"/d","/c","Start.bat"], cwd=self.home,
                           timeout=12, check=True, stdin=subprocess.DEVNULL)
            self.wait_for("console")
            self.assertEqual((self.home/"console").read_text(),"0")
            self.assertFalse((self.home/"done").exists())
        finally:
            (self.home/"stop").touch()
            if (self.home/"console").exists():
                self.wait_for("done")
                time.sleep(.3)

    def wait_for(self, name):
        end=time.monotonic()+10
        while not (self.home/name).is_file() and time.monotonic()<end:
            time.sleep(.05)
        self.assertTrue((self.home/name).is_file(), name)
