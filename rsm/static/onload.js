// onload.js
//
// onload() - Sets up a paper. The first call also sets up the page: the
//   libraries, and the listeners on the window and the document. A host such
//   as Studio that replaces the paper's HTML calls it again on the same root,
//   and each call sets up the new HTML as on a fresh page.
// onrender() - Re-typesets math and redoes captions, asides and tooltips.
//
// The imports below resolve relative to this file's URL. A folder build and
// Studio load this file from static/, so the imports load from static/ too.
// A standalone page loads nothing: `just js-bundle` bundles this file and its
// imports into rsm-standalone.js, and the standalone build inlines that file.

import * as libs from './libraries.js';
import * as handrails from './handrails.js';
import * as keyboard from './keyboard.js';
import * as tooltips from './tooltips.js';
import * as tocarcs from './tocarcs.js';
import * as prooftree from './prooftree.js';
import * as focusmode from './focusmode.js';
import * as notation from './notation.js';
import * as reorder from './reorder.js';
import * as deplens from './deplens.js';
import * as shareview from './shareview.js';
import * as uitip from './uitip.js';
import * as minimap from './minimap.js';
import * as contents from './contents.js';
import * as copy from './copy.js';
import * as highlights from './highlights.js';
import * as margin from './margin.js';
import * as captions from './captions.js';
import * as asides from './asides.js';
import * as mathscroll from './mathscroll.js';
import * as authors from './authors.js';
import { carryPaperLook, refreshPaperLook } from './paperlook.js';

// For widgets and figures that render their own math, so they get MathJax with
// the document's notation without loading a renderer of their own.
window.rsm = Object.assign(window.rsm || {}, {
  renderMath: libs.renderMath,
  typesetMath: libs.typesetMath,
  // Resolves once all math, including math typeset after the page, is done.
  mathIdle: libs.mathIdle,
  notation: { get: notation.getMacro },
});

// Calls run one after another, so that a call never sets up HTML that the
// call before it is still setting up. The first call then waits for the page
// to settle before it shows it. A later call does not wait for that, because a
// figure that keeps changing size can keep the page from settling.
let calls = Promise.resolve();

export function onload(root = null, options = {}) {
  const run = calls.then(() => load(root || document, options));
  calls = run.catch(() => {});
  return run.then((first) => (first ? revealWhenSettled() : undefined));
}

let pageReady = false;

