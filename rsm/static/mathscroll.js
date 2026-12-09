// mathscroll.js
//
// Display math that does not fit its room (rsm-cwm). Each step applies only if
// the ones before it did not make the equation fit:
//
// 1. A numbered equation's number moves under it: the block gets
//    math-number-under, and the content zone reaches into the number column,
//    as far as braiid.css gives it (the number's cell and the info zone's
//    padding).
// 2. The math shrinks to fit, never below --math-fit-floor: --math-fit on the
//    block multiplies MathJax's own size. The text around it keeps its size.
// 3. The equation scrolls inside its content zone. math-more-start and
//    math-more-end say on which sides it continues, and braiid.css draws a soft
//    shadow on those sides.
//
// Print measures again for the paper and shrinks with no floor, since paper
// cannot scroll.
//
// A calc (rsm-12c) has a scroll box for each row. Each row is treated as an
// equation whose number is its info cell (its reason mark, and on the first
// row the calc's number too): a row that does not fit beside its cell gets
// math-number-under, and the cell moves under the row. Then the calc shrinks
// as a whole, to what its widest row needs, never below the floor.
//
// braiid.css does the layout. This file only measures and sets that state.
//
// Every measurement uses the width of the equation at scale 1 (its width now
// with the current scale divided out) and the room that it has with its number
// beside it, which the move does not change. The width is not exactly
// proportional to the scale, so the next measurement can give a slightly
// different scale. A scale that is nearly right is therefore kept, and any other
// scale is computed from the width at scale 1, or the page could change size on
// every frame (rsm-ziuc).
//
// While a zone overflows, it gets tabindex=0, a role and a label, so keyboard
// users can Tab to it and scroll it with the arrow keys. Zones that fit get none
// of these, so equations that fit add no Tab stop. The box around a table
// (table-scroll) and the pre of a code block are treated the same way, without
// the shadow.

import { mathIdle } from './libraries.js';

const BLOCKS = '.mathblock, .calc';
// The formula of a calc row is inline math in the paragraph of the row.
const ROW_ZONE = '.hr-content-zone > .statement > .paragraph > .hr-content-zone';
const ROW = `.step > ${ROW_ZONE}`;
const ZONES = `.mathblock > .hr-content-zone, .calc > .hr-content-zone > ${ROW}`;
const TABLES = '.table-scroll';
// A tooltip copies only the inside of a code block, without the codeblock class.
const CODE = '.codeblock pre, .tooltipster-base pre';
// Boxes that take their name from their caption.
const CAPTIONED = `${TABLES}, ${CODE}`;
const SCROLLERS = `${ZONES}, ${CAPTIONED}`;
// Below this many CSS pixels, a difference in width is rounding.
const SLACK = 0.5;
// A scale is kept if the new one is closer to it than this and the formula fits.
// In Chromium, a width with its scale divided out differs by up to 0.0023 of
// itself between scales 0.8 and 1, and rounding the scale down adds 0.001.
const TOLERANCE = 0.004;
// How many times a scale may go down by 0.001 to fit. The limit matters only if
// something other than the scale keeps a zone from fitting.
const MAX_ROUNDS = 10;

let observer = null;
const observed = new Set();
let listening = false;
let scheduled = false;
const printing = window.matchMedia('print');

export function zoneOverflows(zone) {
  return zone.scrollWidth > zone.clientWidth;
}

function label(zone) {
  if (zone.matches(CAPTIONED)) {
    const table = zone.matches(TABLES);
    const box = table ? zone.parentElement : zone.closest('.codeblock') || zone.closest('.hr')?.parentElement;
    const caption = box?.querySelector(':scope > figcaption .label');
    const name = caption ? caption.textContent.replace(/\s+/g, ' ').trim().replace(/\.$/, '') : '';
    return `${name || (table ? 'Table' : 'Code Block')}, scrolls horizontally`;
  }
  // A calc's number sits in the info zone of its first row.
  const number = zone.parentElement?.matches('.mathblock')
    ? zone.parentElement.querySelector(':scope > .hr-info-zone .eqn-number')
    : zone.closest('.calc')?.querySelector(':scope > .hr-content-zone > .step > .hr-info-zone .eqn-number');
  const text = number ? number.textContent.trim() : '';
  return text ? `Equation ${text}, scrolls horizontally` : 'Equation, scrolls horizontally';
}

