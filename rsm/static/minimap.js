// minimap.js
//
// A document map that replaces the page's native scrollbar: a thin strip at the
// right edge of the viewport with a mark per section and figure and a box over
// the part of the document on screen. It works as a scrollbar (click or drag to
// scroll) and as a map (hover a mark to see its label, click it to go there).
// On phones the strip marks only the top-level sections, since a finger cannot
// pick one of many close marks. A tap shows the nearest section's name, and a
// second tap on the same mark or a tap on the name goes there. A drag scrolls
// and shows the name of the section that it passes.
// Any element with a data-minimap-mark attribute also gets a mark (a dot) that
// carries the attribute's value as data-mark, so that a page can style it.
//
// A page that puts the paper into an element that scrolls, as Studio does,
// passes that element to onload as `scroller`. The strip then follows and
// scrolls that element, and is placed by CSS against the nearest box with
// layout containment.
//
// The native scrollbar is hidden only once the strip has mounted (the
// rsm-minimap-on class on <html>, or on the scroller), so with scripting off,
// or if mounting fails, the reader keeps the native scrollbar.
//
// Off switches: the author's :config: { :no-minimap: } (main[data-minimap])
// and the reader's Reading view toggle (html[data-reading-minimap], persisted in
// the rsm-reading localStorage object by prooftree.js).
//
// This module also draws the Map view of the sidebar's Contents card (see the
// end of the file), which shows the same marks and works with the strip off.

import { isTouch } from "./touch.js";
import { isPhone, watchPhone } from "./phone.js";
import { createTooltips } from "./tooltips.js";

const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";
const HOVER_PX = 12;
const TOUCH_HOVER_PX = 24;
const NEAR_PX = 8;
const DRAG_PX = 3;
const FADE_MS = 1200;
const NAME_MS = 3000;
const DEBOUNCE_MS = 100;
const READING_KEY = "rsm-reading";

let mm = null;
let switchObserver = null;
let place = null;

export function setup(root = document, { scroller = null } = {}) {
  // A paper inside an element needs to be told which element scrolls.
  if (root !== document && !scroller) return;
  const main = root.querySelector("main.manuscriptwrapper");
  if (!main) return;
  setupMap(main, scroller);
  if (main.getAttribute("data-minimap") === "false") return;
  // A later onload call brings new HTML: the strip of the old HTML goes.
  if (mm && (mm.main !== main || mm.scroller !== scroller)) unmount();
  place = { main, scroller };
  watchReaderSwitch();
  if (!readerTurnedOff()) mount();
}

export function isMounted() {
  return mm !== null;
}

function readerTurnedOff() {
  const attr = document.documentElement.getAttribute("data-reading-minimap");
  if (attr) return attr === "off";
  try {
    const prefs = JSON.parse(localStorage.getItem(READING_KEY) || "{}") || {};
    return prefs.minimap === "off";
  } catch (e) {
    return false;
  }
}

function watchReaderSwitch() {
  if (switchObserver) return;
  switchObserver = new MutationObserver(() => {
    if (readerTurnedOff()) unmount();
    else mount();
  });
  switchObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-reading-minimap"],
  });
}

// ---------------------------------------------------------------------------
// Marks

function headingOf(section) {
  return (
    section.querySelector(":scope > .heading.hr .hr-content-zone :is(h1,h2,h3,h4,h5,h6)") ||
    section.querySelector(":scope > :is(h1,h2,h3,h4,h5,h6)") ||
    section.querySelector(":scope > .heading :is(h1,h2,h3,h4,h5,h6)")
  );
}

function headingText(section) {
  const h = headingOf(section);
  return h ? h.textContent.replace(/\s+/g, " ").trim() : "";
}

const FIGURE_KINDS = { video: "Video", figure: "Figure" };

function figureKind(fig) {
  return Object.keys(FIGURE_KINDS).find((c) => fig.classList.contains(c));
}

// The caption's label ("Figure 4.2"). Without a caption, the same words from
// the block's number, or the kind word alone for an unnumbered block.
function figureLabel(fig) {
  const label = fig.querySelector(":scope > figcaption .label");
  const text = label ? label.textContent.replace(/\s+/g, " ").trim().replace(/\.$/, "") : "";
  if (text) return text;
  const word = FIGURE_KINDS[figureKind(fig)];
  const number = fig.getAttribute("data-number");
  return number ? word + " " + number : word;
}

// Elements inside the sidebar, previews or the strip itself are not part of the
// document's flow.
function inChrome(el) {
  return !!el.closest(".proof-rail, .rail-strip, .rsm-minimap, .tooltipster-base");
}

// A changed element that is still in the paper's HTML and not part of the Map.
function outsideTheMap(main, el) {
  return main.contains(el) && !el.closest(".rsm-map");
}

function laidOut(el) {
  return el.getClientRects().length > 0;
}

