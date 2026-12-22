// highlights.js
//
// Reader highlights. Selecting text shows a row of five colors above the
// selection, and a color makes a highlight. The key m makes one in the last
// color used. Clicking a highlight shows the row again with its color ringed
// and a trash can that removes it, and m on a highlight removes it. Escape closes
// the row. On a phone the row takes the place of the bottom bar's buttons.
//
// Clicking or tapping a highlight also selects its words with the browser's
// selection. While the row is open, the highlight follows the selection:
// Shift+click, Shift and the arrow keys, or a phone's selection handles change
// its words. A new selection made elsewhere, where both ends move at once,
// ends the change and gets the row for a new highlight. The change is saved
// when the row closes, and the selection is then removed.
//
// A highlight is saved as two points, each a block's data-source-start and an
// offset into that block's text, plus the highlighted text. Offsets count
// characters of text, and each formula counts as one, so a formula is always
// highlighted whole. On a built page the highlights are saved in localStorage
// for the page's path. A highlight whose block or text is gone after a rebuild
// is deleted.
//
// A host page such as Studio stores the highlights itself. It passes them to
// onload as `highlights`, and RSM then never reads or writes them in
// localStorage. A given highlight whose block or text is gone is not drawn,
// and no event fires for it, so the host keeps it. Each highlight made, recolored,
// moved to other words or removed fires "rsm:highlight" on main, with the
// detail { action, highlight }, so that the host can save that one change.
//
// Highlights are drawn as <mark> elements around runs of text and around
// inline formulas. A displayed equation gets data-hl-color, and CSS colors its
// formula. Highlights are drawn in the order they were made, so a newer one
// sits inside an older one and covers the overlap.
//
// Pinned blocks, reference tooltips and the blocks in the proof State view
// are copies of the paper, and they show the same highlights. A highlight made, recolored or removed
// in a copy changes the paper and every copy. A tooltip stays open while its
// text is selected or the row acts on it (tooltips.js asks holds()).
//
// Off switch: data-highlights="false" on main (rsm build --no-highlights).

import { isPhone } from "./phone.js";
import { LONG_PRESS_MS, pressIsSpent } from "./touch.js";
import { carryPaperLook } from "./paperlook.js";

const COLORS = ["yellow", "green", "blue", "pink", "purple"];
const STORE_PREFIX = "rsm-highlights:";
const LAST_KEY = "rsm-highlight-color";
const SHOW_DELAY_MS = 150;
const GAP_PX = 8;
const EDGE_PX = 8;

// Parts of a block that RSM draws around its text. They are never part of a
// highlight and do not count toward offsets.
const CHROME = [
  ".hr-collapse-zone",
  ".hr-menu-zone",
  ".hr-border-zone",
  ".hr-spacer-zone",
  ".hr-info-zone",
  ".stepnum-runin",
  ".math-preamble",
  "button",
  "svg",
  "script",
  "style",
  "template",
  ".rsm-minimap",
  ".rail-strip",
  ".rsm-hl-row",
].join(",");

// Parts of the page outside the paper itself.
const COPIES = ".proof-rail, .tooltipster-base, .rsm-minimap, .rail-strip";
// The copies that show highlights and take new ones: a pinned block, a
// tooltip, and a block copied into the proof State view (data-hl-copy). The
// pin control in a tooltip also carries data-pin-target.
const COPY_ROOTS = ".tooltipster-base, [data-pin-target]:not(.ref-pin), [data-hl-copy]";

const MATH = "span.math, div.mathblock";

let main = null;
let list = [];
// Whether the host page gave the highlights and stores them.
let hosted = false;
let lastColor = "yellow";
let row = null;
// What the open row acts on: { kind: "select", root } or { kind: "edit", id,
// root }, where root is main or the copy that holds the text.
let rowFor = null;
let showTimer = null;
// The selection that the open row acts on, as { range, root }. A tap on the
// row can clear the page's selection on a phone before the click arrives.
let selected = null;
let rowPressed = false;
let pointerDown = false;
let dismissed = false;
// The highlight whose words follow the selection while its row is open:
// { id, root, before, ends }. before holds its points when the row opened,
// and ends the selection's two ends, as keys, after the last change.
let editing = null;
let touchStartAt = 0;
let touchMoved = false;
// The click that follows a tap that already opened a highlight's row.
let skipClick = false;
let bound = false;
let copyWatch = null;
const pendingCopies = new Set();
let flushQueued = false;

