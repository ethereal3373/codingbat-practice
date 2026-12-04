"""
launch.pyw - opens the practice app as a desktop app (its own window).

The desktop shortcut runs this file with pythonw.exe ("w" = no black console window).
You can also double-click it.

What it does:
  1. Starts the app's web server (app.py) in the background.
  2. Opens a browser in "app mode": its own window, with no tabs or address bar.
     It uses Edge if installed, otherwise Chrome or Brave.
  3. When you close that window, it stops the server. Nothing keeps running.

If no suitable browser is found, the app opens in your normal browser, and a
small message box lets you stop it.
"""

import ctypes
import os
import shutil
import subprocess
import sys
import threading
import traceback
import webbrowser
import winreg
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import app   # noqa: E402  (the app's own server code)

ADDRESS = f"http://{app.HOST}:{app.PORT}"
# The app window gets its own small browser profile (keeps window size, theme...).
APP_DATA = Path(os.environ.get("LOCALAPPDATA", HERE)) / "PythonPractice"
LOG_FILE = APP_DATA / "launcher-error.log"


def message_box(text, title="Python Practice"):
    """Show a small Windows message box (there is no console to print to)."""
    ctypes.windll.user32.MessageBoxW(None, text, title, 0x40)   # 0x40 = info icon


def find_browser():
    """Return the path of Edge, Chrome or Brave (they all have an "app mode")."""
    names = ["msedge.exe", "chrome.exe", "brave.exe"]
    # 1. Windows remembers where programs are installed ("App Paths").
    for name in names:
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                key = winreg.OpenKey(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}")
                path = winreg.QueryValue(key, None)
                if path and Path(path.strip('"')).exists():
                    return path.strip('"')
            except OSError:
                pass
    # 2. The usual install folders.
    folders = [os.environ.get(v, "") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    places = [r"Microsoft\Edge\Application\msedge.exe",
              r"Google\Chrome\Application\chrome.exe",
              r"BraveSoftware\Brave-Browser\Application\brave.exe"]
    for place in places:
        for folder in folders:
            path = Path(folder) / place
            if folder and path.exists():
                return str(path)
    # 3. Anything on the PATH.
    for name in names:
        if shutil.which(name):
            return shutil.which(name)
    return None


def open_window(browser):
    """Open the app window and return the browser process."""
    return subprocess.Popen([
        browser,
        f"--app={ADDRESS}",
        f"--user-data-dir={APP_DATA / 'window'}",
        "--window-size=1280,860",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate",    # no "translate this page?" popup
    ])


def main():
    APP_DATA.mkdir(parents=True, exist_ok=True)
    browser = find_browser()

    try:
        server = app.create_server()
    except OSError:
        # The port is busy: the app is already open. Just open another window.
        if browser:
            open_window(browser)
        else:
            webbrowser.open(ADDRESS)
        return

    threading.Thread(target=server.serve_forever, daemon=True).start()

    if browser:
        window = open_window(browser)
        window.wait()            # wait here until you close the app window
    else:
        webbrowser.open(ADDRESS)
        message_box("Python Practice is open in your browser.\n\nClick OK to stop the app.")

    server.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        APP_DATA.mkdir(parents=True, exist_ok=True)
        LOG_FILE.write_text(traceback.format_exc(), encoding="utf-8")
        message_box(f"Python Practice could not start.\n\nDetails were saved in:\n{LOG_FILE}")