// Whether the label of a box contains a number of the box itself. Each caption
// and equation number is used once. The other rows of a calc have the number of
// its first row.
function numbered(zone) {
  if (zone.matches(CAPTIONED)) return /\d/.test(label(zone));
  const el = zone.parentElement?.matches('.mathblock') ? zone.parentElement : zone.closest('.step');
  return Boolean(el?.querySelector(':scope > .hr-info-zone .eqn-number'));
}

// A region is a landmark, and landmarks need different names (rsm-zyse). So only
// a box in the text whose name is its own is a region. A tooltip or a pin has a
// copy of it, with the same name. A :blockname: can contain a number, so two
// tables or code blocks can have the same name.
function role(zone) {
  if (!zone.closest('.manuscript') || !numbered(zone)) return 'group';
  if (!zone.matches(CAPTIONED)) return 'region';
  const name = label(zone);
  const same = [...document.querySelectorAll(`.manuscript :is(${CAPTIONED})`)].filter((z) => label(z) === name);
  return same.length > 1 ? 'group' : 'region';
}

function shadow(zone) {
  const end = zone.scrollWidth - zone.clientWidth;
  zone.classList.toggle('math-more-start', end > 0 && zone.scrollLeft > SLACK);
  zone.classList.toggle('math-more-end', end > 0 && zone.scrollLeft < end - SLACK);
}

function update(zone) {
  if (zoneOverflows(zone)) {
    zone.setAttribute('tabindex', '0');
    zone.setAttribute('role', role(zone));
    zone.setAttribute('aria-label', label(zone));
  } else {
    zone.removeAttribute('tabindex');
    zone.removeAttribute('role');
    zone.removeAttribute('aria-label');
  }
  if (zone.matches(ZONES)) shadow(zone);
}

// A pin is drawn with CSS zoom. Rectangles are zoomed and offsetWidth is not,
// so their ratio turns a rectangle back into CSS pixels.
function zoomOf(el) {
  const width = el.offsetWidth;
  return width ? el.getBoundingClientRect().width / width : 1;
}

function sidePadding(el) {
  const style = getComputedStyle(el);
  return parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
}

// The width of the widest formula in zone, in CSS pixels. Only the visible
// MathJax output counts, not its hidden copy for assistive technology.
function mathWidth(zone, zoom) {
  let width = 0;
  for (const math of zone.querySelectorAll('mjx-container > mjx-math')) {
    width = Math.max(width, math.getBoundingClientRect().width);
  }
  return width / zoom;
}

// The --math-fit-floor token. Without it, nothing shrinks on screen.
function floor() {
  if (printing.matches) return 0;
  return parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--math-fit-floor')) || 1;
}

function fitOf(block) {
  return parseFloat(block.style.getPropertyValue('--math-fit')) || 1;
}

// Rounded down, so the scaled math is never a fraction wider than its room.
function scaleFor(need, room, least) {
  if (need <= room + SLACK) return 1;
  return Math.max(least, Math.floor(((room - SLACK) / need) * 1000) / 1000);
}

// How far a content zone reaches into the number column when its number
// moves under it. braiid.css gives that reach as the number's cell
// (--hr-info-size) and the info zone's side padding, so the room is read from
// the same computed values. An info zone narrower than that is not a number
// column (the first row of a pinned calc), and nothing moves into it.
function reachOf(info, width, zoom) {
  const cell = info.querySelector(':scope > .hr-info');
  if (!cell) return 0;
  const reach = sidePadding(info) + parseFloat(getComputedStyle(cell).minWidth);
  return width / zoom + SLACK >= reach ? reach : 0;
}