export function setup(root = document, { highlights } = {}) {
  const m = root.querySelector("main.manuscriptwrapper");
  if (!m || m.getAttribute("data-highlights") === "false") {
    main = null;
    return;
  }
  main = m;
  closeRow();
  try {
    lastColor = localStorage.getItem(LAST_KEY) || "yellow";
  } catch (e) {
    lastColor = "yellow";
  }
  if (!COLORS.includes(lastColor)) lastColor = "yellow";
  hosted = Array.isArray(highlights);
  list = hosted ? highlights.filter(valid).map((h) => structuredClone(h)) : load();
  renderAll();
  bind();
}

// ---------------------------------------------------------------------------
// Storage

function storeKey() {
  return STORE_PREFIX + location.pathname;
}

function load() {
  try {
    const raw = JSON.parse(localStorage.getItem(storeKey()) || "[]");
    return Array.isArray(raw) ? raw.filter(valid) : [];
  } catch (e) {
    return [];
  }
}

function save() {
  if (hosted) return;
  try {
    if (list.length) localStorage.setItem(storeKey(), JSON.stringify(list));
    else localStorage.removeItem(storeKey());
  } catch (e) {
    // localStorage unavailable: highlights last for this visit only.
  }
}

function validPoint(p) {
  return !!p && typeof p.src === "string" && Number.isInteger(p.offset);
}

function valid(h) {
  return (
    !!h &&
    typeof h.id === "string" &&
    COLORS.includes(h.color) &&
    validPoint(h.start) && validPoint(h.end) &&
    typeof h.text === "string"
  );
}

function fireChange(action, h) {
  main.dispatchEvent(
    new CustomEvent("rsm:highlight", { bubbles: true, detail: { action, highlight: structuredClone(h) } }),
  );
}

function newId() {
  return "h" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
}

// ---------------------------------------------------------------------------
// Blocks, units and offsets

function inCopy(el) {
  return !!el.closest(COPIES);
}

// main for text in the paper, the copy for text in a pin or a tooltip, and
// null for text elsewhere.
function surfaceOf(node) {
  const el = closestEl(node);
  if (!el || !main) return null;
  if (el.closest(".rsm-hl-row, .rail-strip, .rsm-minimap")) return null;
  const copy = el.closest(COPY_ROOTS);
  if (copy) return copy;
  return main.contains(el) && !inCopy(el) ? main : null;
}

function ownedBy(el, root) {
  return root === main ? !inCopy(el) : el.closest(COPY_ROOTS) === root;
}

// The elements in root, root included, that match sel and belong to root.
function within(root, sel) {
  const found = [...root.querySelectorAll(sel)];
  if (root.matches(sel)) found.unshift(root);
  return found.filter((el) => ownedBy(el, root));
}

function isBlock(el) {
  return el.hasAttribute("data-source-start") && !el.matches("span") && !el.matches(MATH);
}

function blockOf(node, root) {
  let el = closestEl(node);
  while (el) {
    if (isBlock(el)) return el;
    if (el === root) break;
    el = el.parentElement;
  }
  return null;
}

// A copy can hold part of a block, such as a claim in the proof State view:
// a span with the source position of that part. Its frame is the paper's
// block, and base is the offset in that block where the part starts.
const PART = "span[data-source-start]:not(.math)";

function partsOf(root) {
  const parts = within(root, PART).filter((el) => !blockOf(el, root));
  return parts.filter((el) => !parts.some((o) => o !== el && o.contains(el)));
}

function paperPartOf(part) {
  const src = part.getAttribute("data-source-start");
  const found = within(main, `span[data-source-start="${src}"]`);
  return found.find((el) => el.className === part.className) || found[0] || null;
}

// Where a point in root counts from: { el, src, base }, or null.
function frameOf(node, root) {
  const block = blockOf(node, root);
  if (block) return { el: block, src: block.getAttribute("data-source-start"), base: 0 };
  if (root === main) return null;
  const part = closestEl(node).closest(PART);
  if (!part || !ownedBy(part, root)) return null;
  const paper = paperPartOf(part);
  const pb = paper && blockOf(paper, main);
  if (!pb) return null;
  return { el: part, src: pb.getAttribute("data-source-start"), base: offsetIn(pb, paper, 0, false) };
}

function findBlock(src, root) {
  const found = within(root, `[data-source-start="${src}"]`).filter(isBlock);
  // Nested blocks can start at the same place: the innermost one holds the text.
  return found.find((el) => !found.some((o) => o !== el && el.contains(o))) || null;
}

