"""
fetch.py - download the CodingBat Python exercises ONCE and save them locally.

Run it with:   python fetch.py

What it does:
  1. Opens each section page (Warmup-1, Warmup-2, ...) and reads the list of
     exercises, in the same order as on CodingBat.
  2. Opens each exercise page and reads: name, problem statement,
     function signature and examples.
  3. Saves everything to data/exercises.json.

Rules it follows:
  - It waits 1.5 seconds between requests, to be gentle with the site.
  - Raw pages are kept in the cache/ folder, so running it again does not
    download them again.
  - If anything is missing or looks wrong, it STOPS with an error message.
    It never guesses or fills a gap.
"""

import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

# The sections we want, in CodingBat's order.
SECTIONS = [
    "Warmup-1", "Warmup-2", "String-1", "String-2",
    "List-1", "List-2", "Logic-1", "Logic-2",
]

BASE_URL = "https://codingbat.com"
DELAY_SECONDS = 1.5                      # pause between two downloads
HERE = Path(__file__).parent             # the folder this file is in
CACHE_DIR = HERE / "cache"
OUTPUT_FILE = HERE / "data" / "exercises.json"

# Remember when we last downloaded something, to respect the delay.
last_download_time = 0.0


class FetchError(Exception):
    """Raised when a page can't be downloaded or doesn't look as expected."""


def get_page(path):
    """Return the HTML of BASE_URL + path, using the cache when possible."""
    global last_download_time

    # Turn "/prob/p173401" into a safe file name like "prob_p173401.html".
    cache_file = CACHE_DIR / (path.strip("/").replace("/", "_") + ".html")
    if cache_file.exists():
        return cache_file.read_text(encoding="utf-8")

    # Wait so that there are at least DELAY_SECONDS between downloads.
    wait = DELAY_SECONDS - (time.time() - last_download_time)
    if wait > 0:
        time.sleep(wait)

    url = BASE_URL + path
    print("Downloading", url)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (personal practice app)"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            page = response.read().decode("utf-8")
    except Exception as error:  # network problem, 404, ...
        raise FetchError(f"Could not download {url}: {error}")
    finally:
        last_download_time = time.time()

    CACHE_DIR.mkdir(exist_ok=True)
    cache_file.write_text(page, encoding="utf-8")
    return page


def html_to_text(fragment):
    """Turn a small piece of HTML into plain text (keeps line breaks)."""
    text = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.IGNORECASE)
    text = re.sub(r"</?p[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)          # remove all other tags
    text = html.unescape(text)                   # &rarr; -> arrow, &amp; -> &
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line).strip()


def read_section(section):
    """Return the section description and its exercises as (id, name) pairs."""
    page = get_page(f"/python/{section}")

    # Each exercise is a link like <a href='/prob/p173401'>sleep_in</a>
    links = re.findall(r"<a href='/prob/(p\d+)'>([^<]+)</a>", page)
    if not links:
        raise FetchError(f"No exercises found on the {section} page.")

    match = re.search(r"<p style='max-width:800px'>(.*?)<br><table>", page, re.DOTALL)
    if not match:
        raise FetchError(f"No description found on the {section} page.")
    description = html_to_text(match.group(1))
    return description, links


def read_exercise(section, problem_id, expected_name):
    """Read one exercise page and return a dictionary with its details."""
    page = get_page(f"/prob/{problem_id}")

    # The <title> is like "CodingBat Python Warmup-1 sleep_in".
    title = re.search(r"<title>CodingBat Python (\S+) (\S+)</title>", page)
    if not title or title.group(1) != section or title.group(2) != expected_name:
        raise FetchError(f"{problem_id}: the page title does not match {section} {expected_name}.")

    # Problem statement: inside <div class=minh> ... </div>
    statement = re.search(r"<div class=minh>(.*?)</div>", page, re.DOTALL)
    if not statement:
        raise FetchError(f"{expected_name}: problem statement not found.")
    statement_text = html_to_text(statement.group(1))

    # Examples: the lines between the statement and the Go button,
    # like  sleep_in(False, False) &rarr; True
    block = re.search(r"<div class=minh>.*?</div>(.*?)<p><button", page, re.DOTALL)
    if not block:
        raise FetchError(f"{expected_name}: examples not found.")
    examples = []
    for line in html_to_text(block.group(1)).split("\n"):
        if "→" not in line:                 # → is the arrow
            raise FetchError(f"{expected_name}: unexpected example line {line!r}.")
        call, result = line.split("→", 1)
        examples.append({"call": call.strip(), "expected": result.strip()})
    if not examples:
        raise FetchError(f"{expected_name}: no examples.")

    # Starting code: inside <div id='ace_div'> ... </div>
    code = re.search(r"<div id='ace_div'>(.*?)</div>", page, re.DOTALL)
    if not code:
        raise FetchError(f"{expected_name}: function signature not found.")
    signature = html.unescape(code.group(1)).strip().split("\n")[0].strip()
    if not signature.startswith(f"def {expected_name}("):
        raise FetchError(f"{expected_name}: unexpected signature {signature!r}.")

    return {
        "id": problem_id,
        "name": expected_name,
        "section": section,
        "statement": statement_text,
        "signature": signature,
        "examples": examples,
        "url": f"{BASE_URL}/prob/{problem_id}",
    }


def main():
    data = {"source": BASE_URL + "/python", "sections": []}

    for section in SECTIONS:
        description, links = read_section(section)
        exercises = []
        for problem_id, name in links:
            exercises.append(read_exercise(section, problem_id, name))
        data["sections"].append({
            "name": section,
            "description": description,
            "exercises": exercises,
        })
        print(f"  {section}: {len(exercises)} exercises")

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(len(s["exercises"]) for s in data["sections"])
    print(f"Saved {total} exercises to {OUTPUT_FILE}")


if __name__ == "__main__":
    try:
        main()
    except FetchError as error:
        print("STOPPED:", error)
        sys.exit(1)
