// asides.js
//
// An aside is written below the block that calls it (the transformer puts it
// there), so with scripting off it is simply shown there, open. Once this
// script runs, html.has-asides is set (the builder's pre-paint script sets it
// even earlier, so there is no jump) and braiid.css takes over:
//
// The call of an aside is the phrase the aside is about (a.aside-phrase).
//
// - With the margin column on (marginOn() in margin.js), every aside sits
//   in the column level with its phrase, sharing the column and its push-down
//   with captions.
// - Otherwise each aside is hidden, and its phrase opens and closes it in place
//   below its block. Except on a touch page (html.touch), hovering the phrase
//   of a closed aside shows a preview of it.
//
// Either way, hovering or focusing a phrase lights its aside and the other way
// around (OPEN and LIT classes below). A touch page has no hover: there, next
// to the margin column, a tap on the phrase or on the aside lights the pair
// and a second tap ends it, and only keyboard focus lights by focus.

import { addMarginItem, marginOn } from "./margin.js";
import { isTouch, lastInputWasKey, onSetChange } from "./touch.js";

export const READY_CLASS = "has-asides";
const OPEN = "rsm-aside-open";
const LIT = "rsm-aside-lit";
const MARKERS = ".manuscriptwrapper a.aside-phrase";

let listening = false;
// The phrase whose pair keyboard focus lit on a touch page.
let keyLit = null;

