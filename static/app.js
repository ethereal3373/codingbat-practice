/* ------------------------------------------------------------------
   app.js - everything the page does: sidebar, problem, help buttons,
   running your code and showing the results.
   It talks only to app.py on your own computer (no internet).
   ------------------------------------------------------------------ */

const state = {
  sections: [],          // from /api/exercises
  progress: { solved: [], scores: {}, pass_score: 70 },
  current: null,         // the exercise on screen
  openHelp: null,        // which help panel is open ("explain", ...)
  attempt: null,         // this visit to the exercise: time, mistakes, spoilers (see newAttempt)
};

// ------------------------------------------------------------- attempt --
// What the score is based on. Nothing of this is shown while you work:
// only the final score appears, once all tests pass. Rules: scoring.py.

function newAttempt() {
  state.attempt = {
    activeMs: 0,            // time spent with the app window active
    lastTick: Date.now(),
    mistakes: 0,            // Runs that didn't pass all tests
    failedCodes: new Set(), // code that already failed (the same code again isn't a new mistake)
    usedSolution: false,    // opened "solution approach" or "show solution"
    solved: false,          // all tests passed once in this visit
    score: null,
  };
}

/** Every second: add the time that passed, but only while the window is visible and in front. */
setInterval(() => {
  const attempt = state.attempt;
  if (!attempt) return;
  const now = Date.now();
  if (!attempt.solved && document.visibilityState === "visible" && document.hasFocus()) {
    attempt.activeMs += now - attempt.lastTick;
  }
  attempt.lastTick = now;
}, 1000);

const $ = (id) => document.getElementById(id);

const editor = new CodeEditor({
  textarea: $("code"),
  highlight: $("highlight"),
  gutter: $("gutter"),
  onRun: () => runCode(),
});

// ---------------------------------------------------------------- start --

async function start() {
  setupTheme();
  const response = await fetch("/api/exercises");
  const data = await response.json();
  state.sections = data.sections;
  state.progress = data.progress;

  buildSidebar();

  // Open the exercise named in the address (#sleep_in), or the last one, or the first.
  const wanted = decodeURIComponent(location.hash.slice(1)) || localStorage.getItem("last-exercise");
  openExercise(findExercise(wanted) || state.sections[0].exercises[0]);

  $("run").addEventListener("click", runCode);
  $("reset").addEventListener("click", resetCode);
  document.querySelectorAll("[data-help]").forEach((button) =>
    button.addEventListener("click", () => toggleHelp(button.dataset.help)));
  window.addEventListener("hashchange", () => {
    const exercise = findExercise(decodeURIComponent(location.hash.slice(1)));
    if (exercise && exercise !== state.current) openExercise(exercise);
  });
}

function findExercise(name) {
  for (const section of state.sections) {
    for (const exercise of section.exercises) {
      if (exercise.name === name) return exercise;
    }
  }
  return null;
}

// ---------------------------------------------------------------- theme --

function setupTheme() {
  const button = $("theme-toggle");
  const show = () => {
    const dark = document.documentElement.dataset.theme === "dark";
    button.textContent = dark ? "☀" : "☾";
  };
  button.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("theme", next);
    show();
  });
  show();
}

// -------------------------------------------------------------- sidebar --

function buildSidebar() {
  const nav = $("exercise-list");
  nav.innerHTML = "";
  const closed = JSON.parse(localStorage.getItem("closed-sections") || "[]");

  for (const section of state.sections) {
    const title = document.createElement("button");
    title.className = "section-title";
    const list = document.createElement("div");
    list.hidden = closed.includes(section.name);

    const drawTitle = () => {
      // The counter counts only the check marks.
      const checked = section.exercises.filter((e) => markFor(e) === "check").length;
      title.innerHTML = `<span><span class="arrow">${list.hidden ? "▸" : "▾"}</span>${section.name}</span>` +
                        `<span class="count">${checked}/${section.exercises.length}</span>`;
    };
    section.drawTitle = drawTitle;

    title.addEventListener("click", () => {
      list.hidden = !list.hidden;
      const nowClosed = state.sections.filter((s) => s.listElement.hidden).map((s) => s.name);
      localStorage.setItem("closed-sections", JSON.stringify(nowClosed));
      drawTitle();
    });

    for (const exercise of section.exercises) {
      const link = document.createElement("button");
      link.className = "exercise-link";
      link.dataset.name = exercise.name;
      link.addEventListener("click", () => openExercise(exercise));
      exercise.linkElement = link;
      list.appendChild(link);
    }

    section.listElement = list;
    nav.appendChild(title);
    nav.appendChild(list);
  }
  refreshSidebar();
}

/**
 * The mark next to an exercise:
 *   "check" - best score is pass_score (70) or more
 *   "cross" - solved, but the best score is lower, or "-"
 *   null    - not solved yet
 * Exercises solved before scores existed have no score: they keep the check.
 */
function markFor(exercise) {
  if (!state.progress.solved.includes(exercise.name)) return null;
  const best = state.progress.scores[exercise.name];
  if (best === undefined || best === null) return "check";
  if (best === "-" || best < state.progress.pass_score) return "cross";
  return "check";
}

