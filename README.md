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

## Scores

When all tests pass, you get a score from 0 to 100 (shown next to the Run button).
It is counted from when you open the exercise to the first Run where every test passes.

- Start at 100.
- -10 for each Run that doesn't pass all tests (running the same code again doesn't count twice).
- -2 for each full minute over the section's free time (at most -50).
  Free time: Warmup-1, String-1, List-1: 2 min; Logic-1: 3 min; Warmup-2, String-2: 4 min; List-2, Logic-2: 5 min.
- The time only runs while the app window is open and in front.
- "Explain the problem" and "Functions you need" cost nothing.
  If you open "Explain with solution approach" or "Show solution", the score is "-".

In the sidebar: ✓ if your best score is 70 or more, ✗ if you solved it with a lower score (or "-").
Only your best score is kept, so you can redo an exercise to turn ✗ into ✓.
The counter next to each section counts the ✓ only. The rules are in `scoring.py`.

## Files

| File | What it does |
|---|---|
| `launch.pyw` | Opens the app in its own window (what the shortcut runs) |
| `make_shortcuts.py` | Creates the Desktop and Start menu shortcuts |
| `make_icon.py` | Draws the app icon, `static/icon.ico` |
| `app.py` | The local web server |
| `scoring.py` | The scoring rules |
| `runner.py` | Runs your code against the tests, in a separate process with a time limit |
| `fetch.py` | Downloads the exercises from CodingBat once, into `data/exercises.json` |
| `check.py` | Checks that every solution passes every test, that hints don't spoil, and the scoring rules |
| `static/` | The web page (HTML, CSS, JavaScript) |
| `data/exercises.json` | The exercises, as on CodingBat |
| `data/content/` | Extra tests, explanations and solutions, one file per section |
| `data/progress.json` | Which exercises you solved and your best scores (created when you solve the first one). Your code is not saved: each exercise starts fresh. |