// What scrolls: the window, or the element given as `scroller`.
function viewOf(scroller) {
  if (!scroller) {
    const html = document.documentElement;
    return {
      events: window,
      classed: html,
      scrollTop: () => window.scrollY,
      clientHeight: () => window.innerHeight,
      scrollHeight: () => html.scrollHeight || 1,
      offset: (el) => el.getBoundingClientRect().top + window.scrollY,
      scrollTo: (opts) => window.scrollTo(opts),
    };
  }
  return {
    events: scroller,
    classed: scroller,
    scrollTop: () => scroller.scrollTop,
    clientHeight: () => scroller.clientHeight,
    scrollHeight: () => scroller.scrollHeight || 1,
    offset: (el) =>
      el.getBoundingClientRect().top -
      scroller.getBoundingClientRect().top -
      scroller.clientTop +
      scroller.scrollTop,
    scrollTo: (opts) => scroller.scrollTo(opts),
  };
}

function fractionOf(view) {
  const sh = view.scrollHeight();
  return (el) => Math.max(0, Math.min(1, view.offset(el) / sh));
}

function collectDots(main, view) {
  const fraction = fractionOf(view);
  const out = [];
  for (const el of main.querySelectorAll("[data-minimap-mark]")) {
    if (inChrome(el) || !laidOut(el)) continue;
    out.push({ mark: el.getAttribute("data-minimap-mark"), pos: fraction(el) });
  }
  return out;
}

function collectMarks(main, view) {
  const fraction = fractionOf(view);
  const out = [];

  // The manuscript itself is the outermost section (level-1): it starts at the
  // top of the page and its "heading" is the title, so it gets no mark.
  const sections = [...main.querySelectorAll("section")].filter(
    (s) => !inChrome(s) && laidOut(s),
  );
  const levelOf = (s) => {
    const c = [...s.classList].find((x) => /^level-\d+$/.test(x));
    return c ? parseInt(c.slice(6), 10) : 2;
  };
  const real = sections.filter((s) => levelOf(s) > 1);
  const top = real.length ? Math.min(...real.map(levelOf)) : 2;
  for (const s of real) {
    out.push({
      el: s,
      type: "section",
      top: levelOf(s) === top,
      label: headingText(s) || "Section",
      pos: fraction(s),
    });
  }

  // Every :figure: and :video: block, with or without a caption or a
  // number. A <figure> inside a figure's own HTML is part of that HTML, not
  // an RSM block (it has no data-nodeid).
  for (const fig of main.querySelectorAll("figure[data-nodeid]")) {
    if (!figureKind(fig) || inChrome(fig) || fig.parentElement.closest("figure")) continue;
    if (!laidOut(fig)) continue;
    out.push({ el: fig, type: "figure", label: figureLabel(fig), pos: fraction(fig) });
  }

  out.sort((a, b) => a.pos - b.pos);
  return out;
}

// ---------------------------------------------------------------------------
// Mount / unmount

function mount() {
  if (mm || !place || !place.main.isConnected) return;
  const { main, scroller } = place;
  try {
    mm = build(main, scroller);
  } catch (err) {
    console.error("Mounting the minimap FAILED!", err);
    main.querySelectorAll(".rsm-minimap").forEach((n) => n.remove());
    mm = null;
    viewOf(scroller).classed.classList.remove("rsm-minimap-on");
  }
}

function unmount() {
  if (!mm) return;
  mm.teardown();
  mm = null;
}