async function load(root, { keys = true, scroller = null, highlights: given } = {}) {
  const first = !pageReady;
  pageReady = true;
  refreshPaperLook();

  try {
    if (first) {
      // A shared view's notation must be in place before the first typeset.
      try {
        shareview.preload();
      } catch (err) {
        console.error("Reading the shared view FAILED!", err);
      }

      try {
        libs.redrawMathWhenFontsArrive();
      } catch (err) {
        console.error("Watching for the fonts FAILED!", err);
      }
    }

    // Load MathJax only when the page has math. pseudocode.js typesets the
    // math in an algorithm with MathJax too.
    if (document.querySelector('span.math, div.mathblock, pre.pseudocode')) {
      try {
        await libs.loadMathJax();
      } catch (err) {
        console.error("Loading MathJax FAILED!", err);
      }
    }

    // Load Pseudocode (idempotent)
    try {
      await libs.loadPseudocode();
    } catch (err) {
      console.error("Loading pseudocode FAILED!", err);
    }

    // Close the author block (idempotent). Runs before the handrail passes so
    // that restoreCollapse finds the block's state.
    try {
      authors.setup(root);
    } catch (err) {
      console.error("Setting up authors.js FAILED!", err);
    }

    // Plain text with LaTeX on the clipboard (listener added once)
    try {
      copy.setup();
    } catch (err) {
      console.error("Loading copy.js FAILED!", err);
    }

    // Handrails - set up event listeners once
    try {
      handrails.setup();
      // Name and wire each fold button before the collapse passes change state.
      handrails.initCollapseButtons(root);
      // Collapse blocks marked :collapsed: (subtractive: JS-off shows them open).
      handrails.collapseInitial(root);
      // Then restore the reader's own collapse choices from a previous visit.
      handrails.restoreCollapse(root);
    } catch (err) {
      console.error("Loading handrails.js FAILED!", err);
    }

    // The graph of sections - light the path of the box under the pointer
    try {
      tocarcs.setup(root);
    } catch (err) {
      console.error("Loading tocarcs.js FAILED!", err);
    }

    // Floating proof-tree rail - shows the in-view proof's step tree
    try {
      prooftree.setup(root);
    } catch (err) {
      console.error("Loading prooftree.js FAILED!", err);
    }

    // Focus mode - click a rail node to collapse the proof to its cone
    try {
      focusmode.setup(root);
    } catch (err) {
      console.error("Loading focusmode.js FAILED!", err);
    }

    // Reorder mode - opt-in drag reordering of a proof's steps
    try {
      reorder.setup(root);
    } catch (err) {
      console.error("Loading reorder.js FAILED!", err);
    }

    // Dependency lens - sticky upstream/downstream cone from a step's menu
    try {
      deplens.setup(root);
    } catch (err) {
      console.error("Loading deplens.js FAILED!", err);
    }

    // Margin column - captions (and later asides) beside the text when it fits
    try {
      margin.setup();
    } catch (err) {
      console.error("Loading margin.js FAILED!", err);
    }

    // Keyboard - set up event listeners once
    try {
      if (keys) {
        keyboard.setup(root);
      }
    } catch (err) {
      console.error("Loading keyboard.js FAILED!", err);
    }

    // In-document jumps (the rail/keyboard chrome jumps and :ref:/TOC clicks)
    // navigate by URL hash so they ride the native browser Back button. Native
    // hash navigation restores scroll but NOT focus, so move focus to the target
    // block for keyboard / screen-reader users (and again on Back).
    if (first) {
      try {
        setupBackPill();
        window.addEventListener("hashchange", () => {
          const id = decodeURIComponent(window.location.hash.slice(1));
          if (!id || id === "top") {
            // Hash cleared or jumped to the top (e.g. via the pill's own Back):
            // there is nothing to return to, so dismiss the pill.
            hideBackPill();
            return;
          }
          const el = revealHashTarget(id);
          if (!el) { hideBackPill(); return; }
          // The jump moved the reader; offer a visible handle on native Back.
          showBackPill();
        });
      } catch (err) {
        console.error("Setting up hash-focus FAILED!", err);
      }
    }

    window.__rsmInitialized = true;

    // Render initial content
    await onrender(root);

    // Initial load with a hash (e.g. a shared link to #st-inner): the native
    // anchor jump cannot reach a target that collapseInitial has folded shut,
    // so expand its collapsed ancestors, then scroll it into view and focus it.
    // No back pill here: the reader arrived at this hash, there is nothing to
    // return to. New HTML in an open page does not move the reader.
    if (first) {
      try {
        revealHashTarget(decodeURIComponent(window.location.hash.slice(1)));
      } catch (err) {
        console.error("Initial hash reveal FAILED!", err);
      }
    }

    // Notation pane (Document scope of the sidebar) - built after the first
    // typeset so the live LaTeX preview has the math renderer available.
    try {
      notation.mountNotationPanel(root);
      // A symbol in the text opens Notation with that symbol selected.
      notation.setupSymbolEntry();
      // The notation buttons are created here, after the initial createTooltips
      // pass, so bind tooltips again (idempotent via :not(.tooltipstered)).
      tooltips.createTooltips();
    } catch (err) {
      console.error("Loading notation panel FAILED!", err);
    }

    if (first) {
      try {
        notation.announceChangedNotation();
      } catch (err) {
        console.error("Announcing changed notation FAILED!", err);
      }
    }

    // Interface tooltips for the sidebar's controls.
    try {
      uitip.setup();
    } catch (err) {
      console.error("Loading interface tooltips FAILED!", err);
    }

    // Shareable view: wire "Copy this view" and restore a ?view= link if present.
    // Runs after the first render so the rail, folds, and layout are in place.
    try {
      shareview.setup(root);
    } catch (err) {
      console.error("Loading shareview.js FAILED!", err);
    }
    // If the page is still loading after 3 s, the pre-paint script calls this
    // to place the reader before it shows the page (rsm-y87).
    if (first) window.__rsmPlace = placeReaderEarly;

    // Reader highlights, drawn after the first typeset so that each formula is
    // in place.
    try {
      highlights.setup(root, { highlights: given });
    } catch (err) {
      console.error("Loading highlights.js FAILED!", err);
    }

    // Document minimap. Mounted after the first typeset so the marks are
    // measured against rendered math.
    try {
      minimap.setup(root, { scroller });
    } catch (err) {
      console.error("Loading minimap.js FAILED!", err);
    }

    // The Contents card's List and Graph: the sections on screen, the keyboard
    try {
      contents.setup(root, { scroller });
    } catch (err) {
      console.error("Loading contents.js FAILED!", err);
    }

  } catch (err) {
    console.error("An error occurred during initialization:", err);
  }
  return first;
}

// How long the manuscript must keep its size before the page is shown. A
// figure's own script (a plot or a widget) can still be drawing after RSM is
// done, and RSM cannot know when it finishes, so it waits for the sizes to stop
// changing instead. The pre-paint script shows the page after 3 s regardless.
const QUIET_MS = 500;