// The block's text as units in document order: text nodes, and formulas that
// count as one character each.
function unitsOf(block) {
  const out = [];
  let pos = 0;
  const visit = (node) => {
    if (node.nodeType === 3) {
      const len = node.textContent.length;
      if (len) out.push({ kind: "text", node, start: pos, len });
      pos += len;
      return;
    }
    if (node.nodeType !== 1) return;
    if (node !== block && node.matches(CHROME)) return;
    if (node.matches(MATH)) {
      out.push({ kind: "math", node, start: pos, len: 1 });
      pos += 1;
      return;
    }
    for (const c of node.childNodes) visit(c);
  };
  visit(block);
  return out;
}

function pointAtOrBefore(r, node, offset) {
  // r is collapsed at the point. 1 means (node, offset) is after the point.
  return r.comparePoint(node, offset);
}

function offsetIn(block, node, offset, isEnd) {
  const units = unitsOf(block);
  const here = document.createRange();
  here.setStart(node, offset);
  for (const u of units) {
    if (u.kind === "text" && u.node === node) return u.start + Math.min(offset, u.len);
    if (u.kind === "math" && u.node.contains(node)) return isEnd ? u.start + 1 : u.start;
    if (pointAtOrBefore(here, u.node, 0) >= 0) return u.start;
  }
  const last = units[units.length - 1];
  return last ? last.start + last.len : 0;
}

function pointIn(block, offset, isEnd) {
  const units = unitsOf(block);
  for (const u of units) {
    if (u.kind === "text") {
      const inside = isEnd ? offset <= u.start + u.len : offset < u.start + u.len;
      if (inside && offset >= u.start) return [u.node, offset - u.start];
    } else {
      if (!isEnd && offset === u.start) return before(u.node);
      if (isEnd && offset === u.start + 1) return after(u.node);
    }
  }
  const last = units[units.length - 1];
  if (!last) return null;
  return last.kind === "text" ? [last.node, last.len] : after(last.node);
}

function before(el) {
  return [el.parentNode, Array.prototype.indexOf.call(el.parentNode.childNodes, el)];
}

function after(el) {
  const [p, i] = before(el);
  return [p, i + 1];
}

// A selection widened so that a formula it touches is taken whole.
function widened(range) {
  const r = range.cloneRange();
  const startMath = closestEl(r.startContainer)?.closest(MATH);
  const endMath = closestEl(r.endContainer)?.closest(MATH);
  if (startMath) r.setStartBefore(startMath);
  if (endMath) r.setEndAfter(endMath);
  return r;
}

function closestEl(node) {
  return node && (node.nodeType === 1 ? node : node.parentElement);
}

function anchorOf(range, root) {
  const r = widened(range);
  const sf = frameOf(r.startContainer, root);
  const ef = frameOf(r.endContainer, root);
  if (!sf || !ef) return null;
  return {
    start: { src: sf.src, offset: sf.base + offsetIn(sf.el, r.startContainer, r.startOffset, false) },
    end: { src: ef.src, offset: ef.base + offsetIn(ef.el, r.endContainer, r.endOffset, true) },
  };
}

function rangeOf(h, root = main) {
  const sb = findBlock(h.start.src, root);
  const eb = findBlock(h.end.src, root);
  if (!sb || !eb) return null;
  const s = pointIn(sb, h.start.offset, false);
  const e = pointIn(eb, h.end.offset, true);
  if (!s || !e) return null;
  const r = document.createRange();
  r.setStart(...s);
  r.setEnd(...e);
  return r.collapsed ? null : r;
}

// The text of a range: words with spaces collapsed, and each formula as its
// LaTeX. It is saved with a highlight and compared on the next visit.
function textOf(range) {
  let out = "";
  const visit = (node) => {
    if (!range.intersectsNode(node)) return;
    if (node.nodeType === 3) {
      let s = node.textContent;
      if (node === range.endContainer) s = s.slice(0, range.endOffset);
      if (node === range.startContainer) s = s.slice(range.startOffset);
      out += s;
      return;
    }
    if (node.nodeType !== 1) return;
    if (node.matches(CHROME)) return;
    if (node.matches(MATH)) {
      const latex = (node.dataset.latex || "").trim();
      out += node.matches("div.mathblock") ? ` $$${latex}$$ ` : `$${latex}$`;
      return;
    }
    for (const c of node.childNodes) visit(c);
  };
  const root = range.commonAncestorContainer;
  if (root.nodeType === 3) visit(root);
  else for (const c of root.childNodes) visit(c);
  return out.replace(/\s+/g, " ").trim();
}

// ---------------------------------------------------------------------------
// Drawing

function clearMarks(root) {
  const parents = new Set();
  within(root, "mark.rsm-hl").forEach((m) => {
    parents.add(m.parentNode);
    m.replaceWith(...m.childNodes);
  });
  parents.forEach((p) => p.isConnected && p.normalize());
  within(root, ".mathblock[data-hl-id]").forEach((el) => {
    el.removeAttribute("data-hl-color");
    el.removeAttribute("data-hl-id");
    el.removeAttribute("data-minimap-mark");
  });
}

