"""
scoring.py - the scoring rules, all in one place.

An attempt starts when you open an exercise and ends at the first Run
where every test passes. The score goes from 0 to 100:

    start at 100
    - 10 for every mistake (a Run that doesn't pass all tests;
      running the same code again is not counted twice)
    - 2 for every full minute over the section's free time (at most -50)
    never below 0

If you opened "Explain with solution approach" or "Show solution"
during the attempt, the score is "-" instead of a number.

The check mark next to an exercise needs a best score of PASS_SCORE or more.
"""

START_SCORE = 100
MISTAKE_PENALTY = 10            # points lost per failed Run
TIME_PENALTY_PER_MINUTE = 2     # points lost per full minute over the free time
MAX_TIME_PENALTY = 50           # time can cost at most this many points
PASS_SCORE = 70                 # best score needed for a check mark
NO_SCORE = "-"                  # the "score" when a spoiler was used

# Minutes you can take without losing points, per section.
FREE_MINUTES = {
    "Warmup-1": 2, "String-1": 2, "List-1": 2,
    "Logic-1": 3,
    "Warmup-2": 4, "String-2": 4,
    "List-2": 5, "Logic-2": 5,
}


def compute_score(section, seconds, mistakes, used_solution):
    """Return the score (0-100) of one solved attempt, or "-" if a spoiler was used."""
    if used_solution:
        return NO_SCORE

    free_seconds = FREE_MINUTES[section] * 60
    minutes_over = max(0, int((seconds - free_seconds) // 60))     # full minutes only
    time_penalty = min(MAX_TIME_PENALTY, minutes_over * TIME_PENALTY_PER_MINUTE)

    score = START_SCORE - mistakes * MISTAKE_PENALTY - time_penalty
    return max(0, score)


def better(old, new):
    """Return the better of two scores. Any number beats "-"; None means no score yet."""
    if old is None:
        return new
    if old == NO_SCORE:
        return new
    if new == NO_SCORE:
        return old
    return max(old, new)


def has_check_mark(score):
    """True if this (best) score earns the check mark."""
    return score != NO_SCORE and score >= PASS_SCORE