function build(main, scroller) {
  const view = viewOf(scroller);
  const motionMql = window.matchMedia(REDUCED_MOTION);

  const nav = document.createElement("nav");
  nav.className = "rsm-minimap";
  nav.setAttribute("aria-label", "Document map");
  nav.innerHTML =
    '<div class="rsm-minimap-track" aria-hidden="true">' +
    '<div class="rsm-minimap-box"></div>' +
    '<div class="rsm-minimap-marks"></div>' +
    '<div class="rsm-minimap-dots"></div>' +
    '<div class="rsm-minimap-tip"><span class="rsm-minimap-tip-text"></span></div>' +
    "</div>" +
    '<ul class="rsm-minimap-links"></ul>';
  const track = nav.querySelector(".rsm-minimap-track");
  const box = nav.querySelector(".rsm-minimap-box");
  const marksEl = nav.querySelector(".rsm-minimap-marks");
  const dotsEl = nav.querySelector(".rsm-minimap-dots");
  const tip = nav.querySelector(".rsm-minimap-tip");
  const tipText = nav.querySelector(".rsm-minimap-tip-text");
  const list = nav.querySelector(".rsm-minimap-links");

  // Right after the sidebar strip, so Tab reaches the map before the text (the
  // skip link that leads the strip still jumps past both). Without a sidebar the
  // map leads the manuscript.
  const railStrip = main.querySelector(":scope > .rail-strip");
  if (railStrip) railStrip.after(nav);
  else main.prepend(nav);

  let phone = isPhone(nav);
  const phoneWatch = watchPhone(nav, (now) => {
    phone = now;
    armed = -1;
    compute();
  });
  let marks = [];
  let hovered = -1;
  let focused = -1;
  let current = 0;
  let lastJumped = null;
  let drag = null;
  let sleepTimer = null;
  let tipTimer = null;
  // On touch the first tap on a mark shows its label and the second goes
  // there, as with notes: a finger cannot hover to read the label first. On a
  // phone this is also the mark whose name shows after a drag.
  let armed = -1;
  let computeTimer = null;
  let frame = 0;

  const trackRect = () => track.getBoundingClientRect();
  const behavior = () => (motionMql.matches ? "auto" : "smooth");

  function render(next) {
    const same =
      next.length === marks.length && next.every((m, i) => m.el === marks[i].el);
    if (same) {
      next.forEach((m, i) => {
        marks[i].pos = m.pos;
        marks[i].label = m.label;
        marks[i].node.style.top = m.pos * 100 + "%";
        if (marks[i].link.textContent !== m.label) marks[i].link.textContent = m.label;
      });
      return;
    }
    const focusedEl = focused >= 0 && marks[focused] ? marks[focused].el : null;
    const currentEl = marks[current] ? marks[current].el : null;
    marksEl.textContent = "";
    list.textContent = "";
    next.forEach((m, i) => {
      const node = document.createElement("div");
      node.className =
        "rsm-minimap-mark " + (m.type === "section" ? "mm-section" : "mm-figure") +
        (m.top ? " mm-top" : "");
      node.style.top = m.pos * 100 + "%";
      marksEl.appendChild(node);
      const li = document.createElement("li");
      const link = document.createElement("a");
      if (m.el.id) link.href = "#" + m.el.id;
      else link.setAttribute("role", "link");
      link.textContent = m.label;
      link.dataset.idx = String(i);
      link.tabIndex = -1;
      li.appendChild(link);
      list.appendChild(li);
      m.node = node;
      m.link = link;
    });
    marks = next;
    hovered = -1;
    let ci = currentEl ? marks.findIndex((m) => m.el === currentEl) : -1;
    current = ci >= 0 ? ci : 0;
    if (marks[current]) marks[current].link.tabIndex = 0;
    focused = -1;
    if (focusedEl) {
      const fi = marks.findIndex((m) => m.el === focusedEl);
      if (fi >= 0) focusMark(fi);
    }
    paintHover();
  }

  function renderDots(dots) {
    dotsEl.textContent = "";
    for (const d of dots) {
      const node = document.createElement("div");
      node.className = "rsm-minimap-mark mm-dot";
      node.dataset.mark = d.mark;
      node.style.top = d.pos * 100 + "%";
      dotsEl.appendChild(node);
    }
  }

  function compute() {
    const all = collectMarks(main, view);
    render(phone ? all.filter((m) => m.type === "section" && m.top) : all);
    renderDots(collectDots(main, view));
    updateViewport();
  }

  function scheduleCompute() {
    clearTimeout(computeTimer);
    computeTimer = setTimeout(compute, DEBOUNCE_MS);
  }

  function updateViewport() {
    frame = 0;
    const sh = view.scrollHeight();
    box.style.top = (view.scrollTop() / sh) * 100 + "%";
    box.style.height = Math.min(1, view.clientHeight() / sh) * 100 + "%";
  }

  function onScroll() {
    if (!frame) frame = requestAnimationFrame(updateViewport);
    if (phone) wake();
  }

  // ---- phones: the strip shows only while the page scrolls or is touched ----
  function wake() {
    nav.classList.add("is-awake");
    clearTimeout(sleepTimer);
    sleepTimer = setTimeout(() => {
      sleepTimer = null;
      sleep();
    }, FADE_MS);
  }
  function sleep() {
    if (drag || (phone && armed >= 0)) return;
    nav.classList.remove("is-awake");
    setHovered(-1);
  }

  // A name shown on a phone stays for a while after the finger lifts, and the
  // strip stays awake while it shows, so that the reader can tap it.
  function holdName(i) {
    armed = i;
    setHovered(i);
    clearTimeout(tipTimer);
    if (i < 0) return;
    tipTimer = setTimeout(releaseName, NAME_MS);
  }
  function releaseName() {
    clearTimeout(tipTimer);
    armed = -1;
    setHovered(-1);
    if (!sleepTimer) sleep();
  }

  // ---- hover and labels ----
  function nearest(y, radius) {
    const h = trackRect().height;
    let best = -1;
    let bestDist = Infinity;
    marks.forEach((m, i) => {
      const d = Math.abs(m.pos * h - y);
      if (d < radius && d < bestDist) {
        best = i;
        bestDist = d;
      }
    });
    return best;
  }

  function showTip(i) {
    if (i < 0 || !marks[i]) {
      tip.classList.remove("is-visible");
      return;
    }
    tipText.textContent = marks[i].label;
    tip.style.top = marks[i].pos * 100 + "%";
    tip.classList.add("is-visible");
  }

  function paintHover() {
    const active = hovered >= 0 ? hovered : focused;
    nav.classList.toggle("has-hovered", active >= 0);
    const h = trackRect().height;
    marks.forEach((m, i) => {
      m.node.classList.toggle("is-hovered", i === active);
      m.node.classList.toggle("is-focused", i === focused);
      const near = active >= 0 && i !== active && Math.abs(m.pos - marks[active].pos) * h < NEAR_PX;
      m.node.classList.toggle("is-near", near);
    });
    showTip(active);
  }

  function setHovered(i) {
    if (i === hovered) return;
    hovered = i;
    paintHover();
  }

  // ---- scrolling ----
  function scrollToY(y, how) {
    const h = trackRect().height || 1;
    const f = Math.max(0, Math.min(1, y / h));
    view.scrollTo({ top: f * view.scrollHeight() - view.clientHeight() / 2, behavior: how });
  }

  function jumpTo(i) {
    const m = marks[i];
    if (!m) return;
    view.scrollTo({ top: view.offset(m.el) - view.clientHeight() / 2, behavior: behavior() });
    lastJumped = m.el;
  }

  // On a touch page a mouse acts as a finger.
  function fingerLike(ev) {
    return ev.pointerType !== "mouse" || isTouch();
  }

  function localY(ev) {
    return ev.clientY - trackRect().top;
  }

  // The section that the page passes while a finger drags at y: the last mark
  // above it.
  function passing(y) {
    const h = trackRect().height;
    let best = -1;
    marks.forEach((m, i) => {
      if (m.pos * h <= y) best = i;
    });
    return best;
  }

  function onPointerDown(ev) {
    if (ev.button !== 0) return;
    ev.preventDefault();
    try {
      nav.setPointerCapture(ev.pointerId);
    } catch (e) {
      /* capture is best effort */
    }
    const y = localY(ev);
    const touch = fingerLike(ev);
    const onName = phone && touch && armed >= 0 && !!ev.target.closest(".rsm-minimap-tip");
    drag = { startY: y, moved: false, touch, onName };
    nav.classList.add("is-touching");
    if (phone) wake();
    if (onName) return;
    if (phone && touch) {
      clearTimeout(tipTimer);
      setHovered(nearest(y, Infinity));
    } else if (touch) setHovered(nearest(y, TOUCH_HOVER_PX));
  }

  function onPointerMove(ev) {
    const y = localY(ev);
    if (drag) {
      if (drag.onName) return;
      if (!drag.moved && Math.abs(y - drag.startY) > DRAG_PX) {
        drag.moved = true;
        nav.classList.add("is-dragging");
        setHovered(-1);
      }
      if (drag.moved) {
        scrollToY(y, "instant");
        if (phone && drag.touch) setHovered(passing(y));
      }
      return;
    }
    setHovered(nearest(y, fingerLike(ev) ? TOUCH_HOVER_PX : HOVER_PX));
  }

  function endDrag() {
    drag = null;
    nav.classList.remove("is-touching", "is-dragging");
    if (phone) wake();
  }

  function onPointerUp(ev) {
    if (!drag) return;
    const d = drag;
    const y = localY(ev);
    if (d.onName) {
      const i = armed;
      releaseName();
      jumpTo(i);
      endDrag();
      return;
    }
    if (phone && d.touch) {
      endDrag();
      if (d.moved) {
        holdName(passing(y));
        return;
      }
      const i = nearest(y, Infinity);
      if (i < 0) scrollToY(y, "instant");
      else if (i === armed) {
        releaseName();
        jumpTo(i);
      } else holdName(i);
      return;
    }
    if (!d.moved) {
      const i = nearest(y, d.touch ? TOUCH_HOVER_PX : HOVER_PX);
      if (d.touch && i >= 0 && i !== armed) {
        armed = i;
        setHovered(i);
        endDrag();
        clearTimeout(tipTimer);
        tipTimer = setTimeout(() => { setHovered(-1); armed = -1; }, 3000);
        return;
      }
      armed = -1;
      if (i >= 0) jumpTo(i);
      else scrollToY(y, "instant");
    } else {
      armed = -1;
    }
    endDrag();
    if (d.touch) {
      clearTimeout(tipTimer);
      tipTimer = setTimeout(() => setHovered(-1), 900);
    }
  }

  function onPointerCancel() {
    if (!drag) return;
    const d = drag;
    endDrag();
    if (phone && d.touch) holdName(armed);
  }

  function onPointerLeave() {
    // A lifted finger also "leaves": keep the label of a mark waiting for its
    // second tap.
    if (!drag && armed < 0) setHovered(-1);
  }

  // ---- keyboard ----
  function focusMark(i) {
    if (!marks[i]) return;
    if (marks[current]) marks[current].link.tabIndex = -1;
    current = i;
    marks[i].link.tabIndex = 0;
    marks[i].link.focus({ preventScroll: true });
  }

  function onFocusIn(ev) {
    const link = ev.target.closest && ev.target.closest(".rsm-minimap-links a");
    if (!link) return;
    focused = parseInt(link.dataset.idx, 10);
    if (marks[current] && current !== focused) marks[current].link.tabIndex = -1;
    current = focused;
    link.tabIndex = 0;
    paintHover();
  }

  function onFocusOut(ev) {
    // Moving between two marks keeps focus in the map.
    if (ev.relatedTarget && nav.contains(ev.relatedTarget)) return;
    focused = -1;
    paintHover();
  }

  function onKeyDown(ev) {
    if (focused < 0) return;
    const last = marks.length - 1;
    let handled = true;
    switch (ev.key) {
      case "ArrowDown":
      case "ArrowRight":
        focusMark(Math.min(last, focused + 1));
        break;
      case "ArrowUp":
      case "ArrowLeft":
        focusMark(Math.max(0, focused - 1));
        break;
      case "Home":
        focusMark(0);
        break;
      case "End":
        focusMark(last);
        break;
      case " ":
      case "Enter":
        jumpTo(focused);
        break;
      case "Escape": {
        // Leave the map for the text, at the block last jumped to.
        const target = lastJumped;
        if (target) {
          if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
          target.focus({ preventScroll: true });
        } else document.activeElement.blur();
        break;
      }
      default:
        handled = false;
    }
    if (handled) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }

  function onLinkClick(ev) {
    const link = ev.target.closest && ev.target.closest(".rsm-minimap-links a");
    if (!link) return;
    // Screen readers activate the link with a click: scroll there without
    // changing the URL, as Enter does.
    ev.preventDefault();
    jumpTo(parseInt(link.dataset.idx, 10));
  }

  nav.addEventListener("pointerdown", onPointerDown);
  nav.addEventListener("pointermove", onPointerMove);
  nav.addEventListener("pointerup", onPointerUp);
  nav.addEventListener("pointercancel", onPointerCancel);
  nav.addEventListener("pointerleave", onPointerLeave);
  nav.addEventListener("keydown", onKeyDown);
  nav.addEventListener("focusin", onFocusIn);
  nav.addEventListener("focusout", onFocusOut);
  list.addEventListener("click", onLinkClick);
  view.events.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", scheduleCompute);
  window.addEventListener("load", scheduleCompute);
  document.addEventListener("rsm:handrail-toggle", scheduleCompute);
  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(scheduleCompute) : null;
  if (ro) {
    ro.observe(main);
    // The page can grow without main growing, as when the phone sheet opens
    // and the body makes room for it.
    if (!scroller) ro.observe(document.body);
  }
  // Elements that gain or lose data-minimap-mark, or are added with it, such as
  // search matches. Changes inside the strip itself are left out, and so are
  // changes to the Map view and to elements no longer on the page (the Map
  // moves its rows out of columns it has taken away).
  const mo = new MutationObserver((records) => {
    if (records.some((r) => outsideTheMap(main, r.target) && !nav.contains(r.target))) {
      scheduleCompute();
    }
  });
  mo.observe(main, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ["data-minimap-mark"],
  });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => mm && scheduleCompute());

  compute();
  view.classed.classList.add("rsm-minimap-on");
  // Hiding the scrollbar widens the viewport, and the sidebar places the column
  // from the viewport width on resize.
  window.dispatchEvent(new Event("resize"));

  function teardown() {
    clearTimeout(sleepTimer);
    clearTimeout(tipTimer);
    clearTimeout(computeTimer);
    if (frame) cancelAnimationFrame(frame);
    view.events.removeEventListener("scroll", onScroll);
    window.removeEventListener("resize", scheduleCompute);
    window.removeEventListener("load", scheduleCompute);
    document.removeEventListener("rsm:handrail-toggle", scheduleCompute);
    if (ro) ro.disconnect();
    mo.disconnect();
    phoneWatch.disconnect();
    nav.remove();
    view.classed.classList.remove("rsm-minimap-on");
    window.dispatchEvent(new Event("resize"));
  }

  return { nav, main, scroller, teardown, compute };
}