// Resolves once el has not changed size for ms milliseconds.
function untilQuiet(el, ms) {
  return new Promise((resolve) => {
    if (!el || !window.ResizeObserver) {
      requestAnimationFrame(() => requestAnimationFrame(resolve));
      return;
    }
    let timer = null;
    const ro = new ResizeObserver(() => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        ro.disconnect();
        resolve();
      }, ms);
    });
    ro.observe(el);
  });
}

// Scroll to a shared view's anchor, or else to the #target. Returns the
// #target element, or null.
function placeReader() {
  try {
    if (shareview.placeSharedAnchor()) return null;
    const id = decodeURIComponent(window.location.hash.slice(1));
    const target = id && id !== "top" ? document.getElementById(id) : null;
    if (target) target.scrollIntoView({ block: "start", behavior: "instant" });
    return target;
  } catch (err) {
    console.error("Placing the reader FAILED!", err);
    return null;
  }
}

// Only the reader's own input counts: RSM's scrolling to the target fires
// scroll events too, and must not stop the second placement.
const READER_INPUT = ["wheel", "touchstart", "pointerdown", "keydown"];
let readerActed = false;
const noteReaderInput = () => { readerActed = true; };

// Called by the pre-paint script just before it shows a page that has not
// settled. A reader who acts on the shown page keeps their place: the target
// is not placed again once the page settles.
function placeReaderEarly() {
  placeReader();
  for (const type of READER_INPUT) {
    window.addEventListener(type, noteReaderInput, { capture: true, passive: true });
  }
}

// A built page is hidden below its header until its layout has settled
// (rsm-hc8, see the pre-paint script in builder.py and html.rsm-loading in
// braiid.css). Math typesetting can load font files that arrive later still,
// so wait for those too. A shared view's anchor, or else the #target, is
// placed last, then the page is shown, so nothing moves after the reveal. If
// the pre-paint script showed the page first, the reader is placed again here,
// so the page moves only by how far the layout shifted since then, unless the
// reader has scrolled, clicked or pressed a key in the meantime.
async function revealWhenSettled() {
  try {
    await libs.mathIdle();
  } catch (err) {
    console.error("Waiting for math FAILED!", err);
  }
  try {
    if (document.fonts) await document.fonts.ready;
  } catch (err) {
    console.error("Waiting for fonts FAILED!", err);
  }
  await untilQuiet(document.querySelector(".manuscript"), QUIET_MS);
  for (const type of READER_INPUT) {
    window.removeEventListener(type, noteReaderInput, { capture: true });
  }
  const target = readerActed ? null : placeReader();
  // __rsmShown is set once the page is shown and its fade is over; a page
  // with no pre-paint script (an RSM fragment placed in another page) was
  // never hidden.
  if (window.__rsmReveal) window.__rsmReveal();
  else window.__rsmShown = true;
  // Focus could not move to the target while it was hidden.
  if (target) target.focus({ preventScroll: true });
}

let renderInProgress = false;

export async function onrender(root = null) {
  if (renderInProgress) {
    return;
  }
  renderInProgress = true;

  if (!root) root = document;

  try {
    // Re-typeset math
    try {
      await libs.typesetMath(root);
    } catch (err) {
      console.error("Math typeset FAILED!", err);
    }

    // Render pseudocode elements that haven't been rendered yet
    try {
      const elements = root.querySelectorAll("pre.pseudocode:not(.rendered)");
      if (elements.length && window.pseudocode) {
        await libs.loadMathJax();
        elements.forEach(el => {
          const host = el.closest("[data-caption-name]");
          pseudocode.renderElement(el, {
            lineNumber: true,
            noEnd: true,
          });
          el.classList.add("rendered");
          // pseudocode.js numbers captions with its own page-wide count, so
          // the caption gets RSM's name and number for the block instead.
          const keyword = host && host.querySelector(
            ".ps-algorithm.with-caption > .ps-line:first-child > .ps-keyword"
          );
          if (keyword) keyword.textContent = host.dataset.captionName + " ";
        });
        libs.refreshMathStyles();
      }
    } catch (err) {
      console.error("Pseudocode render FAILED!", err);
    }

    // Wide display math: a Tab stop only while it overflows (idempotent)
    try {
      mathscroll.setup(root).catch((err) => console.error("Setting up mathscroll.js FAILED!", err));
    } catch (err) {
      console.error("Setting up mathscroll.js FAILED!", err);
    }

    // Captions into the margin column (idempotent, picks up replaced DOM)
    try {
      captions.setup(root);
    } catch (err) {
      console.error("Placing captions FAILED!", err);
    }

    // Asides: into the margin column, or closed below their block (idempotent)
    try {
      asides.setup(root);
    } catch (err) {
      console.error("Setting up asides FAILED!", err);
    }

    // Tooltipster - already idempotent with :not(.tooltipstered) selector
    try {
      tooltips.createTooltips();
    } catch (err) {
      console.error("Loading tooltips FAILED!", err);
    }

  } catch (err) {
    console.error("An error occurred during render:", err);
  } finally {
    renderInProgress = false;
  }
}