/** Redraw the marks and counters (after solving something). */
function refreshSidebar() {
  for (const section of state.sections) {
    section.drawTitle();
    for (const exercise of section.exercises) {
      const mark = markFor(exercise);
      const markHtml = mark === "check" ? '<span class="tick" title="Solved">✓</span>'
                     : mark === "cross" ? '<span class="cross" title="Solved, but the score is too low for a check mark">✗</span>'
                     : "";
      exercise.linkElement.innerHTML = `<span>${exercise.name}</span>${markHtml}`;
      exercise.linkElement.classList.toggle("active", exercise === state.current);
    }
  }
}

// ------------------------------------------------------------- exercise --

function openExercise(exercise) {
  state.current = exercise;
  state.openHelp = null;
  localStorage.setItem("last-exercise", exercise.name);
  if (location.hash.slice(1) !== exercise.name) history.replaceState(null, "", "#" + exercise.name);

  const section = state.sections.find((s) => s.name === exercise.section);
  const position = section.exercises.indexOf(exercise) + 1;
  $("crumb").innerHTML = `${exercise.section} · ${position} of ${section.exercises.length}` +
    ` · <a href="${exercise.url}" target="_blank" rel="noopener">CodingBat</a>`;
  $("title").textContent = exercise.name;
  $("statement").textContent = exercise.statement;
  $("examples").innerHTML = exercise.examples.map((example) =>
    `${escapeHtml(example.call)} <span class="arrow">→</span> ${escapeHtml(example.expected)}`).join("\n");

  // Every exercise starts fresh from the empty function, with a new attempt.
  editor.setValue(starterCode(exercise));
  newAttempt();

  closeHelp();
  $("output").innerHTML = "";
  $("run-status").textContent = "";
  $("run-status").className = "run-status";
  refreshSidebar();
  $("main").scrollTop = 0;
  editor.focus();
}

/** The empty function you start from: the signature and an indented line. */
function starterCode(exercise) {
  return exercise.signature + "\n" + INDENT;
}

/** Reset code: back to the empty function, straight away (no question). */
function resetCode() {
  editor.setValue(starterCode(state.current));
  $("output").innerHTML = "";
  $("run-status").textContent = "";
  $("run-status").className = "run-status";
  editor.focus();
}

// -------------------------------------------------------------- running --

async function runCode() {
  const exercise = state.current;
  const button = $("run");
  if (button.disabled) return;
  button.disabled = true;
  $("run-status").textContent = "Running…";
  $("run-status").className = "run-status";

  const code = editor.getValue();
  const attempt = state.attempt;
  // Until it's solved in this visit, send what the score is based on.
  const attemptInfo = attempt.solved ? null : {
    seconds: attempt.activeMs / 1000,
    mistakes: attempt.mistakes,
    used_solution: attempt.usedSolution,
  };
  let outcome;
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: exercise.name, code, attempt: attemptInfo }),
    });
    outcome = await response.json();
  } catch (error) {
    $("run-status").textContent = "Could not reach the app. Is python app.py still running?";
    $("run-status").className = "run-status fail";
    button.disabled = false;
    return;
  }
  button.disabled = false;
  if (outcome.progress) state.progress = outcome.progress;
  if (exercise !== state.current || attempt !== state.attempt) {   // you switched exercise meanwhile
    refreshSidebar();
    return;
  }

  if (!attempt.solved) {
    if (outcome.all_passed) {
      attempt.solved = true;
      attempt.score = outcome.score;
    } else if (!attempt.failedCodes.has(code)) {
      attempt.failedCodes.add(code);     // the same code run again isn't a new mistake
      attempt.mistakes++;
    }
  }

  showResults(exercise, outcome);
  refreshSidebar();
}

function showResults(exercise, outcome) {
  const output = $("output");
  let html = "";

  if (outcome.error) {
    const title = outcome.timed_out ? "Too slow" : "Error";
    html += `<div class="error-box"><h3>${title}</h3><pre>${escapeHtml(outcome.error)}</pre></div>`;
  }
  if (outcome.printed) {
    html += `<div class="printed-box"><h3>Printed by your code</h3><pre>${escapeHtml(outcome.printed)}</pre></div>`;
  }

  let passed = 0;
  let rows = "";
  exercise.tests.forEach((test, index) => {
    const result = outcome.results[index];
    let got = '<span class="empty">not run</span>';
    let status = "–";
    let rowClass = "";
    if (result) {
      got = result.error ? `<span class="cell-error">${escapeHtml(result.error)}</span>`
                         : escapeHtml(result.got);
      status = result.passed ? "✓ pass" : "✗ fail";
      rowClass = result.passed ? "pass" : "fail";
      if (result.passed) passed++;
    }
    const tag = test.source === "added" ? '<span class="tag" title="Extra test added for this app (not on CodingBat)">added</span>' : "";
    rows += `<tr class="${rowClass}"><td>${escapeHtml(test.call)}${tag}</td>` +
            `<td>${escapeHtml(test.expected)}</td><td>${got}</td><td class="status">${status}</td></tr>`;
  });

  html += `<table class="results"><thead><tr><th>Call</th><th>Expected</th><th>Your result</th><th></th></tr></thead>` +
          `<tbody>${rows}</tbody></table>`;
  output.innerHTML = html;

  const statusLine = $("run-status");
  if (outcome.all_passed) {
    // The score of this visit (only shown once it's solved).
    const score = state.attempt && state.attempt.score;
    const scoreText = score === null || score === undefined ? "" : ` · Score ${score}`;
    statusLine.textContent = `All ${exercise.tests.length} tests passed ✓${scoreText}`;
    statusLine.className = "run-status pass";
  } else {
    statusLine.textContent = `${passed} of ${exercise.tests.length} tests passed`;
    statusLine.className = "run-status fail";
  }
}