// ---------------------------------------------------------------------------
// The Map view of the sidebar's Contents card
//
// The marks of the strip (every section and figure, on phones too) and its
// dots, each mark in a row with its name, in columns that fill top to bottom.
// A column ends before a top-level section once it is about 3/4 full, and
// the last two columns share their rows when the last would be nearly empty.
// CSS draws the columns, the gaps, the dots, the grey box and the sideways
// scrolling. This code picks the rows of each column and gives each step of
// a column (a row, a dot, an end of the grey box, the column's end) its share
// of the column's stretch of paper in --map-share, a plain number that CSS
// turns into the gap above the step. It reads how many columns show at a
// time from CSS (--rsm-map-per-view).

const MAP_FULL = 0.75;
const MAP_NEARLY_EMPTY = 0.5;

let map = null;

function setupMap(main, scroller) {
  const host = main.querySelector(".rail-doc-map > .rsm-map");
  if (map && (map.host !== host || map.scroller !== scroller)) {
    map.teardown();
    map = null;
  }
  if (!host || map) return;
  try {
    map = buildMap(host, main, scroller);
  } catch (err) {
    console.error("Building the map FAILED!", err);
    map = null;
  }
}

// The name of a row. For a section it is a copy of the title, so that math in the
// title is drawn as in the heading, after the box with the number if it has
// one. The words of the row are the same as those of the minimap's label.
function rowName(m) {
  const name = document.createElement("span");
  name.className = "rsm-map-name";
  const heading = m.type === "section" ? headingOf(m.el) : null;
  const number = heading && heading.querySelector(":scope > .secnum");
  const title = heading && heading.querySelector(":scope > .sectitle");
  if (title) {
    const words = title.cloneNode(true);
    for (const el of words.querySelectorAll("[id]")) el.removeAttribute("id");
    if (number) {
      const box = document.createElement("span");
      box.className = "toc-num";
      box.textContent = number.textContent;
      const punct = document.createElement("span");
      punct.className = "toc-punct";
      punct.textContent = ". ";
      name.append(box, punct);
    }
    name.append(...words.childNodes);
  } else name.textContent = m.label;
  return name;
}

