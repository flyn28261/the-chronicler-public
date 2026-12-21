"""Windows GUI entry point for the original install folder. Keep launcher.py in charge."""
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]


def notice(message):
    from ctypes import windll
    windll.user32.MessageBoxW(None, message, "The Chronicler", 0x30)


def run_app(args, *, cwd, env):
    # pythonw starts the supervisor without a console. Its child uses the exact
    # interpreter selected by launcher.py, including a staged update's own venv.
    return subprocess.run(
        args, cwd=cwd, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def main():
    # Python's isolated mode excludes the script folder from the import path.
    sys.path.insert(0, str(BASE))
    try:
        import launcher

        def run(args, *, cwd, env):
            result = run_app(args, cwd=cwd, env=env)
            trial = env.get("CHRONICLER_TRIAL")
            if trial and launcher.pointer(BASE, ".active") != trial:
                notice("The update could not start. The previous version will reopen.")
            return result

        status = launcher.launch(base=BASE, run=run)
    except Exception:
        status = 1
    finally:
        sys.path.pop(0)
    if status:
        notice("The Chronicler stopped unexpectedly. Run Setup.bat in the original "
               "installation folder, then try Start.bat again.")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