// One equation, or one row of a calc, at the scale it has now. need is its
// width at scale 1, computed from its width now. room is what it has beside its
// number, or, if it does not fit there, with the number under it.
function measureRow(el, zone, fit) {
  const zoom = zoomOf(zone);
  const width = mathWidth(zone, zoom);
  const need = width / fit;
  const z = zone.getBoundingClientRect();
  const info = el.querySelector(':scope > .hr-info-zone');
  const i = info ? info.getBoundingClientRect() : null;
  const hasInfo = i && i.width > 0;
  // The info zone does not move, so the room beside it is the same whether the
  // number is beside the equation or under it.
  const beside = ((hasInfo ? i.left : z.right) - z.left) / zoom - sidePadding(zone);
  // A pinned equation's number column also holds the pin's icons, and braiid.css
  // does not let the equation reach into it.
  const pinned = el.matches('.mathblock.pin-hr');
  const hasCell = hasInfo && !pinned && (!el.matches('.mathblock') || info.querySelector('.eqn-number'));
  const reach = hasCell ? reachOf(info, i.width, zoom) : 0;
  const under = reach > 0 && need > beside + SLACK;
  const room = under ? beside + reach : beside;
  return { el, zone, width, need, under, room };
}

// The room beside a calc row's info cell also counts the cell if the row does
// not fit beside it.
function measureRows(block, fit) {
  const rows = block.matches('.calc')
    ? [...block.querySelectorAll(':scope > .hr-content-zone > .step')]
      .map((row) => [row, row.querySelector(`:scope > ${ROW_ZONE}`)])
    : [[block, block.querySelector(':scope > .hr-content-zone')]];
  return rows
    .filter(([, zone]) => zone && zone.querySelector('mjx-container'))
    .map(([el, zone]) => measureRow(el, zone, fit));
}

// Whether the width at scale 1, computed from another scale, is too close to
// the room to tell if the formula fits at scale 1.
function nearFullSize(rows) {
  const ratio = Math.max(...rows.map(({ need, room }) => need / (room + SLACK)));
  return Math.abs(ratio - 1) < TOLERANCE;
}

// A formula that is within SLACK of its room can fit or not, depending on how
// the browser rounds, so the browser decides (rsm-t8ak). While the number is
// moving, the zone does not have its new width yet, and the browser cannot tell.
function overflows({ el, zone, width, under, room }, moving = false) {
  if (width > room + SLACK) return true;
  const inPlace = !moving && el.classList.contains('math-number-under') === under;
  return inPlace && width > room - SLACK && zoneOverflows(zone);
}

function scaleOf(rows, least) {
  return Math.min(...rows.map(({ need, room }) => scaleFor(need, room, least)));
}

// The scale for a block whose rows were measured at scale 1.
function scaleFromFullSize(rows, least) {
  const scale = scaleOf(rows, least);
  if (scale < 1 || !rows.some((row) => overflows(row))) return scale;
  const fits = Math.min(...rows.map(({ need, room }) => room / need));
  return Math.max(least, Math.min(0.999, Math.floor(fits * 1000) / 1000));
}

// Whether a shrunk block stays as it is.
function keeps({ fit, rows }, least) {
  if (fit >= 1 || nearFullSize(rows)) return false;
  const scale = scaleOf(rows, least);
  if (fit === least && scale === least) return true;
  return scale < 1 && Math.abs(scale - fit) < TOLERANCE && rows.every((row) => {
    return row.el.classList.contains('math-number-under') === row.under && !overflows(row);
  });
}

function setStyle(el, name, value) {
  if (value === null) {
    if (el.style.getPropertyValue(name)) el.style.removeProperty(name);
  } else if (el.style.getPropertyValue(name) !== value) {
    el.style.setProperty(name, value);
  }
}

// Returns whether the number of some row moves.
function moveNumbers(rows) {
  const moving = rows.filter(({ el, under }) => el.classList.contains('math-number-under') !== under);
  for (const { el, under } of moving) el.classList.toggle('math-number-under', under);
  return moving.length > 0;
}

function setScale(block, scale) {
  setStyle(block, '--math-fit', scale < 1 ? String(scale) : null);
}