function asideOf(marker) {
  const id = (marker.getAttribute("href") || "").replace(/^#/, "");
  const el = id && document.getElementById(id);
  return el && el.matches(".aside") ? el : null;
}

function markerOf(aside) {
  return document.getElementById("call-" + aside.id);
}

export function setup(root = document) {
  document.documentElement.classList.add(READY_CLASS);
  for (const marker of root.querySelectorAll(MARKERS)) {
    const aside = asideOf(marker);
    if (!aside) continue;
    marker.setAttribute("aria-controls", aside.id);
    addMarginItem(marker, aside);
  }
  syncExpanded();
  if (listening) return;
  listening = true;

  document.addEventListener("click", onClick);
  document.addEventListener("keydown", onKeydown);
  document.addEventListener("mouseover", onPointer);
  document.addEventListener("mouseout", onPointer);
  document.addEventListener("focusin", onFocus);
  document.addEventListener("focusout", onFocus);
  window.addEventListener("hashchange", openHashTarget);
  openHashTarget();
  // The phrase is a toggle only while the column is off. The column turns on
  // and off with the window width too, not only with a class, and margin.js
  // lays out after every such change.
  document.addEventListener("rsm:margin-layout", syncExpanded);
  // A pair that a tap lit has no second tap in the mouse set, and a pair that
  // the pointer lit has no pointer to leave it in the touch set.
  onSetChange(() => {
    keyLit = null;
    for (const el of document.querySelectorAll("." + LIT)) el.classList.remove(LIT);
  });
}

function syncExpanded() {
  const toggles = !marginOn();
  for (const marker of document.querySelectorAll(MARKERS)) {
    const aside = asideOf(marker);
    if (!aside) continue;
    if (toggles) {
      marker.setAttribute("aria-expanded", String(aside.classList.contains(OPEN)));
    } else {
      marker.removeAttribute("aria-expanded");
    }
  }
}

export function toggle(marker, open) {
  const aside = asideOf(marker);
  if (!aside) return;
  const now = open === undefined ? !aside.classList.contains(OPEN) : open;
  aside.classList.toggle(OPEN, now);
  if (!marginOn()) marker.setAttribute("aria-expanded", String(now));
  if (now) closePreview(marker);
}

function closestMarker(target) {
  return target && target.closest ? target.closest(MARKERS) : null;
}

function onClick(ev) {
  const marker = closestMarker(ev.target);
  if (marker && asideOf(marker)) {
    // The aside is right beside the phrase or opens below its block, so the
    // link's jump would only move the reader away from the text.
    ev.preventDefault();
    const aside = asideOf(marker);
    if (marginOn()) {
      if (isTouch()) tapLight(marker, aside);
      return;
    }
    toggle(marker);
    // With a mouse, focus lights the phrase of the aside that a click opens
    // below its block. On a touch page focus lights nothing, so the tap
    // lights the pair while the aside is open. A block can have several open
    // asides, and the light is on the one that was opened last.
    if (isTouch()) {
      keyLit = null;
      if (aside.classList.contains(OPEN)) lightOnly(marker, aside);
      else light(marker, aside, false);
    }
    return;
  }
  if (!isTouch() || !marginOn()) return;
  // A link or a button inside the aside acts on its own.
  if (ev.target.closest("a[href], button")) return;
  const pair = pairFrom(ev.target);
  if (pair) tapLight(pair.marker, pair.aside);
}

function tapLight(marker, aside) {
  keyLit = null;
  if (aside.classList.contains(LIT)) light(marker, aside, false);
  else lightOnly(marker, aside);
}

// On a touch page one pair is lit at a time, so a tap or keyboard focus on
// another pair moves the light to that pair.
function lightOnly(marker, aside) {
  for (const el of document.querySelectorAll("." + LIT)) el.classList.remove(LIT);
  light(marker, aside, true);
}

function onKeydown(ev) {
  if (ev.key !== " " && ev.key !== "Spacebar") return;
  const marker = closestMarker(ev.target);
  if (!marker || !asideOf(marker)) return;
  // Enter already clicks a link. Space is added because the phrase also
  // carries aria-expanded, and readers expect Space to work on a toggle.
  ev.preventDefault();
  ev.stopPropagation();
  if (!marginOn()) toggle(marker);
}

function light(marker, aside, on) {
  marker.classList.toggle(LIT, on);
  aside.classList.toggle(LIT, on);
}

function pairFrom(target) {
  if (!target || !target.closest) return null;
  const marker = target.closest(MARKERS);
  if (marker) {
    const aside = asideOf(marker);
    return aside ? { marker, aside } : null;
  }
  const aside = target.closest(".manuscriptwrapper .aside");
  if (!aside) return null;
  const m = markerOf(aside);
  return m ? { marker: m, aside } : null;
}

function onPointer(ev) {
  // A tap sends these events too, and the pair would stay lit after it.
  if (isTouch()) return;
  const pair = pairFrom(ev.target);
  if (!pair) return;
  const into = pairFrom(ev.relatedTarget);
  if (into && into.aside === pair.aside) return;
  light(pair.marker, pair.aside, ev.type === "mouseover");
}

function onFocus(ev) {
  const marker = closestMarker(ev.target);
  if (!marker) return;
  const aside = asideOf(marker);
  if (!aside) return;
  const on = ev.type === "focusin";
  if (isTouch()) {
    // A tap moves focus to the phrase too, and on a touch page only the tap
    // changes whether the pair is lit. When focus leaves, the pair is unlit
    // only if keyboard focus lit it.
    if (on ? !lastInputWasKey() : keyLit !== marker) return;
    keyLit = on ? marker : null;
    if (on) {
      lightOnly(marker, aside);
      return;
    }
  }
  light(marker, aside, on);
}

function openHashTarget() {
  const id = decodeURIComponent((location.hash || "").slice(1));
  const aside = id && document.getElementById(id);
  if (!aside || !aside.matches(".aside")) return;
  const marker = markerOf(aside);
  if (marker) toggle(marker, true);
}

// The hover preview of a closed aside is the reference preview (tooltips.js).
function closePreview(marker) {
  const $ = window.jQuery;
  if (!$ || !marker.classList.contains("tooltipstered")) return;
  try {
    $(marker).tooltipster("close");
  } catch (err) {
    // no tooltip instance yet
  }
}

export function previewWanted(marker) {
  const aside = asideOf(marker);
  if (!aside || marginOn()) return false;
  if (aside.classList.contains(OPEN)) return false;
  return !isTouch();
}
