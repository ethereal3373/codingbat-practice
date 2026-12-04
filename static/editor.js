/* ------------------------------------------------------------------
   editor.js - a small Python code editor, written for this app
   (no downloads, works offline).

   How it works: you type in a normal <textarea> whose text is invisible.
   Right under it there is a <pre> with the same text, colored.
   Every time the text changes we redraw the colored copy.

   Keys:
     Tab          inserts 4 spaces (or indents the selected lines)
     Shift+Tab    removes 4 spaces from the start of the line(s)
     Enter        keeps the indentation; adds 4 spaces after a line ending in ":"
     Backspace    inside the indentation, removes back to the previous 4-space step
     Ctrl+Enter   runs the code
   ------------------------------------------------------------------ */

const INDENT = "    ";   // 4 spaces

const PY_KEYWORDS = new Set((
  "False None True and as assert async await break class continue def del elif else " +
  "except finally for from global if import in is lambda nonlocal not or pass raise " +
  "return try while with yield").split(" "));

const PY_BUILTINS = new Set((
  "abs all any bool chr dict enumerate filter float input int isinstance len list map " +
  "max min ord print range reversed round set sorted str sum tuple type zip").split(" "));

// One regular expression that finds every piece of code we want to color.
// The order matters: comments and strings first.
const TOKEN_RE = new RegExp([
  /(#[^\n]*)/.source,                                                     // 1 comment
  /([rRbBfFuU]{0,2}(?:"""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)))/.source, // 2 triple-quoted string
  /([rRbBfFuU]{0,2}(?:"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?))/.source, // 3 string
  /(\b\d+(?:\.\d+)?\b)/.source,                                           // 4 number
  /([A-Za-z_]\w*)/.source,                                                // 5 word
].join("|"), "g");

function escapeHtml(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

/** Return the code as HTML with <span class="tok-..."> around colored parts. */
function highlightPython(code) {
  let html = "";
  let last = 0;
  let previousWord = "";
  TOKEN_RE.lastIndex = 0;
  let match;
  while ((match = TOKEN_RE.exec(code)) !== null) {
    html += escapeHtml(code.slice(last, match.index));
    const text = escapeHtml(match[0]);
    let kind = null;
    if (match[1]) kind = "comment";
    else if (match[2] || match[3]) kind = "string";
    else if (match[4]) kind = "number";
    else if (match[5]) {
      if (PY_KEYWORDS.has(match[5])) kind = "keyword";
      else if (previousWord === "def") kind = "def";
      else if (PY_BUILTINS.has(match[5])) kind = "builtin";
      previousWord = match[5];
    }
    html += kind ? `<span class="tok-${kind}">${text}</span>` : text;
    last = TOKEN_RE.lastIndex;
    if (match[0].length === 0) TOKEN_RE.lastIndex++;   // safety: never loop forever
  }
  html += escapeHtml(code.slice(last));
  // A final newline needs something after it, or the colored copy is one line shorter.
  return html + "\n ";
}

class CodeEditor {
  constructor({ textarea, highlight, gutter, onChange, onRun }) {
    this.ta = textarea;
    this.pre = highlight;
    this.gutter = gutter;
    this.onChange = onChange || (() => {});
    this.onRun = onRun || (() => {});

    this.ta.setAttribute("wrap", "off");
    this.ta.addEventListener("input", () => { this.redraw(); this.onChange(this.getValue()); });
    this.ta.addEventListener("keydown", (event) => this.handleKey(event));
    window.addEventListener("resize", () => this.redraw());
  }

  getValue() { return this.ta.value; }

  /** Replace all the text (used when you open another exercise). */
  setValue(text, cursorAt) {
    this.ta.value = text;
    const position = cursorAt === undefined ? text.length : cursorAt;
    this.ta.setSelectionRange(position, position);
    this.redraw();
  }

  focus() { this.ta.focus({ preventScroll: true }); }

  /** Recolor the text, update line numbers and resize to fit the code. */
  redraw() {
    this.pre.innerHTML = highlightPython(this.ta.value);
    const lineCount = this.ta.value.split("\n").length;
    let numbers = "";
    for (let i = 1; i <= lineCount; i++) numbers += i + "\n";
    this.gutter.textContent = numbers;

    // Grow the textarea so it shows all the code (the page scrolls, not the box).
    this.ta.style.height = "auto";
    this.ta.style.width = "100%";
    this.ta.style.height = this.ta.scrollHeight + "px";
    if (this.ta.scrollWidth > this.ta.clientWidth) {
      this.ta.style.width = this.ta.scrollWidth + "px";
    }
    this.pre.style.width = this.ta.style.width;
    this.pre.style.height = this.ta.style.height;
  }

  /** Insert text at the cursor in a way that Ctrl+Z can undo. */
  insert(text) {
    const done = text === "" ? document.execCommand("delete") : document.execCommand("insertText", false, text);
    if (!done) {
      // Fallback for browsers without execCommand (undo may not work there).
      const { selectionStart: start, selectionEnd: end, value } = this.ta;
      this.ta.value = value.slice(0, start) + text + value.slice(end);
      this.ta.setSelectionRange(start + text.length, start + text.length);
      this.ta.dispatchEvent(new Event("input"));
    }
  }

  /** Change every line touched by the selection with `change(line)`. */
  changeSelectedLines(change) {
    const { value, selectionStart, selectionEnd } = this.ta;
    const blockStart = value.lastIndexOf("\n", selectionStart - 1) + 1;
    let blockEnd = value.indexOf("\n", selectionEnd);
    if (blockEnd === -1) blockEnd = value.length;
    const oldBlock = value.slice(blockStart, blockEnd);
    const newBlock = oldBlock.split("\n").map(change).join("\n");
    if (newBlock === oldBlock) return;
    this.ta.setSelectionRange(blockStart, blockEnd);
    this.insert(newBlock);
    this.ta.setSelectionRange(blockStart, blockStart + newBlock.length);
  }

  handleKey(event) {
    const { value, selectionStart: start, selectionEnd: end } = this.ta;
    const lineStart = value.lastIndexOf("\n", start - 1) + 1;
    const beforeCursor = value.slice(lineStart, start);
    const multiLine = value.slice(start, end).includes("\n");

    // Ctrl+Enter (or Cmd+Enter): run the code.
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      this.onRun();
      return;
    }

    if (event.key === "Tab" && !event.ctrlKey && !event.altKey) {
      event.preventDefault();
      if (event.shiftKey) {
        // Remove up to 4 spaces at the start of each selected line.
        this.changeSelectedLines((line) => line.replace(/^ {1,4}/, ""));
      } else if (multiLine) {
        this.changeSelectedLines((line) => INDENT + line);
      } else {
        this.insert(INDENT);
      }
      return;
    }

    if (event.key === "Enter" && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      let indent = beforeCursor.match(/^ */)[0];
      const trimmed = beforeCursor.trim();
      if (trimmed.endsWith(":")) {
        indent += INDENT;                         // a new block starts
      } else if (/^(return|pass|break|continue|raise)\b/.test(trimmed)) {
        indent = indent.slice(INDENT.length);     // the block usually ends here
      }
      this.insert("\n" + indent);
      return;
    }

    if (event.key === "Backspace" && start === end && start > lineStart &&
        /^ +$/.test(beforeCursor)) {
      // In the indentation: go back to the previous multiple of 4 spaces.
      event.preventDefault();
      const remove = ((beforeCursor.length - 1) % INDENT.length) + 1;
      this.ta.setSelectionRange(start - remove, start);
      this.insert("");
      return;
    }
  }
}
