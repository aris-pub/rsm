// touch.js
//
// A touch page: html.touch, which the builder's pre-paint script sets on a
// device with no hover and a coarse pointer, and which a page that shows RSM in
// a frame can set too (the docs' Touch switch). Code that must act as on a
// phone reads this class, not the device, so a mouse on a touch page gets what
// a finger gets. Read at each use, since the class can change.

export const isTouch = () => document.documentElement.classList.contains("touch");

// A press that lasts longer than this is a long press. It is not a tap, also
// where the browser sends a click after it.
export const LONG_PRESS_MS = 500;

// Whether the reader's last input was a key press and not a press of a finger
// or a mouse. Focus that moves after a key press is keyboard focus. A tap
// moves focus too, and on a touch page that focus must not light anything:
// there the tap itself sets and removes the highlight of a block and the lit
// state of an aside.
let keyLast = false;
window.addEventListener("keydown", () => { keyLast = true; }, true);

export const lastInputWasKey = () => keyLast;

let pressStart = 0;

// Whether the press that ended in this click lasted longer than a tap.
export const wasLongPress = (click) => click.timeStamp - pressStart > LONG_PRESS_MS;

// On a touch page some open things close on a tap outside them, and that tap
// does nothing else, wherever it lands: the block menu, a tooltip, the
// dependency lens, the name of a button. Each of them gives closesOnTapOutside
// a function that is called with the target of every press, and with the
// press itself. It returns null when its thing is not open or the press is
// inside it, and otherwise the function that closes it. One tap closes every
// thing that it is outside of.
const closers = [];
export function closesOnTapOutside(closer) {
  closers.push(closer);
}

// What the press that is under way closes when it ends in a click.
let toClose = [];
// Whether the click of the press that is under way is to do nothing.
let spent = false;

// The press that is under way is used up: the click that ends it does nothing.
export function spendPress() {
  spent = true;
}

// Whether the click of the press that is under way is to do nothing. Code
// that acts before the click, such as on touchend, asks this.
export const pressIsSpent = () => spent || toClose.length > 0;

// These listeners are on window, in the capture phase, so they run before
// every other handler of the tap. The press is stopped too: the minimap acts
// on presses, not on clicks. A press that becomes a scroll ends without a
// click and closes nothing.
window.addEventListener("pointerdown", (ev) => {
  keyLast = false;
  pressStart = ev.timeStamp;
  spent = false;
  toClose = [];
  if (!isTouch() || !ev.target.closest) return;
  toClose = closers.map((closer) => closer(ev.target, ev)).filter(Boolean);
  if (toClose.length) ev.stopPropagation();
}, true);
window.addEventListener("pointercancel", () => {
  toClose = [];
  spent = false;
}, true);
// Without this the press would also move focus to the element under it.
window.addEventListener("mousedown", (ev) => {
  if (toClose.length) ev.preventDefault();
}, true);
window.addEventListener("click", (ev) => {
  const closing = toClose;
  const stop = spent || closing.length > 0;
  toClose = [];
  spent = false;
  // A press that ended without a click leaves its state behind. A later click
  // that a key made is not that press.
  if (!stop || keyLast) return;
  for (const close of closing) close();
  ev.preventDefault();
  ev.stopImmediatePropagation();
}, true);
