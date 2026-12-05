"""
app.py - the practice app. Start it with:   python app.py

It is a tiny web server that only runs on your own computer (127.0.0.1).
It uses only Python's standard library, so there is nothing to install,
and it works offline.

What it serves:
  /                      the web page (static/index.html)
  /static/...            the page's CSS and JavaScript
  /api/exercises         the exercises, tests, non-spoiler help, and your progress
  /api/spoiler           the solution approach or the solution (only when you ask)
  /api/run               runs your code against the tests, and scores the first full pass

Your code is not saved: every exercise starts fresh from the empty function.
Only the solved exercises and your best scores are kept, in data/progress.json.
The scoring rules are in scoring.py.
"""

import json
import os
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import scoring   # the scoring rules (scoring.py)

HOST = "127.0.0.1"          # only reachable from this computer
PORT = int(os.environ.get("PORT", 8765))    # PORT=... lets a test copy run beside the real one
TIME_LIMIT = 3              # seconds before we stop your code (infinite loops)

HERE = Path(__file__).parent
STATIC_DIR = HERE / "static"
EXERCISES_FILE = HERE / "data" / "exercises.json"
CONTENT_DIR = HERE / "data" / "content"
PROGRESS_FILE = HERE / "data" / "progress.json"
RUNNER_FILE = HERE / "runner.py"

# Only one request at a time may change progress.json.
progress_lock = threading.Lock()


# ---------------------------------------------------------------- data ----

def load_exercises():
    """
    Read data/exercises.json and the files in data/content/,
    and return a list of sections. Only exercises that have help content
    are included (the rest are added in batches).
    """
    data = json.loads(EXERCISES_FILE.read_text(encoding="utf-8"))
    sections = []
    for section in data["sections"]:
        content_file = CONTENT_DIR / f"{section['name']}.json"
        if not content_file.exists():
            continue
        content = json.loads(content_file.read_text(encoding="utf-8"))

        exercises = []
        for exercise in section["exercises"]:
            extra = content.get(exercise["name"])
            if extra is None:
                continue
            # The tests: CodingBat's examples first, then the ones we added.
            tests = [dict(example, source="CodingBat") for example in exercise["examples"]]
            tests += [dict(test, source="added") for test in extra["tests_added"]]
            exercises.append({**exercise, "tests": tests, "help": extra})
        if exercises:
            sections.append({"name": section["name"],
                             "description": section["description"],
                             "exercises": exercises})
    return sections


def find_exercise(name):
    """Return the exercise with this name, or None."""
    for section in load_exercises():
        for exercise in section["exercises"]:
            if exercise["name"] == name:
                return exercise
    return None


def public_view(exercise):
    """The exercise WITHOUT the spoilers (approach and solution)."""
    help_texts = exercise["help"]
    return {
        "id": exercise["id"],
        "name": exercise["name"],
        "section": exercise["section"],
        "statement": exercise["statement"],
        "signature": exercise["signature"],
        "examples": exercise["examples"],
        "tests": exercise["tests"],
        "url": exercise["url"],
        "explain": help_texts["explain"],
        "functions": help_texts["functions"],
    }


def load_progress():
    """
    Your progress: the exercises you have solved, and your best score for each.
    (Exercises solved before scores existed are in "solved" without a score.)
    """
    saved = {}
    if PROGRESS_FILE.exists():
        saved = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    return {"solved": saved.get("solved", []),
            "scores": saved.get("scores", {}),
            "pass_score": scoring.PASS_SCORE}