// --- Back pill -------------------------------------------------------------
// Move focus (and, when needed, the viewport) to the block named by a URL hash,
// opening any collapsed fold it sits inside first so focus never lands on hidden
// content. Shared by the hashchange handler and the initial load. Returns the
// target element, or null when the hash is empty, "top", or names no element.
function revealHashTarget(id) {
  if (!id || id === "top") return null;
  const el = document.getElementById(id);
  if (!el) return null;
  if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1");
  const opened = handrails.expandAncestorsTo(el);
  const switched = selectTabsTo(el);
  // Native hash navigation restores scroll but NOT focus, so move focus here.
  el.focus({ preventScroll: true });
  handrails.highlightTarget(el);
  // When we had to expand a fold or select a tab, the native jump scrolled while
  // the target was still hidden, so its position is stale: reposition it into view.
  if (opened || switched) el.scrollIntoView({ block: "center" });
  return el;
}


// A target inside a tab that is not selected is display:none, so the native jump
// cannot reach it. Check the radio input of its tab (braiid.css shows the panel
// after a checked input; tabs do not nest). Returns whether the tab changed.
function selectTabsTo(el) {
  const panel = el.closest(".tabs > .tab");
  const radio = panel && document.getElementById(panel.dataset.tab);
  if (!radio || radio.checked) return false;
  radio.checked = true;
  return true;
}


// A transient, visible affordance over the native browser Back button. After an
// in-document jump (a hashchange to a block) the pill appears; clicking it calls
// history.back() to return the reader. It owns NO navigation state: native
// history is the source of truth, this is purely a discoverable, demoable handle
// on it. Dismisses on Back (the hash clears), when the reader scrolls away, or
// after BACK_PILL_HIDE_MS with no use.
const BACK_PILL_HIDE_MS = 8000;
let __backPillScroll = null;
let __backPillTimer = null;

function setupBackPill() {
  if (document.querySelector(".rsm-back-pill")) return;
  const pill = document.createElement("button");
  pill.type = "button";
  pill.className = "rsm-back-pill";
  pill.setAttribute("aria-label", "Back to where you were");
  pill.innerHTML = '<span class="rsm-back-pill-arrow" aria-hidden="true">←</span> Back';
  pill.addEventListener("click", () => window.history.back());
  pill.addEventListener("pointerenter", clearBackPillTimer);
  pill.addEventListener("focusin", clearBackPillTimer);
  pill.addEventListener("pointerleave", () => startBackPillTimer(pill));
  pill.addEventListener("focusout", () => startBackPillTimer(pill));
  carryPaperLook(pill);
  document.body.appendChild(pill);
}

// A new jump can happen while the pointer is on the pill or the pill has
// focus, so the hover and focus check runs here and not only in the listeners.
function startBackPillTimer(pill) {
  clearBackPillTimer();
  if (!pill.classList.contains("is-visible")) return;
  if (pill.matches(":hover") || pill.contains(document.activeElement)) return;
  __backPillTimer = setTimeout(hideBackPill, BACK_PILL_HIDE_MS);
}

function clearBackPillTimer() {
  if (__backPillTimer !== null) {
    clearTimeout(__backPillTimer);
    __backPillTimer = null;
  }
}

function showBackPill() {
  const pill = document.querySelector(".rsm-back-pill");
  if (!pill) return;
  pill.classList.add("is-visible");
  // Transient: once the reader resumes reading (scrolls well away from the
  // landing point) the pill dismisses, so it never becomes pinned chrome.
  const landingY = window.scrollY;
  if (__backPillScroll) window.removeEventListener("scroll", __backPillScroll);
  __backPillScroll = () => {
    if (Math.abs(window.scrollY - landingY) > window.innerHeight * 0.33) hideBackPill();
  };
  window.addEventListener("scroll", __backPillScroll, { passive: true });
  startBackPillTimer(pill);
}

function hideBackPill() {
  const pill = document.querySelector(".rsm-back-pill");
  if (pill) pill.classList.remove("is-visible");
  clearBackPillTimer();
  if (__backPillScroll) {
    window.removeEventListener("scroll", __backPillScroll);
    __backPillScroll = null;
  }
}
