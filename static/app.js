/* ------------------------------------------------------------------
   app.js - everything the page does: sidebar, problem, help buttons,
   running your code and showing the results.
   It talks only to app.py on your own computer (no internet).
   ------------------------------------------------------------------ */

const state = {
  sections: [],          // from /api/exercises
  progress: { code: {}, solved: [] },
  current: null,         // the exercise on screen
  openHelp: null,        // which help panel is open ("explain", ...)
  saveTimer: null,
};

const $ = (id) => document.getElementById(id);

const editor = new CodeEditor({
  textarea: $("code"),
  highlight: $("highlight"),
  gutter: $("gutter"),
  onChange: () => scheduleSave(),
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
      const solved = section.exercises.filter((e) => state.progress.solved.includes(e.name)).length;
      title.innerHTML = `<span><span class="arrow">${list.hidden ? "▸" : "▾"}</span>${section.name}</span>` +
                        `<span class="count">${solved}/${section.exercises.length}</span>`;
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

/** Redraw the ticks and counters (after solving something). */
function refreshSidebar() {
  for (const section of state.sections) {
    section.drawTitle();
    for (const exercise of section.exercises) {
      const solved = state.progress.solved.includes(exercise.name);
      exercise.linkElement.innerHTML =
        `<span>${exercise.name}</span>${solved ? '<span class="tick" title="Solved">✓</span>' : ""}`;
      exercise.linkElement.classList.toggle("active", exercise === state.current);
    }
  }
}

// ------------------------------------------------------------- exercise --

function openExercise(exercise) {
  saveNow();                                  // keep what you typed in the previous one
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

  // Your saved code, or the empty function to start from.
  const saved = state.progress.code[exercise.name];
  const starter = exercise.signature + "\n" + INDENT;
  editor.setValue(saved !== undefined ? saved : starter);

  closeHelp();
  $("output").innerHTML = "";
  $("run-status").textContent = "";
  $("run-status").className = "run-status";
  refreshSidebar();
  $("main").scrollTop = 0;
  editor.focus();
}

function resetCode() {
  if (!confirm("Replace your code with the empty function? Your current code will be lost.")) return;
  editor.setValue(state.current.signature + "\n" + INDENT);
  saveNow();
  editor.focus();
}

// --------------------------------------------------------------- saving --

function scheduleSave() {
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(saveNow, 600);
}

function saveNow() {
  clearTimeout(state.saveTimer);
  const exercise = state.current;
  if (!exercise) return;
  const code = editor.getValue();
  if (state.progress.code[exercise.name] === code) return;   // nothing new
  state.progress.code[exercise.name] = code;
  fetch("/api/save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: exercise.name, code }),
    keepalive: true,
  });
}

window.addEventListener("beforeunload", saveNow);

// -------------------------------------------------------------- running --

async function runCode() {
  const exercise = state.current;
  const button = $("run");
  if (button.disabled) return;
  button.disabled = true;
  $("run-status").textContent = "Running…";
  $("run-status").className = "run-status";

  const code = editor.getValue();
  state.progress.code[exercise.name] = code;
  let outcome;
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: exercise.name, code }),
    });
    outcome = await response.json();
  } catch (error) {
    $("run-status").textContent = "Could not reach the app. Is python app.py still running?";
    $("run-status").className = "run-status fail";
    button.disabled = false;
    return;
  }
  button.disabled = false;
  if (exercise !== state.current) return;     // you switched exercise meanwhile

  showResults(exercise, outcome);
  state.progress.solved = outcome.solved;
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
    statusLine.textContent = `All ${exercise.tests.length} tests passed ✓`;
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
    $("spoiler-yes").addEventListener("click", () => showSpoiler(exercise, kind));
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
      lines.map((l) => `<tr><td class="line">${highlightPython(l.code).replace(/\n $/, "")}</td>` +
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
