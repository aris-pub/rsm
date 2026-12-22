// shareview.js
//
// Shareable presentation-state link ("read it the way I read it"). A reader's
// constructed view (fold state, logic-preserving reorder order, notation
// rebindings, the pinned blocks, and the block at the top of the window with its
// offset) is captured on demand into a ?view= URL token and restored on load,
// turning a private reading into researcher-to-researcher communication.
//
// Design (potf-44f, approved): the capture is an explicit, named act ("Copy this
// view" in the document-scope sidebar); the per-block "Copy link" stays the
// canonical anchor. State rides a QUERY param, never the #fragment (which is a
// hard contract: focus + native Back + back-pill). The token is read once on
// load and stripped via replaceState so that contract is left byte-untouched.
// The sender's view is applied TRANSIENTLY (never overwriting the recipient's
// own saved reading); a quiet "Shared view / Reset to original" pill, shown only
// when a view is loaded, returns the recipient to the pristine paper.

import { collapseKey, blockKey, blockByKey, openHandrail, closeHandrail, withoutPersist, launchToast } from "./handrails.js";
import { extractModel, applyToBody, flatten, isValidOrder } from "./reorder.js";
import { getNotationMacros, listNotation } from "./notation.js";
import { currentPins, pinTarget } from "./tooltips.js";
import { carryPaperLook } from "./paperlook.js";

const SCHEMA = 1;

