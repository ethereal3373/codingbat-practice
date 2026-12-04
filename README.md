# CodingBat Practice

A small, offline practice app for the Python exercises from
[CodingBat](https://codingbat.com/python), for personal use.

The exercises (sections, order, names, problem statements, signatures and examples)
belong to CodingBat (Nick Parlante). They are saved locally once with `fetch.py`,
so the app never needs the site again.

## Start the app

```powershell
cd C:\Users\geral\OneDrive\Desktop\projects\codingbat-practice
python app.py
```

Your browser opens at http://127.0.0.1:8765. Stop the app with Ctrl+C in the terminal.

No packages to install: everything uses Python's standard library.

## Files

| File | What it does |
|---|---|
| `app.py` | The local web server (start the app with this) |
| `runner.py` | Runs your code against the tests, in a separate process with a time limit |
| `fetch.py` | Downloads the exercises from CodingBat once, into `data/exercises.json` |
| `check.py` | Checks that every solution passes every test, and that hints don't spoil |
| `static/` | The web page (HTML, CSS, JavaScript) |
| `data/exercises.json` | The exercises, as on CodingBat |
| `data/content/` | Extra tests, explanations and solutions, one file per section |
| `data/progress.json` | Your saved code and solved exercises (created when you use the app) |
