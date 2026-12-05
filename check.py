"""
check.py - automatic quality checks. Run it with:   python check.py

1. Every solution passes every test of its exercise
   (the CodingBat examples and the added tests).
2. The content files are complete and match the CodingBat exercises.
3. The non-spoiler help texts ("Explain the problem" and "Functions you need")
   don't give away the solution. This is an automatic scan; the texts are also
   read by hand, because no program can judge this perfectly.
4. The scoring rules (scoring.py) give the expected scores in a few examples.

At the end it prints a table per section and every problem found.
"""

import ast
import builtins
import io
import json
import keyword
import re
import sys
import tokenize
from pathlib import Path

import app       # reuse the app's own loading and running code
import scoring   # the scoring rules

HERE = Path(__file__).parent
REQUIRED_FIELDS = ["tests_added", "explain", "functions", "approach", "solution"]

# Lines so common that seeing them in a hint gives nothing away.
TRIVIAL_LINES = {"else:", "return True", "return False", "pass", "break", "continue", ""}

# Words that suggest HOW to solve the problem. They are only reported in
# "Explain the problem" if the CodingBat statement doesn't use them itself.
GIVEAWAY_WORDS = [
    "loop", "iterate", "for each", "slice", "slicing", "index", "range", "len",
    "use", "you can", "you should", "you need", "hint", "trick", "variable",
    "condition", "if statement", "operator", "modulo", "remainder", "append",
    "step", "first check", "count",
]

problems = []   # every problem found, as text


def problem(where, message):
    problems.append(f"{where}: {message}")


def normalize(code):
    """Collapse spaces so 'a+b' and 'a + b' compare as equal."""
    return re.sub(r"\s+", "", code)


def code_tokens(code):
    """The Python tokens of a small piece of code (names, operators, literals)."""
    try:
        return [t for t in tokenize.generate_tokens(io.StringIO(code).readline)
                if t.type in (tokenize.NAME, tokenize.OP, tokenize.NUMBER, tokenize.STRING)]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return []


def solution_pieces(solution_code):
    """
    The parts of the solution that must not appear in the hints:
    every non-trivial line, and the expression inside if/while/return lines.
    """
    pieces = set()
    for line in solution_code.split("\n")[1:]:          # skip the def line
        stripped = line.strip()
        if stripped in TRIVIAL_LINES or stripped.startswith("#"):
            continue
        pieces.add(stripped)
        match = re.match(r"^(?:if|elif|while|return)\s+(.+?):?$", stripped)
        if match:
            pieces.add(match.group(1))
    # A single name on its own (like `total`) or a plain value (like "7:00",
    # which the problem statement itself gives) gives nothing away.
    return {p for p in pieces
            if len(normalize(p)) >= 4 and not p.isidentifier() and not is_plain_value(p)}


def is_plain_value(code):
    """True for a fixed value like 20, "off" or [3, 1, 4]."""
    try:
        ast.literal_eval(code)
        return True
    except (ValueError, SyntaxError):
        return False


def check_spoilers(exercise, help_texts, solution_code):
    name = exercise["name"]
    where = f"{exercise['section']}/{name}"
    params = re.search(r"\((.*)\)", exercise["signature"]).group(1)
    param_names = [p.strip().split("=")[0] for p in params.split(",") if p.strip()]
    statement = exercise["statement"].lower()

    explain = help_texts["explain"]
    functions_text = "\n".join(f"{f['name']} {f['text']}\n{f['example']}"
                               for f in help_texts["functions"])

    # (a) No piece of the solution inside the non-spoiler texts.
    for piece in solution_pieces(solution_code):
        for label, text in (("Explain the problem", explain), ("Functions you need", functions_text)):
            if normalize(piece) in normalize(text):
                problem(where, f"'{label}' contains solution code: {piece!r}")

    # (b) Code inside `backticks` in the explanation may only be the function call,
    #     the parameter names and plain values (True, 8, 'abc', ...): no operators.
    allowed_names = {name, "True", "False", "None", *param_names}
    for span in re.findall(r"`([^`]+)`", explain):
        # A minus sign that is part of a number (like -1) is a value, not an operator.
        values_only = re.sub(r"(?<![\w)\]])-(?=\d)", "", span)
        for token in code_tokens(values_only):
            if token.type == tokenize.NAME and token.string not in allowed_names:
                problem(where, f"'Explain the problem' shows code {span!r} (uses {token.string!r})")
            if token.type == tokenize.OP and token.string not in "()[],:'\"":
                problem(where, f"'Explain the problem' shows an operator in {span!r}")

    # (c) Words that hint at the method, unless the statement itself uses them.
    lowered = explain.lower()
    for word in GIVEAWAY_WORDS:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, lowered) and not re.search(pattern, statement):
            problem(where, f"'Explain the problem' uses the hint word {word!r}")

    # (d) The function examples must be unrelated to the exercise:
    #     no exercise name, no (long) parameter names.
    for tool in help_texts["functions"]:
        names_used = {t.string for t in code_tokens(tool["example"]) if t.type == tokenize.NAME}
        if name in names_used:
            problem(where, f"the example for {tool['name']!r} calls {name}")
        for param in param_names:
            if len(param) >= 3 and param in names_used and not hasattr(builtins, param):
                problem(where, f"the example for {tool['name']!r} uses the parameter name {param!r}")


