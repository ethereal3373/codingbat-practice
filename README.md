# CodingBat Practice

A small, offline practice app for the Python exercises from
[CodingBat](https://codingbat.com/python), for personal use.

The exercises (sections, order, names, problem statements, signatures and examples)
belong to CodingBat (Nick Parlante). They are saved locally once with `fetch.py`,
so the app never needs the site again.

## Start the app

Double-click **Python Practice** on your Desktop, or search for it in the Start menu.
It opens in its own window. Closing the window stops the app.

(The window is Chrome or Edge in "app mode": no tabs, no address bar.)

To create the shortcuts (once, or again after moving the folder):

```powershell
cd C:\Users\geral\OneDrive\Desktop\projects\codingbat-practice
python make_shortcuts.py
```

Without shortcuts, from a terminal: `python app.py` opens it in a normal browser tab
at http://127.0.0.1:8765 (stop it with Ctrl+C).

No packages to install: everything uses Python's standard library.

## Files

| File | What it does |
|---|---|
| `launch.pyw` | Opens the app in its own window (what the shortcut runs) |
| `make_shortcuts.py` | Creates the Desktop and Start menu shortcuts |
| `make_icon.py` | Draws the app icon, `static/icon.ico` |
| `app.py` | The local web server |
| `runner.py` | Runs your code against the tests, in a separate process with a time limit |
| `fetch.py` | Downloads the exercises from CodingBat once, into `data/exercises.json` |
| `check.py` | Checks that every solution passes every test, and that hints don't spoil |
| `static/` | The web page (HTML, CSS, JavaScript) |
| `data/exercises.json` | The exercises, as on CodingBat |
| `data/content/` | Extra tests, explanations and solutions, one file per section |
| `data/progress.json` | Which exercises you solved (created when you solve the first one). Your code is not saved: each exercise starts fresh. |