// A scale is either kept or computed again from the widths at scale 1, so the
// same room gives the same scale, whatever the scale was before. Each loop reads
// every block or writes every block, so the page is laid out a few times, not
// once for each block.
function refreshMath(root) {
  const least = floor();
  const all = within(root, BLOCKS)
    .map((block) => ({ block, fit: fitOf(block) }))
    .map((state) => ({ ...state, rows: measureRows(state.block, state.fit) }))
    .filter(({ rows }) => rows.length);
  const changing = [];
  for (const state of all) {
    state.scale = state.fit;
    if (!keeps(state, least)) changing.push(state);
  }
  const shrunk = changing.filter(({ fit }) => fit < 1);
  for (const { block } of shrunk) setScale(block, 1);
  for (const state of shrunk) state.rows = measureRows(state.block, 1);
  for (const state of changing) state.scale = scaleFromFullSize(state.rows, least);
  for (const state of all) {
    state.moving = moveNumbers(state.rows);
    setScale(state.block, state.scale);
  }
  // The width is not exactly proportional to the scale, so the scale can be a
  // little too large.
  let check = changing;
  for (let round = 0; check.length && round < MAX_ROUNDS; round += 1) {
    check = check.filter(({ scale }) => scale < 1 && scale > least);
    check = check.filter(({ block, scale, moving }) =>
      measureRows(block, scale).some((row) => overflows(row, moving)));
    for (const state of check) {
      state.scale = Math.max(least, Math.round(state.scale * 1000 - 1) / 1000);
      setScale(state.block, state.scale);
    }
  }
}

function within(root, selector) {
  const found = [...root.querySelectorAll(selector)];
  if (root instanceof Element && root.matches(selector)) found.unshift(root);
  return found;
}

export function refresh(root = document) {
  refreshMath(root);
  within(root, SCROLLERS).forEach(update);
}

function refreshAll() {
  scheduled = false;
  refresh(document);
}

// Our own changes resize the zones too. Measuring in the next frame, not in the
// observer's callback, keeps the browser from reporting a ResizeObserver loop,
// and the second measurement finds nothing to change.
function schedule() {
  if (scheduled) return;
  scheduled = true;
  requestAnimationFrame(refreshAll);
}

function watch(root) {
  if (!observer && typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(schedule);
  }
  if (!observer) return;
  // Studio replaces the page HTML on each re-render. Zones removed with the old
  // HTML are unobserved so that the observer does not keep them in memory.
  observed.forEach((zone) => {
    if (!zone.isConnected) {
      observer.unobserve(zone);
      observed.delete(zone);
    }
  });
  within(root, SCROLLERS).forEach((zone) => {
    if (!observed.has(zone)) {
      observer.observe(zone);
      observed.add(zone);
    }
  });
}

function listen() {
  if (listening) return;
  listening = true;
  // Scroll events do not bubble, so one listener on the capture phase sees
  // every zone, including zones added later in pins and tooltips.
  document.addEventListener('scroll', (event) => {
    const zone = event.target;
    if (zone instanceof Element && zone.matches(ZONES)) shadow(zone);
  }, { capture: true, passive: true });
  // Every math render, including a notation rebind, the MathJax menu and math
  // copied into a pin or a tooltip (libraries.js).
  document.addEventListener('rsm:math-rendered', (event) => {
    const root = event.detail?.root || document;
    watch(root);
    refresh(root);
  });
  // A pin starts as a copy of a block, with the scale and Tab stops set for
  // the text. A pinned table has no math, so no math render measures it
  // (rsm-gfds). Every pin is measured here once it has its size in the Pinned
  // view, which can open a frame later, and again when its size changes.
  document.addEventListener('rail:pin', (event) => {
    const node = event.detail?.node;
    if (!node) return;
    for (const zone of within(node, SCROLLERS)) {
      if (zone.hasAttribute('role')) zone.setAttribute('role', 'group');
    }
    watch(node);
    schedule();
  });
  // The text size changes the math without always changing the zones.
  new MutationObserver(refreshAll).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-reading-size', 'data-reading-measure', 'data-reading-typeface'],
  });
  document.fonts?.addEventListener?.('loadingdone', refreshAll);
  // Chrome fires beforeprint while the page still has its screen layout, and
  // then this change once it is laid out for the paper. A browser that lays
  // out for print first measures the paper on beforeprint.
  window.addEventListener('beforeprint', refreshAll);
  window.addEventListener('afterprint', refreshAll);
  printing.addEventListener?.('change', refreshAll);
}

// Safe to call again after the DOM changes: zones seen before are not observed
// twice.
export async function setup(root = document) {
  listen();
  watch(root);
  refresh(root);
  await mathIdle();
  refresh(root);
  if (document.fonts) {
    document.fonts.ready.then(() => refresh(root));
  }
}