def check_exercise(exercise):
    """Check one exercise; return True if its solution passes every test."""
    name = exercise["name"]
    where = f"{exercise['section']}/{name}"
    help_texts = exercise["help"]

    for field in REQUIRED_FIELDS:
        if field not in help_texts:
            problem(where, f"missing field {field!r}")
            return False

    # Tests: valid Python, calling this function, not repeated.
    calls = set()
    for test in exercise["tests"]:
        try:
            ast.literal_eval(test["expected"])
            tree = ast.parse(test["call"], mode="eval")
            if not (isinstance(tree.body, ast.Call) and getattr(tree.body.func, "id", None) == name):
                problem(where, f"test {test['call']!r} does not call {name}")
        except (ValueError, SyntaxError):
            problem(where, f"test is not valid Python: {test}")
        if test["call"] in calls:
            problem(where, f"test repeated: {test['call']}")
        calls.add(test["call"])

    solution_code = "\n".join(line["code"] for line in help_texts["solution"])
    if not solution_code.startswith(exercise["signature"]):
        problem(where, "the solution does not start with the CodingBat signature")

    check_spoilers(exercise, help_texts, solution_code)

    outcome = app.run_code(name, solution_code, exercise["tests"])
    if outcome["error"]:
        problem(where, f"solution error: {outcome['error']}")
        return False
    passed = True
    for test, result in zip(exercise["tests"], outcome["results"]):
        if result is None or not result["passed"]:
            got = None if result is None else (result.get("error") or result["got"])
            problem(where, f"solution fails {test['call']}: expected {test['expected']}, got {got}")
            passed = False
    return passed


# (section, seconds, mistakes, used a spoiler, expected score, expected check mark)
SCORING_EXAMPLES = [
    ("Warmup-1",   60, 0, False, 100, True),    # fast, no mistakes
    ("Warmup-1",  119, 0, False, 100, True),    # just inside the 2 free minutes
    ("Warmup-1",  179, 0, False, 100, True),    # 59 seconds over: not a full minute yet
    ("Warmup-1",  180, 0, False, 98, True),     # 2 min free + 1 full minute over
    ("String-2",  420, 2, False, 74, True),     # the example: 7 minutes, 2 mistakes
    ("Logic-1",   100, 3, False, 70, True),     # 3 mistakes: exactly the pass score
    ("Logic-1",   100, 4, False, 60, False),    # 4 mistakes: below it
    ("List-2",   9999, 0, False, 50, False),    # very slow: time costs at most 50
    ("Logic-2",  9999, 9, False, 0, False),     # never below 0
    ("List-1",     30, 0, True, "-", False),    # used the solution: no score
]


def check_scoring():
    for section, seconds, mistakes, used, expected, check in SCORING_EXAMPLES:
        got = scoring.compute_score(section, seconds, mistakes, used)
        if got != expected:
            problem("scoring", f"{section}, {seconds}s, {mistakes} mistakes, spoiler={used}: "
                               f"got {got!r}, expected {expected!r}")
        if scoring.has_check_mark(got) != check:
            problem("scoring", f"score {got!r}: check mark should be {check}")
    # The best score is kept, and any number beats "-".
    for old, new, expected in [(None, 80, 80), (80, 60, 80), (60, 80, 80),
                               ("-", 40, 40), (40, "-", 40), (None, "-", "-")]:
        if scoring.better(old, new) != expected:
            problem("scoring", f"better({old!r}, {new!r}) should be {expected!r}")
    for section in json.loads(app.EXERCISES_FILE.read_text(encoding="utf-8"))["sections"]:
        if section["name"] not in scoring.FREE_MINUTES:
            problem("scoring", f"no free minutes set for {section['name']}")


def main():
    check_scoring()
    codingbat = json.loads(app.EXERCISES_FILE.read_text(encoding="utf-8"))
    loaded = {s["name"]: s for s in app.load_exercises()}

    # Content entries that don't match any CodingBat exercise (typos, ...).
    for section in codingbat["sections"]:
        content_file = app.CONTENT_DIR / f"{section['name']}.json"
        if content_file.exists():
            names = {e["name"] for e in section["exercises"]}
            for key in json.loads(content_file.read_text(encoding="utf-8")):
                if key not in names:
                    problem(section["name"], f"content for unknown exercise {key!r}")

    print(f"{'Section':<10} {'CodingBat':>9} {'In app':>7} {'Tests':>6} {'Added':>6} {'Solutions pass':>15}")
    totals = [0, 0, 0, 0, 0]
    for section in codingbat["sections"]:
        exercises = loaded.get(section["name"], {"exercises": []})["exercises"]
        tests = sum(len(e["tests"]) for e in exercises)
        added = sum(1 for e in exercises for t in e["tests"] if t["source"] == "added")
        passing = sum(1 for e in exercises if check_exercise(e))
        row = [len(section["exercises"]), len(exercises), tests, added, passing]
        totals = [a + b for a, b in zip(totals, row)]
        print(f"{section['name']:<10} {row[0]:>9} {row[1]:>7} {row[2]:>6} {row[3]:>6} "
              f"{row[4]:>9} / {row[1]:<3}")
    print(f"{'Total':<10} {totals[0]:>9} {totals[1]:>7} {totals[2]:>6} {totals[3]:>6} "
          f"{totals[4]:>9} / {totals[1]:<3}")

    print()
    if problems:
        print(f"{len(problems)} problem(s) found:")
        for line in problems:
            print("  -", line)
        sys.exit(1)
    print("All checks passed: every solution passes all its tests, no spoilers found in the hints, scoring examples correct.")


if __name__ == "__main__":
    main()