function renderAll() {
  if (!main) return;
  clearMarks(main);
  const kept = [];
  for (const h of list) {
    const r = rangeOf(h);
    if (!r || textOf(r) !== h.text) continue;
    draw(h, r, main);
    kept.push(h);
  }
  if (kept.length !== list.length) {
    list = kept;
    save();
  }
  for (const c of document.querySelectorAll(COPY_ROOTS)) renderCopy(c);
  if (copyWatch) copyWatch.takeRecords();
}

// A copy shows each highlight whose text it holds as the paper does. A copy
// never deletes a highlight: a copy may leave out part of a block.
function renderCopy(root) {
  clearMarks(root);
  const parts = partsOf(root);
  for (const h of list) {
    const r = rangeOf(h, root);
    if (r && textOf(r) === h.text) {
      draw(h, r, root);
      continue;
    }
    for (const part of parts) drawInPart(h, part, root);
  }
}

// The stretch of a highlight that falls in a part of a block, drawn when the
// part's text there is the paper's.
function drawInPart(h, part, root) {
  const paper = paperPartOf(part);
  const pb = paper && blockOf(paper, main);
  if (!pb) return;
  const src = pb.getAttribute("data-source-start");
  if (h.start.src !== src && h.end.src !== src) return;
  const base = offsetIn(pb, paper, 0, false);
  const units = unitsOf(part);
  const len = units.length ? units[units.length - 1].start + units[units.length - 1].len : 0;
  const from = Math.max(0, (h.start.src === src ? h.start.offset : 0) - base);
  const to = Math.min(len, (h.end.src === src ? h.end.offset : Infinity) - base);
  if (to <= from) return;
  const make = (el, a, b) => {
    const s = pointIn(el, a, false);
    const e = pointIn(el, b, true);
    if (!s || !e) return null;
    const r = document.createRange();
    r.setStart(...s);
    r.setEnd(...e);
    return r.collapsed ? null : r;
  };
  const inCopy = make(part, from, to);
  const inPaper = make(pb, base + from, base + to);
  if (inCopy && inPaper && textOf(inCopy) === textOf(inPaper)) draw(h, inCopy, root);
}

// Pins and tooltips are added to the page at any time, as copies of blocks
// that may already carry marks. Each new copy is drawn again from the list.
function watchCopies() {
  if (copyWatch) return;
  copyWatch = new MutationObserver((records) => {
    for (const rec of records) {
      for (const n of rec.addedNodes) {
        if (n.nodeType !== 1 || n.matches("mark.rsm-hl, .rsm-hl-row")) continue;
        const own = n.closest(COPY_ROOTS);
        if (own) pendingCopies.add(own);
        else n.querySelectorAll(COPY_ROOTS).forEach((c) => pendingCopies.add(c));
      }
    }
    if (pendingCopies.size && !flushQueued) {
      flushQueued = true;
      queueMicrotask(flushCopies);
    }
  });
  copyWatch.observe(document.body, { childList: true, subtree: true });
}

function flushCopies() {
  flushQueued = false;
  const roots = [...pendingCopies];
  pendingCopies.clear();
  if (!main) return;
  for (const r of roots) if (r.isConnected) renderCopy(r);
  copyWatch.takeRecords();
}

// Text nodes that only separate blocks hold no words of the paper.
const BLOCK_PARENTS = "div, section, main, ol, ul, table, thead, tbody, tr, figure";

function draw(h, range, root) {
  const pieces = [];
  const visit = (node) => {
    if (!range.intersectsNode(node)) return;
    if (node.nodeType === 3) {
      if (!node.textContent.trim() && node.parentElement.matches(BLOCK_PARENTS)) return;
      pieces.push(node);
      return;
    }
    if (node.nodeType !== 1) return;
    if (node.matches(CHROME)) return;
    if (node.matches(MATH)) {
      pieces.push(node);
      return;
    }
    for (const c of [...node.childNodes]) visit(c);
  };
  const top = range.commonAncestorContainer;
  if (top.nodeType === 3) visit(top);
  else for (const c of [...top.childNodes]) visit(c);

  const { startContainer: sc, startOffset: so, endContainer: ec, endOffset: eo } = range;
  const marks = [];
  for (let node of pieces) {
    if (node.nodeType === 3) {
      let end = node.textContent.length;
      if (node === ec) end = eo;
      if (node === sc && so > 0) {
        node = node.splitText(so);
        end -= so;
      }
      if (end <= 0) continue;
      if (end < node.textContent.length) node.splitText(end);
      marks.push(wrap(node, h));
    } else if (node.matches("div.mathblock")) {
      node.setAttribute("data-hl-color", h.color);
      node.setAttribute("data-hl-id", h.id);
    } else {
      marks.push(wrap(node, h));
    }
  }
  if (marks.length) {
    marks[0].classList.add("hl-first");
    marks[marks.length - 1].classList.add("hl-last");
  }
  // Only the paper's highlights get a dot on the minimap.
  if (root !== main) return;
  const first = marks[0] || within(main, `.mathblock[data-hl-id="${h.id}"]`)[0];
  if (first) first.setAttribute("data-minimap-mark", h.color);
}