// ----------------------------------------------------------------- help --

const SPOILER_WARNINGS = {
  approach: "This explains step by step how to solve the exercise. It's a spoiler: try on your own first if you want.",
  solution: "This shows the complete solution. It's a spoiler: try on your own first if you want.",
};

function closeHelp() {
  state.openHelp = null;
  $("help-panel").hidden = true;
  $("help-panel").innerHTML = "";
  document.querySelectorAll("[data-help]").forEach((b) => b.classList.remove("open"));
}

function toggleHelp(kind) {
  if (state.openHelp === kind) { closeHelp(); return; }
  closeHelp();
  state.openHelp = kind;
  document.querySelector(`[data-help="${kind}"]`).classList.add("open");
  const panel = $("help-panel");
  panel.hidden = false;

  const exercise = state.current;
  if (kind === "explain") {
    panel.innerHTML = `<h3>What the problem asks</h3>${renderText(exercise.explain)}`;
  } else if (kind === "functions") {
    panel.innerHTML = `<h3>Functions and syntax you need</h3>` + exercise.functions.map((tool) =>
      `<div class="tool"><span class="tool-name">${escapeHtml(tool.name)}</span> ${renderInline(tool.text)}` +
      `<pre>${highlightPython(tool.example).replace(/\n $/, "")}</pre></div>`).join("");
  } else {
    // Spoilers: ask first.
    panel.innerHTML = `<div class="confirm"><p>${SPOILER_WARNINGS[kind]}</p><div class="buttons">` +
      `<button class="primary" id="spoiler-yes">Show it</button>` +
      `<button class="ghost" id="spoiler-no">Not now</button></div></div>`;
    $("spoiler-no").addEventListener("click", closeHelp);
    $("spoiler-yes").addEventListener("click", () => {
      // Seeing the approach or the solution before solving it: the score becomes "-".
      if (state.attempt && !state.attempt.solved) state.attempt.usedSolution = true;
      showSpoiler(exercise, kind);
    });
  }
}

async function showSpoiler(exercise, kind) {
  const response = await fetch(`/api/spoiler?name=${encodeURIComponent(exercise.name)}&kind=${kind}`);
  const data = await response.json();
  if (exercise !== state.current || state.openHelp !== kind) return;
  const panel = $("help-panel");

  if (kind === "approach") {
    panel.innerHTML = `<h3>How to solve it, step by step</h3><ol>` +
      data.approach.map((step) => `<li>${renderInline(step)}</li>`).join("") + `</ol>`;
  } else {
    const lines = data.solution;
    const fullCode = lines.map((l) => l.code).join("\n");
    panel.innerHTML = `<h3>Solution</h3><pre>${highlightPython(fullCode).replace(/\n $/, "")}</pre>` +
      `<h3>Line by line</h3><table class="solution-lines">` +
      lines.filter((l) => l.code.trim() !== "").map((l) => `<tr><td class="line">${highlightPython(l.code).replace(/\n $/, "")}</td>` +
                       `<td class="note">${renderInline(l.note)}</td></tr>`).join("") +
      `</table>`;
  }
}

// ------------------------------------------------------------ text tools --

function escapeHtml(text) {
  return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
                     .replace(/"/g, "&quot;");
}

/** `code` and **bold** inside one line of text. */
function renderInline(text) {
  return escapeHtml(text)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
}

/**
 * A very small text format for the explanations:
 * blank line = new paragraph, lines starting with "- " = bullet list,
 * ``` ... ``` = code block, `code` and **bold** inside lines.
 */
function renderText(text) {
  const blocks = text.split(/\n\s*\n/);
  return blocks.map((block) => {
    if (block.startsWith("```")) {
      const code = block.replace(/^```\w*\n?/, "").replace(/\n?```$/, "");
      return `<pre>${highlightPython(code).replace(/\n $/, "")}</pre>`;
    }
    const lines = block.split("\n");
    if (lines.every((line) => line.startsWith("- "))) {
      return "<ul>" + lines.map((line) => `<li>${renderInline(line.slice(2))}</li>`).join("") + "</ul>";
    }
    return `<p>${lines.map(renderInline).join("<br>")}</p>`;
  }).join("");
}

start();
