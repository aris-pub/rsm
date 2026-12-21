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
// Off switches: the author's :config: { :no-minimap: } (body[data-minimap])
// and the reader's Reading view toggle (html[data-reading-minimap], persisted in
// the rsm-reading localStorage object by prooftree.js).

import { isTouch } from "./touch.js";
import { isPhone, watchPhone } from "./phone.js";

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
  if (!document.body || document.body.getAttribute("data-minimap") === "false") return;
  const main = root.querySelector("main.manuscriptwrapper");
  if (!main) return;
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

function headingText(section) {
  const h =
    section.querySelector(":scope > .heading.hr .hr-content-zone :is(h1,h2,h3,h4,h5,h6)") ||
    section.querySelector(":scope > :is(h1,h2,h3,h4,h5,h6)") ||
    section.querySelector(":scope > .heading :is(h1,h2,h3,h4,h5,h6)");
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
  // search matches. Changes inside the strip itself are left out.
  const mo = new MutationObserver((records) => {
    if (records.some((r) => !nav.contains(r.target))) scheduleCompute();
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