function wrap(node, h) {
  const m = document.createElement("mark");
  m.className = "rsm-hl";
  m.dataset.color = h.color;
  m.dataset.hlId = h.id;
  node.parentNode.insertBefore(m, node);
  m.appendChild(node);
  return m;
}

// ---------------------------------------------------------------------------
// Actions

function create(range, color, root) {
  const a = anchorOf(range, root);
  if (!a) return;
  const h = { id: newId(), color, start: a.start, end: a.end, text: "", created: Date.now() };
  // The paper's text is saved, also for a highlight made in a copy.
  const r = rangeOf(h);
  if (!r) return;
  h.text = textOf(r);
  if (!h.text) return;
  list.push(h);
  remember(color);
  save();
  renderAll();
  fireChange("create", h);
}

function recolor(id, color) {
  const h = list.find((x) => x.id === id);
  if (!h) return;
  h.color = color;
  remember(color);
  save();
  renderAll();
  fireChange("recolor", h);
}

function remove(id) {
  const h = list.find((x) => x.id === id);
  if (!h) return;
  list = list.filter((x) => x !== h);
  save();
  renderAll();
  fireChange("remove", h);
}

// ---------------------------------------------------------------------------
// Changing a highlight's words

function samePoint(a, b) {
  return a.src === b.src && a.offset === b.offset;
}

// The range of a highlight's words in root, from its first piece to its last.
function marksRange(id, root) {
  const pieces = within(root, `mark.rsm-hl[data-hl-id="${id}"], .mathblock[data-hl-id="${id}"]`);
  if (!pieces.length) return null;
  const first = pieces[0];
  const last = pieces[pieces.length - 1];
  const r = document.createRange();
  if (first.matches("mark")) r.setStart(first, 0);
  else r.setStartBefore(first);
  if (last.matches("mark")) r.setEnd(last, last.childNodes.length);
  else r.setEndAfter(last);
  return r;
}

// A point of the selection as a key that stays the same when the marks
// around it are drawn again.
function pointKey(node, offset, root) {
  if (!node) return null;
  const f = frameOf(node, root);
  return f ? f.src + ":" + (f.base + offsetIn(f.el, node, offset, false)) : null;
}

function endsOf(sel, root) {
  return [pointKey(sel.anchorNode, sel.anchorOffset, root), pointKey(sel.focusNode, sel.focusOffset, root)];
}

function isBackward(sel) {
  const r = document.createRange();
  r.setStart(sel.anchorNode, sel.anchorOffset);
  return r.comparePoint(sel.focusNode, sel.focusOffset) < 0;
}

// Selects the highlight's words in root. Chrome on Android shows its own
// handles for this selection only when it is set during touchend, with
// removeAllRanges and addRange.
function selectWords(id, root) {
  const r = marksRange(id, root);
  if (!r) return;
  const sel = document.getSelection();
  sel.removeAllRanges();
  sel.addRange(r);
  if (editing) editing.ends = endsOf(sel, root);
}

function startEdit(id, root, mark) {
  const h = list.find((x) => x.id === id);
  if (!h) return;
  if (editing && editing.id !== id) finishEdit();
  if (!editing) editing = { id, root, before: { start: { ...h.start }, end: { ...h.end } }, ends: [] };
  editing.root = root;
  focusBefore = document.activeElement;
  openRow({ kind: "edit", id, root }, rectOf(id, root) || mark.getBoundingClientRect());
  selectWords(id, root);
}

// Saves the highlight when its words changed, and removes the selection that
// the page set unless clear is false.
function finishEdit(clear = true) {
  if (!editing) return;
  // selectionchange arrives as a task of its own, and Chrome runs input
  // first, so a key or click can end the edit before the last change of the
  // selection has been seen. The highlight takes that change now.
  follow(true);
  if (!editing) return;
  const { id, before } = editing;
  editing = null;
  const h = list.find((x) => x.id === id);
  if (h && (!samePoint(h.start, before.start) || !samePoint(h.end, before.end))) {
    save();
    fireChange("move", h);
  }
  if (clear) document.getSelection().removeAllRanges();
}

