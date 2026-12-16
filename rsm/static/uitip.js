// uitip.js
//
// Interface tooltips: one small label for the controls of the reader interface
// (the sidebar strip and panel, the pin control in reference previews, the
// mail and ORCID icons next to an author's name). They
// are deliberately distinct from the reference previews (tooltipster), which
// show manuscript content. A control opts in with data-tip="Label".
//
// The label shows after a short hover-intent delay, or at once on keyboard
// focus, and is linked to its control with aria-describedby. Strip buttons and
// the panel's list/graph buttons that are pressed need no label.
//
// A touch page (touch.js) has no pointer to rest on a control. There a press
// of LONG_PRESS_MS on a control shows its label and does not press the
// control, and a tap on a disabled control shows its label, which says why it
// is disabled. Such a label closes on the next tap, which does nothing else,
// or after SHOWN_MS, as the label of a minimap mark does.

import {
  isTouch, lastInputWasKey, LONG_PRESS_MS, closesOnTapOutside, spendPress,
  onSetChange,
} from "./touch.js";

const SCOPE = [
  ".rail-strip [data-tip]",
  ".proof-rail [data-tip]",
  ".tooltipster-content .ref-pin[data-tip]",
  ".author-contact[data-tip]",
].join(", ");

const SHOWN_MS = 3000;

let wired = false;

export function setup() {
  if (wired) return;
  if (!document.querySelector(".rail-strip, .proof-rail, .author-contact[data-tip]")) return;
  wired = true;

  const tip = document.createElement("div");
  tip.className = "ui-tip";
  tip.id = "rsm-ui-tip";
  tip.setAttribute("role", "tooltip");
  // Out of the accessibility tree (and the page) until it has a label to show.
  tip.hidden = true;
  document.body.appendChild(tip);

  let timer = null;
  let owner = null;
  // Whether a press or a tap opened the label that shows.
  let byFinger = false;
  let holdTimer = null;
  let shownTimer = null;
  // The control that a finger is on, on a touch page.
  let pressed = null;

  function place(el) {
    const b = el.getBoundingClientRect();
    tip.style.left = "0px";
    tip.style.top = "0px";
    tip.hidden = false;
    tip.classList.add("on");
    const w = tip.offsetWidth;
    const h = tip.offsetHeight;
    let x;
    let y;
    const inStrip = el.closest(".rail-strip");
    if (inStrip && !document.documentElement.classList.contains("rail-phone")) {
      // Desktop strip: beside the button, into the page.
      x = b.right + 10;
      y = b.top + (b.height - h) / 2;
    } else {
      x = b.left + (b.width - w) / 2;
      y = b.top - h - 8;
      if (y < 8) y = b.bottom + 8;
    }
    x = Math.max(8, Math.min(x, window.innerWidth - w - 8));
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }

  function reveal(el) {
    const text = el.dataset.tip;
    if (!text || !el.isConnected) return;
    tip.textContent = text;
    owner = el;
    el.setAttribute("aria-describedby", tip.id);
    place(el);
  }

  function show(el, now) {
    clearTimeout(timer);
    timer = setTimeout(() => reveal(el), now ? 0 : 350);
  }

  function hide() {
    clearTimeout(timer);
    clearTimeout(shownTimer);
    byFinger = false;
    tip.classList.remove("on");
    tip.hidden = true;
    if (owner) owner.removeAttribute("aria-describedby");
    owner = null;
  }

  function showByFinger(el) {
    hide();
    reveal(el);
    byFinger = owner === el;
  }

  function hideSoon() {
    clearTimeout(shownTimer);
    shownTimer = setTimeout(hide, SHOWN_MS);
  }

  const eligible = (el) =>
    el &&
    !(
      el.closest(".rail-strip, .rail-toc-switch") &&
      el.getAttribute("aria-pressed") === "true"
    );

  document.addEventListener("mouseover", (ev) => {
    // A tap sends this event too.
    if (isTouch()) return;
    const el = ev.target.closest && ev.target.closest(SCOPE);
    if (el && eligible(el)) {
      show(el, false);
    } else if (owner) {
      if (!owner.contains(ev.target)) hide();
    } else {
      // No tip is showing yet, but a hover-intent timer may be pending for a
      // control the pointer has now left: its owner is still null, so the
      // branch above cannot catch it. Cancel it, or the tip pops up 350ms later
      // beside a control the cursor already left.
      clearTimeout(timer);
    }
  });
  // A press moves focus too, and that must not close the label that the press
  // opened.
  document.addEventListener("focusin", (ev) => {
    if (byFinger) return;
    const el = ev.target.closest && ev.target.closest(SCOPE);
    if (el && eligible(el) && el.matches(":focus-visible")) show(el, true);
    else hide();
  });
  document.addEventListener("focusout", () => {
    if (!byFinger) hide();
  });
  document.addEventListener("click", hide, true);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") hide();
  });
  window.addEventListener("scroll", hide, { passive: true });

  // touch.js stops a press that only closes something, so that press never
  // gets here and shows no label.
  document.addEventListener("pointerdown", (ev) => {
    clearTimeout(holdTimer);
    pressed = null;
    if (!isTouch()) return;
    const el = ev.target.closest && ev.target.closest(SCOPE);
    if (!el || !eligible(el)) return;
    // The press itself is asked here, not the set: only a finger or a pen
    // that is held makes the browser open its menu for links. A mouse opens
    // that menu with its right button, also on a page that the docs' switch
    // keeps in the touch set, and that must stay.
    if (ev.pointerType !== "mouse") pressed = el;
    holdTimer = setTimeout(() => {
      spendPress();
      showByFinger(el);
    }, LONG_PRESS_MS);
  });
  // A press that becomes a scroll ends in pointercancel.
  for (const type of ["pointerup", "pointercancel"]) {
    window.addEventListener(type, () => {
      clearTimeout(holdTimer);
      pressed = null;
      if (byFinger) hideSoon();
    }, true);
  }
  // A long press on a link opens the phone's own menu for links, which would
  // cover the label. iOS sends no event for its menu: braiid.css turns it off.
  document.addEventListener("contextmenu", (ev) => {
    if (pressed && pressed.matches("a[href]") && pressed.contains(ev.target)) ev.preventDefault();
  });
  // This runs after the listener above that hides the label on every click.
  document.addEventListener("click", (ev) => {
    if (!isTouch() || lastInputWasKey()) return;
    const el = ev.target.closest && ev.target.closest(SCOPE);
    if (!el || !eligible(el) || el.getAttribute("aria-disabled") !== "true") return;
    showByFinger(el);
    hideSoon();
  });
  closesOnTapOutside(() => (byFinger ? hide : null));
  // A name that the pointer opened has no pointer to leave it in the touch
  // set, and a name that a held finger opened waits for a tap.
  onSetChange(hide);
}
