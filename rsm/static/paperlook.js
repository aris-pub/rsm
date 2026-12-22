// paperlook.js
//
// The paper's accent and typeface are on main.manuscriptwrapper, because a page
// such as Studio shows the paper inside its own page and keeps its own accent
// and typeface for its own interface. Elements that RSM appends to <body>, such
// as tooltips and the handrail menu, are outside main, so each one gets a copy
// of main's data-accent and data-typography, which the stylesheet reads.

const ATTRS = ["data-accent", "data-typography"];
const MARK = "data-paper-look";

export function carryPaperLook(el) {
  const main = document.querySelector("main.manuscriptwrapper");
  el.setAttribute(MARK, "");
  for (const name of ATTRS) {
    const value = main && main.getAttribute(name);
    if (value) el.setAttribute(name, value);
    else el.removeAttribute(name);
  }
}

// A new version of the paper can have another accent or typeface, and some of
// these elements are made once and kept.
export function refreshPaperLook() {
  for (const el of document.querySelectorAll(`[${MARK}]`)) carryPaperLook(el);
}