def save_progress(progress):
    # Write to a temporary file first, then replace: the file is never half-written.
    temporary = PROGRESS_FILE.with_suffix(".tmp")
    to_save = {"solved": progress["solved"], "scores": progress["scores"]}
    temporary.write_text(json.dumps(to_save, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(PROGRESS_FILE)


# ------------------------------------------------------------- running ----

def run_code(name, code, tests):
    """
    Run `code` against `tests` in a separate Python process.
    Returns a dictionary: results (one per test), error, printed, timed_out.
    """
    job = json.dumps({"name": name, "code": code,
                      "tests": [{"call": t["call"], "expected": t["expected"]} for t in tests]})
    timed_out = False
    try:
        finished = subprocess.run(
            [sys.executable, "-I", str(RUNNER_FILE)],
            input=job, capture_output=True, text=True, encoding="utf-8",
            timeout=TIME_LIMIT,
        )
        output = finished.stdout
    except subprocess.TimeoutExpired as stopped:
        timed_out = True
        output = stopped.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", "replace")

    results = [None] * len(tests)
    error = None
    printed = ""
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event["type"] == "test":
            results[event["index"]] = event
        elif event["type"] == "error":
            error = event["message"]
        elif event["type"] == "printed":
            printed = event["text"]

    if timed_out:
        error = (f"Your code was stopped because it ran for more than {TIME_LIMIT} seconds.\n"
                 "This usually means an infinite loop: a while loop whose condition never becomes False.")
        # Mark the test that was running when we stopped.
        for index, result in enumerate(results):
            if result is None:
                results[index] = {"index": index, "got": None, "passed": False,
                                  "error": "Stopped: took too long"}
                break

    return {"results": results, "error": error, "printed": printed, "timed_out": timed_out}


# -------------------------------------------------------------- server ----

class Handler(BaseHTTPRequestHandler):

    def log_message(self, *args):
        pass    # keep the terminal quiet

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        types = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".ico": "image/x-icon"}
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", types.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        url = urlparse(self.path)

        if url.path == "/":
            return self.send_file(STATIC_DIR / "index.html")

        if url.path == "/favicon.ico":
            return self.send_file(STATIC_DIR / "icon.ico")

        if url.path.startswith("/static/"):
            # Only serve files that are really inside the static folder.
            path = (STATIC_DIR / url.path[len("/static/"):]).resolve()
            if path.is_file() and STATIC_DIR.resolve() in path.parents:
                return self.send_file(path)
            return self.send_json({"error": "not found"}, 404)

        if url.path == "/api/exercises":
            sections = [{"name": s["name"], "description": s["description"],
                         "exercises": [public_view(e) for e in s["exercises"]]}
                        for s in load_exercises()]
            return self.send_json({"sections": sections, "progress": load_progress()})

        if url.path == "/api/spoiler":
            query = parse_qs(url.query)
            exercise = find_exercise(query.get("name", [""])[0])
            kind = query.get("kind", [""])[0]
            if exercise is None or kind not in ("approach", "solution"):
                return self.send_json({"error": "not found"}, 404)
            return self.send_json({kind: exercise["help"][kind]})

        self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        url = urlparse(self.path)
        data = self.read_json()
        exercise = find_exercise(data.get("name", ""))
        if exercise is None:
            return self.send_json({"error": "unknown exercise"}, 404)
        code = data.get("code", "")

        if url.path == "/api/run":
            outcome = run_code(exercise["name"], code, exercise["tests"])
            all_passed = (outcome["error"] is None and
                          all(r is not None and r["passed"] for r in outcome["results"]))
            # The page sends "attempt" (time, mistakes, spoilers used) until the
            # exercise is solved once in this visit; the first full pass is scored.
            attempt = data.get("attempt")
            outcome["score"] = None
            with progress_lock:
                progress = load_progress()
                name = exercise["name"]
                if all_passed:
                    if name not in progress["solved"]:
                        progress["solved"].append(name)
                    if attempt is not None:
                        outcome["score"] = scoring.compute_score(
                            exercise["section"], float(attempt.get("seconds", 0)),
                            int(attempt.get("mistakes", 0)), bool(attempt.get("used_solution")))
                        progress["scores"][name] = scoring.better(
                            progress["scores"].get(name), outcome["score"])
                    save_progress(progress)
            outcome["all_passed"] = all_passed
            outcome["progress"] = progress
            return self.send_json(outcome)

        self.send_json({"error": "not found"}, 404)


def create_server():
    """Make the web server (launch.pyw uses this too). Fails if the port is busy."""
    return ThreadingHTTPServer((HOST, PORT), Handler)


def main():
    server = create_server()
    address = f"http://{HOST}:{PORT}"
    print(f"Practice app running at {address}")
    print("Press Ctrl+C to stop it.")
    if "--no-browser" not in sys.argv:     # python app.py --no-browser: don't open a tab
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