// The highlight takes the words of the selection. A selection that is empty,
// or lies outside the highlight's surface, leaves its words as they are.
// closing is true while the edit ends: a new selection then changes nothing.
function follow(closing = false) {
  const sel = document.getSelection();
  const now = currentSelection();
  if (!now || now.root !== editing.root) return;
  const h = list.find((x) => x.id === editing.id);
  if (!h) return;
  const ends = endsOf(sel, now.root);
  if (!ends.some((k) => k && editing.ends.includes(k))) {
    if (closing) return;
    // Both ends moved at once: this is a new selection, not a change of
    // the highlight's words.
    finishEdit(false);
    closeRow();
    onSelectionChange();
    return;
  }
  const a = anchorOf(now.range, now.root);
  if (!a) return;
  if (samePoint(a.start, h.start) && samePoint(a.end, h.end)) {
    editing.ends = ends;
    return;
  }
  const r = rangeOf({ start: a.start, end: a.end });
  const text = r && textOf(r);
  if (!text) return;
  const backward = isBackward(sel);
  h.start = a.start;
  h.end = a.end;
  h.text = text;
  renderAll();
  // Drawing the marks again moves the text that the selection points into,
  // so the selection is set again, on the new marks.
  const nr = marksRange(h.id, now.root);
  if (nr) {
    const s = [nr.startContainer, nr.startOffset];
    const e = [nr.endContainer, nr.endOffset];
    if (backward) sel.setBaseAndExtent(...e, ...s);
    else sel.setBaseAndExtent(...s, ...e);
  }
  editing.ends = endsOf(sel, now.root);
  if (!closing) replace();
}

function remember(color) {
  lastColor = color;
  try {
    localStorage.setItem(LAST_KEY, color);
  } catch (e) {
    // the last color lasts for this visit only
  }
}

// ---------------------------------------------------------------------------
// Selection

// The page's selection as { range, root }, when it lies in the paper or in one
// copy.
function currentSelection() {
  const sel = document.getSelection();
  if (!main || !sel || sel.rangeCount === 0 || sel.isCollapsed) return null;
  const range = sel.getRangeAt(0);
  const root = surfaceOf(range.startContainer);
  if (!root || surfaceOf(range.endContainer) !== root) return null;
  if (closestEl(range.startContainer).closest("input, textarea, [contenteditable]")) return null;
  if (!frameOf(range.startContainer, root) || !frameOf(range.endContainer, root)) return null;
  if (!range.toString().trim() && !closestEl(range.commonAncestorContainer).closest(MATH)) {
    if (!range.cloneContents().querySelector(MATH)) return null;
  }
  return { range, root };
}

// The highlight that a selection lies inside, if the selection lies inside one.
function highlightAround(range) {
  const marks = (node) => {
    const el = closestEl(node);
    const m = el && el.closest("mark.rsm-hl");
    return m ? m.dataset.hlId : null;
  };
  const a = marks(range.startContainer);
  const b = marks(range.endContainer);
  return a && a === b ? a : null;
}

function onSelectionChange() {
  clearTimeout(showTimer);
  dismissed = false;
  if (editing) {
    follow();
    return;
  }
  if (rowFor && rowFor.kind === "edit") return;
  showTimer = setTimeout(() => {
    if (pointerDown || dismissed) return;
    const now = currentSelection();
    if (now) {
      selected = { range: now.range.cloneRange(), root: now.root };
      openRow({ kind: "select", root: now.root }, now.range.getBoundingClientRect());
    } else if (rowFor && rowFor.kind === "select" && !rowPressed) {
      closeRow();
    }
  }, SHOW_DELAY_MS);
}

// ---------------------------------------------------------------------------
// The row

function buildRow() {
  const el = document.createElement("div");
  el.className = "rsm-hl-row";
  el.setAttribute("role", "toolbar");
  el.setAttribute("aria-label", "Highlight");
  el.innerHTML =
    COLORS.map(
      (c) =>
        `<button type="button" class="rsm-hl-swatch" data-color="${c}" aria-label="Highlight ${c}" aria-pressed="false" tabindex="-1"></button>`,
    ).join("") +
    '<span class="rsm-hl-divider" aria-hidden="true"></span>' +
    '<button type="button" class="rsm-hl-remove" aria-label="Remove highlight" tabindex="-1">' +
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M4 7l16 0"/><path d="M10 11l0 6"/><path d="M14 11l0 6"/>' +
    '<path d="M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2 -2l1 -12"/>' +
    '<path d="M9 7v-3a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v3"/></svg>' +
    "</button>";
  // Keep the selection: a press on the row must not move focus or clear it.
  el.addEventListener("pointerdown", (ev) => {
    ev.preventDefault();
    rowPressed = true;
  });
  el.addEventListener("pointercancel", () => (rowPressed = false));
  el.addEventListener("mousedown", (ev) => ev.preventDefault());
  el.addEventListener("click", onRowClick);
  el.addEventListener("keydown", onRowKey);
  carryPaperLook(el);
  document.body.appendChild(el);
  return el;
}