function setShare(step, share) {
  step.style.setProperty("--map-share", share.toFixed(6));
}

function mapStep(kind) {
  const step = document.createElement("div");
  step.className = "rsm-map-step " + kind;
  return step;
}

// The rows of each column: they fill a column in order until the next one
// does not fit, or until the column is about 3/4 full and the next row is a
// top-level section. When the last column holds less than half as much as the
// one before, the two share their rows as evenly as they fit.
function fillColumns(heights, tops, room) {
  const cols = [];
  let cur = [];
  let used = 0;
  heights.forEach((h, i) => {
    if (cur.length && (used + h > room || (tops[i] && used > MAP_FULL * room))) {
      cols.push(cur);
      cur = [];
      used = 0;
    }
    cur.push(i);
    used += h;
  });
  if (cur.length) cols.push(cur);
  const sum = (list) => list.reduce((acc, i) => acc + heights[i], 0);
  if (cols.length >= 2) {
    const a = cols[cols.length - 2];
    const b = cols[cols.length - 1];
    if (sum(b) < MAP_NEARLY_EMPTY * sum(a)) {
      const both = a.concat(b);
      const total = sum(both);
      let best = a.length;
      let bestDiff = Infinity;
      let run = 0;
      for (let k = 1; k < both.length; k++) {
        run += heights[both[k - 1]];
        if (run > room || total - run > room) continue;
        const diff = Math.abs(2 * run - total);
        if (diff < bestDiff) {
          bestDiff = diff;
          best = k;
        }
      }
      cols.splice(-2, 2, both.slice(0, best), both.slice(best));
    }
  }
  return cols;
}

