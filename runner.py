"""
runner.py - runs YOUR code against the tests of one exercise.

app.py starts this file as a separate Python process for every click on Run,
and stops it if it takes too long (for example an infinite loop).
That way a bug in your code can never freeze the app.

Input  (read from stdin):  {"code": "...", "name": "sleep_in", "tests": [{"call": ..., "expected": ...}]}
Output (written to stdout): one JSON line per event, for example
    {"type": "test", "index": 0, "got": "True", "passed": true}
    {"type": "error", "message": "..."}
    {"type": "printed", "text": "..."}
"""

import ast
import io
import json
import sys
import traceback

FILENAME = "<your code>"         # the name Python uses for your code in error messages
MAX_PRINTED = 4000               # keep at most this many characters of print() output


def send(event):
    """Write one result line for app.py and flush it right away."""
    sys.__stdout__.write(json.dumps(event) + "\n")
    sys.__stdout__.flush()


def same_value(a, b):
    """True if a and b are equal AND of the same type (so 1 is not the same as True)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(same_value(x, y) for x, y in zip(a, b))
    return a == b


def readable_error(error, code_lines):
    """Turn an exception into a short message that points at YOUR line of code."""
    # Syntax errors happen before running, they have their own line info.
    if isinstance(error, SyntaxError) and error.filename == FILENAME:
        message = f"{type(error).__name__} on line {error.lineno}: {error.msg}"
        if error.lineno and 1 <= error.lineno <= len(code_lines):
            line = code_lines[error.lineno - 1]
            message += "\n\n    " + line.strip()
            if error.offset:
                # Put a ^ under the place where Python got confused.
                indent = len(line) - len(line.lstrip())
                caret = max(error.offset - 1 - indent, 0)
                message += "\n    " + " " * caret + "^"
        return message

    # Other errors: find the last line of the traceback that is in your code.
    line_number = None
    for frame in traceback.extract_tb(error.__traceback__):
        if frame.filename == FILENAME:
            line_number = frame.lineno
    message = f"{type(error).__name__}: {error}"
    if line_number:
        message += f"\n\n    line {line_number}:  {code_lines[line_number - 1].strip()}"
    return message


def main():
    job = json.loads(sys.stdin.read())
    code = job["code"]
    code_lines = code.split("\n")

    # Everything your code prints goes into this buffer instead of the screen.
    printed = io.StringIO()
    sys.stdout = printed

    try:
        namespace = {}
        try:
            compiled = compile(code, FILENAME, "exec")
            exec(compiled, namespace)
        except BaseException as error:   # SyntaxError, NameError at top level, ...
            send({"type": "error", "message": readable_error(error, code_lines)})
            return

        function = namespace.get(job["name"])
        if not callable(function):
            send({"type": "error",
                  "message": f"Your code does not define a function called {job['name']}."})
            return

        for index, test in enumerate(job["tests"]):
            expected = ast.literal_eval(test["expected"])
            try:
                got = eval(test["call"], namespace)
            except RecursionError:
                send({"type": "test", "index": index, "got": None, "passed": False,
                      "error": "RecursionError: the function keeps calling itself without stopping."})
                continue
            except BaseException as error:   # any error, even exit()
                send({"type": "test", "index": index, "got": None, "passed": False,
                      "error": readable_error(error, code_lines)})
                continue
            send({"type": "test", "index": index, "got": repr(got),
                  "passed": same_value(got, expected)})
    finally:
        sys.stdout = sys.__stdout__
        text = printed.getvalue()
        if text:
            if len(text) > MAX_PRINTED:
                text = text[:MAX_PRINTED] + "\n... (output cut)"
            send({"type": "printed", "text": text})


if __name__ == "__main__":
    main()