// The phone's bottom bar, when the page has one.
function bar() {
  if (!main || !isPhone(main)) return null;
  return main.querySelector(":scope > .rail-strip");
}

function openRow(what, rect) {
  if (!row || !row.isConnected) row = buildRow();
  const host = bar() || document.body;
  if (row.parentNode !== host) host.appendChild(row);
  rowFor = what;
  const editing = what.kind === "edit";
  const current = editing ? list.find((h) => h.id === what.id)?.color : null;
  row.classList.toggle("is-editing", editing);
  row.querySelectorAll(".rsm-hl-swatch").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.color === current));
  });
  row.hidden = false;
  row.classList.add("is-open");
  if (host === document.body) place(rect);
  else row.style.left = row.style.top = "";
}

function closeRow() {
  finishEdit();
  rowFor = null;
  selected = null;
  rowPressed = false;
  if (!row) return;
  row.classList.remove("is-open");
  row.hidden = true;
}

// Above the text, or below it when there is no room above, kept inside the
// window. A selection is not an element, so CSS cannot place the row against
// it (until anchor positioning, rsm-7ave).
function place(rect) {
  const w = row.offsetWidth;
  const h = row.offsetHeight;
  let top = rect.top - h - GAP_PX;
  if (top < EDGE_PX) top = rect.bottom + GAP_PX;
  let left = rect.left + rect.width / 2 - w / 2;
  left = Math.max(EDGE_PX, Math.min(left, window.innerWidth - w - EDGE_PX));
  row.style.left = left + window.scrollX + "px";
  row.style.top = top + window.scrollY + "px";
}

function replace() {
  if (!rowFor || !row || row.hidden) return;
  const host = bar() || document.body;
  if (row.parentNode !== host) {
    closeRow();
    return;
  }
  if (host !== document.body) return;
  if (rowFor.kind === "select") {
    const now = currentSelection();
    if (now) place(now.range.getBoundingClientRect());
    else closeRow();
  } else {
    const rect = rectOf(rowFor.id, rowFor.root);
    if (rect) place(rect);
    else closeRow();
  }
}

function onRowClick(ev) {
  const sw = ev.target.closest(".rsm-hl-swatch");
  const rm = ev.target.closest(".rsm-hl-remove");
  if (!sw && !rm) return;
  const what = rowFor;
  if (!what) return;
  if (what.kind === "select") {
    const now = currentSelection() || (selected && !selected.range.collapsed ? selected : null);
    if (now && sw) create(now.range, sw.dataset.color, now.root);
    document.getSelection().removeAllRanges();
  } else if (sw) {
    // The move is saved first, so that a host that applies the recolor to
    // its stored highlight already has the new words.
    finishEdit();
    recolor(what.id, sw.dataset.color);
  } else if (rm) {
    remove(what.id);
  }
  closeRow();
  returnFocus();
}

function rowButtons() {
  return [...row.querySelectorAll("button")].filter((b) => b.offsetParent !== null);
}

function onRowKey(ev) {
  const buttons = rowButtons();
  const i = buttons.indexOf(document.activeElement);
  if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
    const next = ev.key === "ArrowRight" ? Math.min(buttons.length - 1, i + 1) : Math.max(0, i - 1);
    buttons[next].focus();
    ev.preventDefault();
  } else if (ev.key === "Home" || ev.key === "End") {
    buttons[ev.key === "Home" ? 0 : buttons.length - 1].focus();
    ev.preventDefault();
  }
}

let focusBefore = null;

function returnFocus() {
  if (focusBefore && focusBefore.isConnected) focusBefore.focus({ preventScroll: true });
  focusBefore = null;
}

// ---------------------------------------------------------------------------
// Events

function ignoreKey(ev) {
  if (ev.metaKey || ev.ctrlKey || ev.altKey) return true;
  const t = ev.target;
  if (!t || t.nodeType !== 1) return false;
  if (t.isContentEditable) return true;
  return t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT";
}