function buildMap(host, main, scroller) {
  const view = viewOf(scroller);
  const motionMql = window.matchMedia(REDUCED_MOTION);
  host.innerHTML =
    '<div class="rsm-map-cols"></div><div class="rsm-map-pager is-single"></div>';
  const colsEl = host.querySelector(".rsm-map-cols");
  const pager = host.querySelector(".rsm-map-pager");
  const viewStart = mapStep("rsm-map-view-start");
  const viewEnd = mapStep("rsm-map-view-end");

  let rows = [];
  let dots = [];
  let cols = [];
  let perView = 1;
  let shown = false;
  let page = 0;
  let current = 0;
  let timer = 0;
  let frame = 0;
  let pageFrame = 0;
  // The map opens on the group that holds the reader's place. Opening the
  // panel can move the text, so the map draws again soon after, and it keeps
  // to the reader's place until the reader moves to another group.
  let followPlace = true;

  const behavior = () => (motionMql.matches ? "auto" : "smooth");

  function makeRow(m) {
    const link = document.createElement("a");
    link.className =
      "rsm-map-row reference " + (m.type === "section" ? "mm-section" : "mm-figure") +
      (m.top ? " mm-top" : "");
    if (m.el.id) link.href = "#" + m.el.id;
    else link.setAttribute("role", "link");
    link.tabIndex = -1;
    const name = rowName(m);
    link.appendChild(name);
    const step = mapStep("rsm-map-row-step");
    step.appendChild(link);
    return Object.assign({}, m, { link, name, step });
  }

  function makeDot(d) {
    const step = mapStep("rsm-map-dot-step");
    const dot = document.createElement("span");
    dot.className = "rsm-map-dot";
    dot.dataset.mark = d.mark;
    dot.setAttribute("aria-hidden", "true");
    step.appendChild(dot);
    return { pos: d.pos, step };
  }

  function collect() {
    const next = collectMarks(main, view);
    const same =
      next.length === rows.length && next.every((m, i) => m.el === rows[i].el);
    if (same) {
      next.forEach((m, i) => {
        rows[i].pos = m.pos;
        const name = rowName(m);
        if (name.innerHTML === rows[i].name.innerHTML) return;
        rows[i].name.replaceWith(name);
        rows[i].name = name;
      });
    } else {
      const currentEl = rows[current] ? rows[current].el : null;
      rows = next.map(makeRow);
      const ci = currentEl ? rows.findIndex((r) => r.el === currentEl) : -1;
      current = ci >= 0 ? ci : 0;
    }
    rows.forEach((r, i) => {
      r.link.tabIndex = i === current ? 0 : -1;
    });
    dots = collectDots(main, view).map(makeDot);
  }

  // Measure every row in a column of the real width, fill the columns, and
  // put the rows and dots in them.
  function layout() {
    clearTimeout(timer);
    if (!laidOut(host)) {
      shown = false;
      return;
    }
    if (!shown) followPlace = true;
    shown = true;
    const focused = rows.find((r) => r.link === document.activeElement);
    collect();
    colsEl.textContent = "";
    const probe = document.createElement("div");
    probe.className = "rsm-map-col";
    for (const r of rows) probe.appendChild(r.step);
    colsEl.appendChild(probe);
    const per = parseInt(getComputedStyle(colsEl).getPropertyValue("--rsm-map-per-view"), 10);
    perView = per > 0 ? per : 1;
    const room = probe.getBoundingClientRect().height;
    const heights = rows.map(
      (r) => r.link.getBoundingClientRect().height + parseFloat(getComputedStyle(r.link).marginTop),
    );
    probe.remove();

    const groups = rows.length ? fillColumns(heights, rows.map((r) => !!r.top), room) : [];
    cols = groups.map((idx, c) => ({
      el: document.createElement("div"),
      rows: idx.map((i) => rows[i]),
      p0: c === 0 ? 0 : rows[idx[0]].pos,
      p1: c + 1 < groups.length ? rows[groups[c + 1][0]].pos : 1,
      tail: mapStep("rsm-map-tail"),
      items: [],
    }));
    dots.forEach((d) => {
      const col = cols.find((c, k) => d.pos < c.p1 || k === cols.length - 1);
      if (col) col.items.push(d);
    });
    for (const col of cols) {
      col.el.className = "rsm-map-col";
      col.items = col.items.concat(col.rows).sort((a, b) => a.pos - b.pos);
      for (const it of col.items) col.el.appendChild(it.step);
      col.el.appendChild(col.tail);
      colsEl.appendChild(col.el);
    }
    // Rows that are new have no tooltip yet.
    createTooltips();
    buildPager();
    placeView();
    if (focused) focused.link.focus({ preventScroll: true });
    if (followPlace) {
      const held = cols.findIndex((c) => c.el.contains(viewStart));
      showPage(Math.floor(Math.max(0, held) / perView), "instant");
    } else showPage(Math.min(page, pageCount() - 1), "instant");
  }

  function scheduleLayout() {
    clearTimeout(timer);
    timer = setTimeout(layout, DEBOUNCE_MS);
  }

  // Where the part of the paper on screen starts and ends goes into the
  // columns as two steps of no height. The steps between them are in view,
  // and CSS draws the grey box over them.
  function placeView() {
    frame = 0;
    if (!cols.length) return;
    const sh = view.scrollHeight();
    const top = Math.min(1, view.scrollTop() / sh);
    const bottom = Math.min(1, (view.scrollTop() + view.clientHeight()) / sh);
    viewStart.remove();
    viewEnd.remove();
    const last = cols.length - 1;
    const inView = [];
    let inside = false;
    cols.forEach((col, c) => {
      const items = col.items.slice();
      const put = (pos, step) => {
        if (pos < col.p0 || (pos >= col.p1 && c !== last)) return;
        let at = items.findIndex((it) => it.pos >= pos);
        if (at < 0) at = items.length;
        items.splice(at, 0, { pos, step });
      };
      put(top, viewStart);
      put(bottom, viewEnd);
      items.push({ pos: col.p1, step: col.tail });
      const span = col.p1 - col.p0;
      let prev = col.p0;
      for (let k = items.length - 1; k >= 0; k--) {
        const step = items[k].step;
        if (step === viewStart || step === viewEnd) col.el.insertBefore(step, items[k + 1].step);
      }
      for (const it of items) {
        setShare(it.step, span > 0 ? Math.max(0, it.pos - prev) / span : 0);
        prev = Math.max(prev, it.pos);
        if (it.step === viewStart) inside = true;
        else if (inside) inView.push(it.step);
        if (it.step === viewEnd) inside = false;
      }
    });
    for (const el of colsEl.querySelectorAll(".rsm-map-step.in-view")) {
      el.classList.remove("in-view", "view-first", "view-last");
    }
    inView.forEach((el) => el.classList.add("in-view"));
    if (inView.length) {
      inView[0].classList.add("view-first");
      inView[inView.length - 1].classList.add("view-last");
    }
  }

  function onScroll() {
    if (shown && !frame) frame = requestAnimationFrame(placeView);
  }

  // ---- the column groups and the dots under the map ----
  function pageCount() {
    return Math.max(1, Math.ceil(cols.length / perView));
  }

  function buildPager() {
    pager.textContent = "";
    const n = pageCount();
    pager.classList.toggle("is-single", n < 2);
    for (let k = 0; k < n; k++) {
      const b = document.createElement("button");
      b.type = "button";
      b.tabIndex = -1;
      const first = k * perView + 1;
      const end = Math.min(cols.length, first + perView - 1);
      b.setAttribute("aria-label", first === end ? "Column " + first : "Columns " + first + " to " + end);
      b.addEventListener("click", () => {
        followPlace = false;
        showPage(k, behavior());
      });
      pager.appendChild(b);
    }
    paintPager();
  }

  function paintPager() {
    [...pager.children].forEach((b, k) => b.setAttribute("aria-pressed", String(k === page)));
  }

  function showPage(k, how) {
    if (!cols.length) return;
    page = Math.max(0, Math.min(pageCount() - 1, k));
    paintPager();
    const target = cols[page * perView].el;
    colsEl.scrollTo({ left: target.offsetLeft - cols[0].el.offsetLeft, behavior: how });
  }

  // The group whose first column is nearest to the left edge. A last group
  // that cannot scroll to its own first column shows at the end.
  function pageNow() {
    pageFrame = 0;
    if (cols.length <= perView) return;
    const atEnd = colsEl.scrollLeft >= colsEl.scrollWidth - colsEl.clientWidth - 1;
    let next = pageCount() - 1;
    if (!atEnd) {
      const width = cols[perView].el.offsetLeft - cols[0].el.offsetLeft || 1;
      next = Math.round(colsEl.scrollLeft / width);
    }
    if (next !== page) {
      page = next;
      paintPager();
    }
  }

  function onColsScroll() {
    if (!pageFrame) pageFrame = requestAnimationFrame(pageNow);
  }

  // ---- keyboard: Up and Down walk the rows, Left and Right the groups ----
  function colOf(i) {
    return cols.findIndex((c) => c.rows.includes(rows[i]));
  }

  function focusRow(i) {
    if (!rows[i]) return;
    if (rows[current]) rows[current].link.tabIndex = -1;
    current = i;
    rows[i].link.tabIndex = 0;
    rows[i].link.focus({ preventScroll: true });
    const p = Math.floor(colOf(i) / perView);
    if (p !== page) showPage(p, behavior());
  }

  function jump(r) {
    if (r) view.scrollTo({ top: view.offset(r.el), behavior: behavior() });
  }

  function onKeyDown(ev) {
    const link = ev.target.closest && ev.target.closest(".rsm-map-row");
    if (!link) return;
    const i = rows.findIndex((r) => r.link === link);
    let handled = true;
    switch (ev.key) {
      case "ArrowDown":
        focusRow(Math.min(rows.length - 1, i + 1));
        break;
      case "ArrowUp":
        focusRow(Math.max(0, i - 1));
        break;
      case "ArrowRight":
      case "ArrowLeft": {
        const p = page + (ev.key === "ArrowRight" ? 1 : -1);
        if (p < 0 || p >= pageCount()) break;
        showPage(p, behavior());
        const col = cols[p * perView];
        if (col && col.rows.length) focusRow(rows.indexOf(col.rows[0]));
        break;
      }
      case "Enter":
        if (link.hasAttribute("href")) handled = false;
        else jump(rows[i]);
        break;
      default:
        handled = false;
    }
    if (handled) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }

  function onClick(ev) {
    const link = ev.target.closest && ev.target.closest(".rsm-map-row");
    if (!link || link.hasAttribute("href")) return;
    ev.preventDefault();
    jump(rows.find((r) => r.link === link));
  }

  function onFocusIn(ev) {
    const link = ev.target.closest && ev.target.closest(".rsm-map-row");
    if (!link) return;
    const i = rows.findIndex((r) => r.link === link);
    if (i < 0 || i === current) return;
    if (rows[current]) rows[current].link.tabIndex = -1;
    current = i;
    link.tabIndex = 0;
  }

  const stopFollowing = () => {
    followPlace = false;
  };
  colsEl.addEventListener("wheel", stopFollowing, { passive: true });
  colsEl.addEventListener("pointerdown", stopFollowing);
  host.addEventListener("keydown", stopFollowing);
  host.addEventListener("keydown", onKeyDown);
  host.addEventListener("click", onClick);
  host.addEventListener("focusin", onFocusIn);
  colsEl.addEventListener("scroll", onColsScroll, { passive: true });
  view.events.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("load", scheduleLayout);
  document.addEventListener("rsm:handrail-toggle", scheduleLayout);
  // The map is drawn when it shows (its box gets a size), and again when its
  // box or the paper changes. A hidden map waits until it shows.
  const hostRo = new ResizeObserver(() => {
    if (!laidOut(host)) shown = false;
    else if (!shown) layout();
    else scheduleLayout();
  });
  hostRo.observe(host);
  const paperRo = new ResizeObserver(() => {
    if (shown) scheduleLayout();
  });
  paperRo.observe(main);
  if (!scroller) paperRo.observe(document.body);
  const mo = new MutationObserver((records) => {
    if (shown && records.some((r) => outsideTheMap(main, r.target) && !inChrome(r.target))) {
      scheduleLayout();
    }
  });
  mo.observe(main, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ["data-minimap-mark"],
  });
  // A face that the page has not used yet, such as the bold of the names of
  // top-level sections, loads only once the map shows it, and wider names can
  // take another line.
  const onFonts = () => {
    if (shown) scheduleLayout();
  };
  if (document.fonts) document.fonts.addEventListener("loadingdone", onFonts);

  function teardown() {
    clearTimeout(timer);
    if (frame) cancelAnimationFrame(frame);
    if (pageFrame) cancelAnimationFrame(pageFrame);
    view.events.removeEventListener("scroll", onScroll);
    window.removeEventListener("load", scheduleLayout);
    document.removeEventListener("rsm:handrail-toggle", scheduleLayout);
    hostRo.disconnect();
    paperRo.disconnect();
    mo.disconnect();
    if (document.fonts) document.fonts.removeEventListener("loadingdone", onFonts);
    host.textContent = "";
  }

  return { host, scroller, teardown };
}