// --- token (de)serialization: compact, URL-safe, UTF-8 clean ----------------
function encodeToken(state) {
  const json = JSON.stringify(state);
  const utf8 = new TextEncoder().encode(json);
  let bin = "";
  for (const b of utf8) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function decodeToken(token) {
  let s = token.replace(/-/g, "+").replace(/_/g, "/");
  while (s.length % 4) s += "=";
  const bin = atob(s);
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return JSON.parse(new TextDecoder().decode(bytes));
}

// --- capture ----------------------------------------------------------------
const isDagStep = (el) => !el.closest(".calc");

// A block inside a fold is display:none: its rect is all zeros, so without this
// check it would look like it sits exactly at the top of the window.
function isShown(el) {
  if (!el.getClientRects().length) return false;
  const up = el.parentElement;
  return !(up && up.closest(".hide, .hr-collapsed"));
}

// The block at the top of the reading viewport, to land the recipient where the
// sender was: the shown block (with a key) on screen whose top is closest to the
// window's top, with that top in px (negative when it starts above the window).
function currentAnchor() {
  let best = null;
  let bestDist = Infinity;
  const vh = window.innerHeight;
  for (const hr of document.querySelectorAll(".manuscript .hr[id]")) {
    if (hr.closest(".rsm-source") || !isShown(hr)) continue;
    const r = hr.getBoundingClientRect();
    if (r.bottom <= 0 || r.top >= vh) continue;
    const key = blockKey(hr);
    if (!key) continue;
    const dist = Math.abs(r.top);
    // A block and its first child often share a top to within a pixel. Keep
    // the outer one, which comes first and is usually the labelled block.
    if (dist < bestDist - 2) {
      best = { key, top: Math.round(r.top) };
      bestDist = dist;
    }
  }
  return best;
}

export function captureState() {
  const state = { v: SCHEMA };

  // (Rail scope is intentionally NOT captured: prooftree.js already persists it
  // and auto-switches it by scroll, so restoring it here would fight that and
  // add no real value; the restored anchor drives the scope naturally.)

  // Folds: only deviations from the author's default (data-start-collapsed), so
  // the token stays compact and reproduces the sender's view exactly on restore.
  const folds = {};
  for (const hr of document.querySelectorAll(".hr")) {
    if (hr.closest(".rsm-source")) continue;
    const key = collapseKey(hr);
    if (!key) continue;
    const def = hr.hasAttribute("data-start-collapsed");
    const cur = hr.classList.contains("hr-collapsed");
    if (cur !== def) folds[key] = cur;
  }
  if (Object.keys(folds).length) state.folds = folds;

  // Reorder: a proof's current flat step order, only if it has actually been
  // reordered (its steps carry data-state-idx, set on reorder, and the current
  // order differs from ascending build order).
  const order = {};
  for (const proof of document.querySelectorAll(".proof[data-nodeid]")) {
    const proofKey = blockKey(proof);
    if (!proofKey) continue;
    const steps = [...proof.querySelectorAll(".step")].filter(isDagStep);
    if (steps.length < 2) continue;
    if (!steps.some((s) => s.dataset.stateIdx != null)) continue;
    const cur = steps.map((s) => blockKey(s) || "");
    const sorted = [...steps]
      .sort((a, b) => Number(a.dataset.stateIdx) - Number(b.dataset.stateIdx))
      .map((s) => blockKey(s) || "");
    if (cur.join(",") !== sorted.join(",")) order[proofKey] = cur;
  }
  if (Object.keys(order).length) state.order = order;

  // Notation rebindings: the macros the reader renamed (current != author default).
  const notation = {};
  try {
    for (const e of listNotation()) {
      if (e.current !== e.default) notation[e.macro] = e.current;
    }
  } catch {
    /* no notation in this document */
  }
  if (Object.keys(notation).length) state.notation = notation;

  // The pinned blocks, newest first.
  const pins = currentPins()
    .filter((t) => t.startsWith("#"))
    .map((t) => document.getElementById(decodeURIComponent(t.slice(1))))
    .map((el) => el && blockKey(el))
    .filter(Boolean);
  if (pins.length) state.pins = pins;

  const anchor = currentAnchor();
  if (anchor) {
    state.anchor = anchor.key;
    state.anchorTop = anchor.top;
  }

  return state;
}

// --- restore ----------------------------------------------------------------
// Apply the sender's notation rebindings transiently: mutate the shared macros
// object directly, never setMacro, so the recipient's own localStorage is left
// alone. This runs before the first typeset (preload), so the math is typeset
// once, already with the sender's symbols.
function restoreNotation(state) {
  if (!state.notation) return;
  try {
    const macros = getNotationMacros();
    for (const [m, latex] of Object.entries(state.notation)) macros[m] = latex;
  } catch {
    /* notation unavailable; skip */
  }
}

function restoreFolds(state) {
  withoutPersist(() => {
    for (const hr of document.querySelectorAll(".hr")) {
      if (hr.closest(".rsm-source")) continue;
      const key = collapseKey(hr);
      if (!key) continue;
      const target =
        state.folds && key in state.folds
          ? state.folds[key]
          : hr.hasAttribute("data-start-collapsed");
      const cur = hr.classList.contains("hr-collapsed");
      if (target && !cur) closeHandrail(hr);
      else if (!target && cur) openHandrail(hr);
    }
  });
}

function restoreOrder(state) {
  if (!state.order) return;
  for (const [proofKey, keys] of Object.entries(state.order)) {
    try {
      const proof = blockByKey(proofKey);
      if (!proof || !Array.isArray(keys)) continue;
      const railItem = document.querySelector(
        `.proof-rail-item[data-proof="${proof.dataset.nodeid}"]`,
      );
      if (!railItem) continue;
      const model = extractModel(railItem);
      if (!model) continue;
      const ord = keys.map((k) => blockByKey(k)?.dataset.nodeid);
      const rank = new Map(ord.map((id, i) => [id, i]));
      const at = (id) => (rank.has(id) ? rank.get(id) : 1e9);
      const newChildren = new Map(model.children);
      for (const [k, ids] of model.children) {
        newChildren.set(k, [...ids].sort((a, b) => at(a) - at(b)));
      }
      if (!isValidOrder(model, flatten(newChildren))) continue;
      // Tag build index so the State panel stays bound to each step after the
      // reflow (mirrors reorder.js activate).
      for (const s of model.byId.values()) s.bodyEl.dataset.stateIdx = String(s.idx);
      applyToBody(model, newChildren);
    } catch {
      /* a single unrestorable proof must not abort the rest */
    }
  }
}

// Show the sender's pins in the Pinned view for this visit only. Pins are kept
// in memory, never saved, and the transient flag stops the sidebar from saving
// "Pinned" as the recipient's open view. Each new pin goes on top, so the
// oldest is pinned first.
function restorePins(state) {
  if (!Array.isArray(state.pins)) return;
  for (const key of [...state.pins].reverse()) {
    const el = blockByKey(key);
    if (!el || !el.id) continue;
    try {
      pinTarget("#" + el.id, el, { transient: true });
    } catch {
      /* pinning unavailable, skip */
    }
  }
}

// Scroll so the anchor's top sits where it sat for the sender. Tokens made
// before anchorTop existed land it at the top, as scrollIntoView did.
function placeAnchor(state) {
  const el = blockByKey(state.anchor);
  if (!el) return;
  const want = Number(state.anchorTop) || 0;
  const d = el.getBoundingClientRect().top - want;
  if (Math.abs(d) > 0.5) window.scrollTo({ top: window.scrollY + d, behavior: "instant" });
}

// The anchor of the shared view being restored, placed once the page has
// settled (onload.js, rsm-hc8), just before the page is shown. If the page is
// shown before it settles, the anchor is placed then too (rsm-y87).
let pendingAnchor = null;

// Place a shared view's anchor. Returns whether there was one to place.
export function placeSharedAnchor() {
  const state = pendingAnchor;
  if (!state || !blockByKey(state.anchor)) return false;
  placeAnchor(state);
  return true;
}

// Apply a decoded view, except its notation, which preload() applied already.
// Folds, reorder and the pin change the layout, so the anchor is placed after
// them.
function applyState(state) {
  if (!state || state.v !== SCHEMA) {
    launchToast("This shared view was made for a different version.", "error");
    return false;
  }
  restoreFolds(state);
  restoreOrder(state);
  restorePins(state);
  pendingAnchor = state;
  return true;
}

// --- the "Shared view / Reset to original" pill -----------------------------
function showResetPill() {
  if (document.querySelector(".rsm-shared-pill")) return;
  const pill = document.createElement("div");
  pill.className = "rsm-shared-pill is-visible";
  pill.setAttribute("role", "status");
  pill.setAttribute("aria-live", "polite");
  pill.innerHTML =
    '<span class="rsm-shared-pill-label">Shared view</span>' +
    '<button type="button" class="rsm-shared-pill-reset">Reset to original</button>' +
    '<button type="button" class="rsm-shared-pill-x" aria-label="Dismiss">×</button>';
  // Reset returns to the pristine paper: the ?view param was already stripped,
  // so a reload restores the recipient's own (or the author's default) reading.
  pill.querySelector(".rsm-shared-pill-reset").addEventListener("click", () => {
    window.location.reload();
  });
  pill.querySelector(".rsm-shared-pill-x").addEventListener("click", () => {
    pill.remove();
  });
  carryPaperLook(pill);
  document.body.appendChild(pill);
}

function stripViewParam() {
  try {
    const u = new URL(window.location.href);
    if (!u.searchParams.has("view")) return;
    u.searchParams.delete("view");
    window.history.replaceState(null, "", u.pathname + u.search + u.hash);
  } catch {
    /* replaceState unavailable: leave the URL as-is */
  }
}

// --- the "Copy this view" action --------------------------------------------
function shareUrlForCurrentView() {
  let base;
  try {
    base = window.self !== window.parent ? window.parent.location.href : window.location.href;
  } catch {
    base = window.location.href;
  }
  const u = new URL(base);
  u.hash = "";
  u.searchParams.set("view", encodeToken(captureState()));
  return u.toString();
}

async function copyView() {
  try {
    window.focus(); // clipboard.writeText needs a focused document (see copyLink)
    await navigator.clipboard.writeText(shareUrlForCurrentView());
    launchToast("View link copied: it opens the manuscript arranged the way you have it.", "success");
  } catch {
    launchToast("Could not copy the view link.", "error");
  }
}

// The ?view token as decoded by preload(), so setup() does not decode it again.
// Its state is null when the token cannot be decoded.
let shared = null;

// Read the ?view token and apply only its notation. onload.js calls this before
// the first typeset, so the math is typeset once with the sender's notation.
export function preload() {
  let token = null;
  try {
    token = new URLSearchParams(window.location.search).get("view");
  } catch {
    token = null;
  }
  if (!token) return;
  let state = null;
  try {
    state = decodeToken(token);
  } catch {
    state = null;
  }
  shared = { state };
  if (state && state.v === SCHEMA) restoreNotation(state);
}

export function setup(root = document) {
  // Wire the document-scope "Copy this view" button (delegated, survives the
  // rail being re-rendered).
  if (!window.__shareviewWired) {
    window.__shareviewWired = true;
    document.addEventListener("click", (ev) => {
      const btn = ev.target.closest && ev.target.closest(".rail-share-view");
      if (btn) {
        ev.preventDefault();
        copyView();
      }
    });
  }

  // Restore a shared view, if the URL carries one.
  if (!shared) return;
  const { state } = shared;
  shared = null;
  let ok = false;
  try {
    ok = state ? applyState(state) : false;
  } catch {
    ok = false;
  }
  // Strip the param either way so the #fragment contract and copyLink stay clean.
  stripViewParam();
  if (ok) showResetPill();
}
