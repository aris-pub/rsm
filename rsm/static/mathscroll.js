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
// different scale. A scale that is nearly right is therefore kept, or the page
// could change size on every frame (rsm-ziuc).
//
// While a zone overflows, it gets tabindex=0, role=region and a label, so
// keyboard users can Tab to it and scroll it with the arrow keys. Zones that fit
// get none of these, so equations that fit add no Tab stop. The box around a
// table (table-scroll) is treated the same way, without the shadow.

import { mathIdle } from './libraries.js';

const BLOCKS = '.mathblock, .calc';
// The formula of a calc row is inline math in the paragraph of the row.
const ROW_ZONE = '.hr-content-zone > .statement > .paragraph > .hr-content-zone';
const ROW = `.step > ${ROW_ZONE}`;
const ZONES = `.mathblock > .hr-content-zone, .calc > .hr-content-zone > ${ROW}`;
const TABLES = '.table-scroll';
const SCROLLERS = `${ZONES}, ${TABLES}`;
// Below this many CSS pixels, a difference in width is rounding.
const SLACK = 0.5;
// A scale is kept if the new one is closer to it than this and the formula fits.
// In Chromium, a width with its scale divided out differs by up to 0.0023 of
// itself between scales 0.8 and 1, and rounding the scale down adds 0.001.
const TOLERANCE = 0.004;

let observer = null;
const observed = new Set();
let listening = false;
let scheduled = false;
const printing = window.matchMedia('print');

export function zoneOverflows(zone) {
  return zone.scrollWidth > zone.clientWidth;
}

function label(zone) {
  if (zone.matches(TABLES)) {
    const caption = zone.parentElement.querySelector(':scope > figcaption .label');
    const name = caption ? caption.textContent.replace(/\s+/g, ' ').trim().replace(/\.$/, '') : '';
    return `${name || 'Table'}, scrolls horizontally`;
  }
  // A calc's number sits in the info zone of its first row.
  const number = zone.parentElement?.matches('.mathblock')
    ? zone.parentElement.querySelector(':scope > .hr-info-zone .eqn-number')
    : zone.closest('.calc')?.querySelector(':scope > .hr-content-zone > .step > .hr-info-zone .eqn-number');
  const text = number ? number.textContent.trim() : '';
  return text ? `Equation ${text}, scrolls horizontally` : 'Equation, scrolls horizontally';
}

function shadow(zone) {
  const end = zone.scrollWidth - zone.clientWidth;
  zone.classList.toggle('math-more-start', end > 0 && zone.scrollLeft > SLACK);
  zone.classList.toggle('math-more-end', end > 0 && zone.scrollLeft < end - SLACK);
}

function update(zone) {
  if (zoneOverflows(zone)) {
    zone.setAttribute('tabindex', '0');
    zone.setAttribute('role', 'region');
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
  const hasCell = hasInfo && (!el.matches('.mathblock') || info.querySelector('.eqn-number'));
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

function fitsNow({ el, zone, width, under, room }) {
  return width <= room
    && el.classList.contains('math-number-under') === under
    && !zoneOverflows(zone);
}

function measure(block, least) {
  const fit = fitOf(block);
  const now = measureRows(block, fit);
  if (!now.length) return null;
  let rows = now;
  if (fit < 1 && nearFullSize(now)) {
    setStyle(block, '--math-fit', null);
    rows = measureRows(block, 1);
    setStyle(block, '--math-fit', String(fit));
  }
  const scale = Math.min(...rows.map(({ need, room }) => scaleFor(need, room, least)));
  // Only a formula that shrinks is kept as it is: one that fits at scale 1 gets
  // scale 1.
  const keep = fit < 1 && scale < 1 && Math.abs(scale - fit) < TOLERANCE && now.every(fitsNow);
  return { scale: keep ? fit : scale, rows };
}

function setStyle(el, name, value) {
  if (value === null) {
    if (el.style.getPropertyValue(name)) el.style.removeProperty(name);
  } else if (el.style.getPropertyValue(name) !== value) {
    el.style.setProperty(name, value);
  }
}

function moveNumber({ el, under }) {
  if (el.classList.contains('math-number-under') !== under) {
    el.classList.toggle('math-number-under', under);
  }
}

function apply(block, { scale, rows }) {
  for (const row of rows) moveNumber(row);
  setStyle(block, '--math-fit', scale < 1 ? String(scale) : null);
}

function within(root, selector) {
  const found = [...root.querySelectorAll(selector)];
  if (root instanceof Element && root.matches(selector)) found.unshift(root);
  return found;
}

export function refresh(root = document) {
  // Read every block before writing any, so the page is laid out once.
  const least = floor();
  const states = within(root, BLOCKS).map((block) => [block, measure(block, least)]);
  for (const [block, state] of states) if (state) apply(block, state);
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