function onKeyDown(ev) {
  if (!main) return;
  if (ev.key === "Escape") {
    if (row && !row.hidden) {
      const inRow = row.contains(document.activeElement);
      closeRow();
      dismissed = true;
      if (inRow) returnFocus();
    }
    return;
  }
  if (ev.key === "Tab" && !ev.shiftKey && row && !row.hidden && !row.contains(document.activeElement)) {
    focusBefore = document.activeElement;
    const first = rowButtons()[0];
    if (first) {
      first.focus();
      ev.preventDefault();
    }
    return;
  }
  if (ev.key !== "m" || ignoreKey(ev)) return;
  if (rowFor && rowFor.kind === "edit") {
    ev.preventDefault();
    remove(rowFor.id);
    closeRow();
    return;
  }
  const now = currentSelection();
  if (!now) return;
  ev.preventDefault();
  ev.stopPropagation();
  const around = highlightAround(now.range);
  if (around) remove(around);
  else create(now.range, lastColor, now.root);
  document.getSelection().removeAllRanges();
  closeRow();
}

function onClick(ev) {
  if (!main || ev.button !== 0) return;
  if (row && row.contains(ev.target)) return;
  if (skipClick) {
    skipClick = false;
    return;
  }
  const t = ev.target.nodeType === 1 ? ev.target : ev.target.parentElement;
  if (!t) return;
  const mark = t.closest("mark.rsm-hl, .mathblock[data-hl-id]");
  const root = mark && surfaceOf(mark);
  const sel = document.getSelection();
  const selecting = sel && !sel.isCollapsed;
  // A Shift+click changed the words of the highlight: its row stays open.
  if (editing && selecting && !t.closest("a")) return;
  if (!mark || !root || t.closest("a") || selecting) {
    if (rowFor && rowFor.kind === "edit") closeRow();
    return;
  }
  startEdit(mark.dataset.hlId, root, mark);
}

// A tap on a highlight selects its words when the finger lifts, the only
// time at which Chrome on Android shows its own handles for a selection that
// a script sets. A long press, a press that became a scroll, and a tap made
// while other text is selected leave the highlight alone, as a click does.
function onTouchEnd(ev) {
  if (!main || touchMoved || ev.touches.length) return;
  if (ev.timeStamp - touchStartAt > LONG_PRESS_MS || pressIsSpent()) return;
  if (row && row.contains(ev.target)) return;
  const t = ev.target.nodeType === 1 ? ev.target : ev.target.parentElement;
  const mark = t && t.closest("mark.rsm-hl, .mathblock[data-hl-id]");
  const root = mark && surfaceOf(mark);
  if (!mark || !root || t.closest("a")) return;
  const sel = document.getSelection();
  if (!editing && sel && !sel.isCollapsed) return;
  startEdit(mark.dataset.hlId, root, mark);
  skipClick = true;
}

// The box around a whole highlight in root, from its first piece to its last.
function rectOf(id, root) {
  if (!main || !root || !root.isConnected) return null;
  const pieces = within(root, `mark.rsm-hl[data-hl-id="${id}"], .mathblock[data-hl-id="${id}"]`);
  if (!pieces.length) return null;
  const r = document.createRange();
  r.setStartBefore(pieces[0]);
  r.setEndAfter(pieces[pieces.length - 1]);
  return r.getBoundingClientRect();
}

// Whether the tooltip tip must stay open: its text is selected, or the row
// acts on it.
export function holds(tip) {
  if (!main || !tip) return false;
  const inTip = (root) => !!root && (root === tip || tip.contains(root));
  if (row && !row.hidden && rowFor && inTip(rowFor.root)) return true;
  const now = currentSelection();
  return !!now && !dismissed && inTip(now.root);
}

function bind() {
  watchCopies();
  if (bound) return;
  bound = true;
  document.addEventListener("selectionchange", onSelectionChange);
  document.addEventListener("pointerdown", (ev) => {
    skipClick = false;
    if (row && row.contains(ev.target)) return;
    pointerDown = true;
  }, true);
  document.addEventListener("pointerup", () => {
    pointerDown = false;
    onSelectionChange();
  }, true);
  document.addEventListener("pointercancel", () => {
    pointerDown = false;
    touchMoved = true;
    onSelectionChange();
  }, true);
  document.addEventListener("touchstart", (ev) => {
    touchStartAt = ev.timeStamp;
    touchMoved = false;
  }, { capture: true, passive: true });
  document.addEventListener("touchend", onTouchEnd, { passive: true });
  document.addEventListener("keydown", onKeyDown);
  document.addEventListener("click", onClick);
  document.addEventListener("scroll", replace, { capture: true, passive: true });
  window.addEventListener("resize", replace);
}
