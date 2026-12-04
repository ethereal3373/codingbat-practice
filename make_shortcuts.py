"""
make_shortcuts.py - puts a "Python Practice" shortcut on your Desktop
and in the Start menu (so you can also search for it).

Run it once with:   python make_shortcuts.py
Run it again if you move the project folder.

Each shortcut starts launch.pyw with pythonw.exe (no console window)
and uses static/icon.ico as its icon.
To remove the app, just delete the two shortcuts.
"""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent.resolve()
NAME = "Python Practice"

# pythonw.exe sits next to python.exe and runs without a black console window.
pythonw = Path(sys.executable).with_name("pythonw.exe")
if not pythonw.exists():
    sys.exit(f"Could not find {pythonw}")

# PowerShell can create Windows shortcuts (.lnk files). The paths are passed as
# environment variables, so spaces or special characters can't break the command.
POWERSHELL = r"""
$shell = New-Object -ComObject WScript.Shell
foreach ($folder in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
    $path = Join-Path $folder ($env:PP_NAME + '.lnk')
    $link = $shell.CreateShortcut($path)
    $link.TargetPath = $env:PP_TARGET
    $link.Arguments = '"' + $env:PP_SCRIPT + '"'
    $link.WorkingDirectory = $env:PP_FOLDER
    $link.IconLocation = $env:PP_ICON + ',0'
    $link.Description = 'Practice Python exercises'
    $link.Save()
    Write-Output ('Created ' + $path)
}
"""

environment = dict(os.environ,
                   PP_NAME=NAME,
                   PP_TARGET=str(pythonw),
                   PP_SCRIPT=str(HERE / "launch.pyw"),
                   PP_FOLDER=str(HERE),
                   PP_ICON=str(HERE / "static" / "icon.ico"))

subprocess.run(["powershell", "-NoProfile", "-Command", POWERSHELL], env=environment, check=True)
