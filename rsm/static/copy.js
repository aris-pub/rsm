// copy.js
//
// Copying from a page. The browser's own copy drops typeset math (MathJax
// draws its characters with CSS) and keeps text that RSM draws around blocks.
// RSM handles the copy event instead and puts plain text on the clipboard:
// inline math as $latex$, display math on lines of its own between $$ without
// its number, notation as the reader sees it, and a blank line between blocks.
// A formula that the selection touches is copied whole. Text fields keep the
// browser's own copy.

import { getNotationMacros } from "./notation.js";

let bound = false;

export function setup() {
  if (bound) return;
  bound = true;
  document.addEventListener("copy", onCopy);
}

// Handrail zones, buttons and other parts that RSM draws around the text.
const CHROME = [
  ".hr-collapse-zone",
  ".hr-menu-zone",
  ".hr-border-zone",
  ".hr-spacer-zone",
  ".hr-info-zone",
  ".math-preamble",
  ".stepnum-runin",
  "button",
  "svg",
  "script",
  "style",
  "template",
  "mjx-assistive-mml",
  ".rsm-minimap",
  ".rail-strip",
  ".tooltip-pin",
  ".ref-pin",
  "[aria-hidden='true']",
].join(",");

const BLOCK_DISPLAYS = new Set([
  "block",
  "flex",
  "grid",
  "list-item",
  "table",
  "table-row",
  "flow-root",
]);

function inTextField(node) {
  const el = node.nodeType === 1 ? node : node.parentElement;
  return !!(el && el.closest("input, textarea, [contenteditable]:not([contenteditable='false'])"));
}

function onCopy(ev) {
  const sel = document.getSelection();
  if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return;
  const active = document.activeElement;
  if (active && active.matches && active.matches("input, textarea")) return;
  const range = sel.getRangeAt(0);
  if (inTextField(range.commonAncestorContainer)) return;
  let text;
  try {
    text = textOf(range);
  } catch (err) {
    console.error("Copying as plain text FAILED!", err);
    return;
  }
  if (!text || !ev.clipboardData) return;
  ev.clipboardData.setData("text/plain", text);
  ev.preventDefault();
}

// The selection as plain text. Parts are collected as words and breaks: a
// break between blocks becomes a blank line, and runs of breaks and spaces
// collapse as they do on the page.
function textOf(range) {
  const out = [];
  const root = range.commonAncestorContainer;
  const start = root.nodeType === 1 ? root : root.parentElement;
  const mathAround = start && start.closest("span.math, div.mathblock");
  if (mathAround) {
    emitMath(mathAround, out);
    return finish(out);
  }
  walk(root, range, out);
  return finish(out);
}

function walk(node, range, out) {
  if (node.nodeType === 3) {
    if (!range.intersectsNode(node)) return;
    let s = node.textContent;
    if (node === range.endContainer) s = s.slice(0, range.endOffset);
    if (node === range.startContainer) s = s.slice(range.startOffset);
    if (s) out.push({ text: s, pre: preformatted(node.parentElement) });
    return;
  }
  if (node.nodeType !== 1) return;
  const el = node;
  if (!range.intersectsNode(el)) return;
  if (el.matches(CHROME)) return;
  // Hidden parts are not copied, as with the browser's own copy.
  if (getComputedStyle(el).display === "none") return;
  if (el.matches("span.math, div.mathblock")) {
    emitMath(el, out);
    return;
  }
  const block = isBlock(el);
  if (block) out.push({ brk: true });
  const cell = getComputedStyle(el).display === "table-cell";
  for (const child of el.childNodes) walk(child, range, out);
  if (cell) out.push({ text: "\t", pre: true });
  if (block) out.push({ brk: true });
}

function isBlock(el) {
  return BLOCK_DISPLAYS.has(getComputedStyle(el).display);
}

function preformatted(el) {
  if (!el) return false;
  const ws = getComputedStyle(el).whiteSpace;
  return ws === "pre" || ws === "pre-wrap" || ws === "break-spaces";
}

function emitMath(el, out) {
  const latex = expandNotation(latexOf(el));
  if (el.matches("div.mathblock")) {
    out.push({ brk: true });
    out.push({ text: "$$" + latex + "$$", pre: true });
    out.push({ brk: true });
  } else {
    out.push({ text: "$" + latex + "$", pre: true });
  }
}

function latexOf(el) {
  if (el.dataset.latex !== undefined) return el.dataset.latex.trim();
  // Not typeset yet: the element still holds its source.
  return el.textContent
    .trim()
    .replace(/^\\\(|\\\)$/g, "")
    .replace(/^\$\$|\$\$$/g, "")
    .trim();
}

function finish(parts) {
  const paras = [];
  let cur = "";
  for (const p of parts) {
    if (p.brk) {
      if (cur.trim()) paras.push(cur);
      cur = "";
    } else if (p.pre) {
      cur += p.text;
    } else {
      cur += p.text.replace(/\s+/g, " ");
    }
  }
  if (cur.trim()) paras.push(cur);
  return paras
    .map((s) => s.replace(/^[ \t\n]+|[ \t\n]+$/g, ""))
    .filter(Boolean)
    .join("\n\n");
}

// Notation macros written out as the reader sees them now, so that the copied
// LaTeX works outside the page.
function expandNotation(latex) {
  const macros = getNotationMacros();
  const names = Object.keys(macros).sort((a, b) => b.length - a.length);
  if (!names.length) return latex;
  for (let pass = 0; pass < 10; pass++) {
    let changed = false;
    for (const name of names) {
      const value = macros[name];
      const n = arity(value);
      let i = 0;
      let res = "";
      while (i < latex.length) {
        const at = latex.indexOf(name, i);
        if (at < 0) break;
        const after = latex[at + name.length];
        if (after && /[a-zA-Z]/.test(after)) {
          res += latex.slice(i, at + name.length);
          i = at + name.length;
          continue;
        }
        let j = at + name.length;
        const args = [];
        for (let k = 0; k < n; k++) {
          const a = readArg(latex, j);
          if (!a) break;
          args.push(a.arg);
          j = a.end;
        }
        let body = value;
        args.forEach((a, k) => {
          body = body.split("#" + (k + 1)).join(a);
        });
        // Braces keep a value of several tokens together, as before ^ or _.
        const single = /^(\\[a-zA-Z]+|\\.|.)$/.test(body);
        res += latex.slice(i, at) + (single ? body : "{" + body + "}");
        i = j;
        changed = true;
      }
      latex = res + latex.slice(i);
    }
    if (!changed) break;
  }
  return latex;
}

function arity(value) {
  const m = value.match(/#[1-9]/g);
  return m ? Math.max(...m.map((s) => +s[1])) : 0;
}

function readArg(s, i) {
  while (s[i] === " ") i++;
  if (s[i] === "{") {
    let depth = 0;
    for (let j = i; j < s.length; j++) {
      if (s[j] === "{") depth++;
      else if (s[j] === "}" && --depth === 0) return { arg: s.slice(i + 1, j), end: j + 1 };
    }
    return null;
  }
  if (s[i] === "\\") {
    const m = s.slice(i).match(/^\\[a-zA-Z]+|^\\./);
    return m ? { arg: m[0], end: i + m[0].length } : null;
  }
  return i < s.length ? { arg: s[i], end: i + 1 } : null;
}
