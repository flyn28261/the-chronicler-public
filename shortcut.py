"""Optional Windows shell integration. Always launch the stable Start.bat."""
import os
from pathlib import Path
import subprocess

ICON = "TheChronicler.ico"
LINK = "The Chronicler.lnk"


def icon_path(home):
    """Older launchers only transfer signed Python and lock files during upgrades."""
    from chronicler_icon import icon_bytes

    path = home / ICON
    data = icon_bytes()
    try:
        with path.open("xb") as target:
            target.write(data)
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise OSError("Unexpected icon in the installation folder")
    return path


# Use fixed commands only. Pass paths as data, including spaces and apostrophes.
# WScript.Shell supports redirected desktops. File.Move never replaces another link.
_CREATE = r"""
$ErrorActionPreference = 'Stop'
$base = $env:CHRONICLER_LINK_BASE
$target = [IO.Path]::Combine($base, 'Start.bat')
$icon = [IO.Path]::Combine($base, 'TheChronicler.ico')
$dest = $base
if ($env:CHRONICLER_LINK_DESKTOP -eq '1') {
    $dest = [Environment]::GetFolderPath('DesktopDirectory')
}
if (-not [IO.Directory]::Exists($dest)) { throw 'Missing folder' }
$file = [IO.Path]::Combine($dest, 'The Chronicler.lnk')
if ([IO.File]::Exists($file)) { exit 10 }
$temp = [IO.Path]::Combine($dest, [Guid]::NewGuid().ToString() + '.lnk')
try {
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($temp)
    $link.TargetPath = $target
    $link.WorkingDirectory = $base
    $link.IconLocation = $icon + ',0'
    $link.Description = 'The Chronicler - RPG campaign journal'
    $link.Save()
    $saved = $shell.CreateShortcut($temp)
    if ($saved.TargetPath -ne $target -or $saved.WorkingDirectory -ne $base -or
        ($saved.IconLocation -replace ',\s*0$', '') -ne $icon) { throw 'Invalid shortcut' }
    [IO.File]::Move($temp, $file)
} finally {
    if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
}
"""


def create(home, *, desktop=False):
    """Return False if a shortcut already exists. Never change an existing one."""
    home = Path(home).resolve()
    if not desktop and (home / LINK).exists():
        return False
    start = home / "Start.bat"
    if start.is_symlink() or not start.is_file():
        raise FileNotFoundError(start)
    icon_path(home)
    system = Path(os.environ["SystemRoot"]) / "System32"
    powershell = system / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    env = {k: v for k, v in os.environ.items() if k.upper() != "OPENAI_API_KEY"}
    env.update(CHRONICLER_LINK_BASE=str(home), CHRONICLER_LINK_DESKTOP=str(int(desktop)))
    proc = subprocess.run(
        [str(powershell), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _CREATE],
        env=env, cwd=system, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=15,
    )
    if proc.returncode == 10:
        return False
    proc.check_returncode()
    return True
