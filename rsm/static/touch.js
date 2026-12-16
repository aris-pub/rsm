// touch.js
//
// A page has two sets of behaviour, the touch set and the mouse set. It is in
// the touch set while html has the class "touch". The builder's pre-paint
// script sets the class on a device with no hover and a coarse pointer. From
// then on the class follows the reader: a press or a move of a finger or a pen
// sets it, and a press or a move of a mouse removes it. So a laptop with a
// touch screen gets both sets, and so does a tablet with a mouse.
//
// A page that shows RSM in a frame can set the class itself and keep it: with
// html[data-touch-fixed] the class follows no press. The docs' Mouse / Touch
// switch does this, so that a mouse on an example page gets the touch set.
//
// Every script and every rule of braiid.css reads the class, and no script
// asks a press whether a finger made it. Read at each use, since the class
// changes.

const html = document.documentElement;

export const isTouch = () => html.classList.contains("touch");

// A pen on the screen counts as a finger. A press that names no pointer (one
// that a script made) changes nothing.
function follow(ev) {
  const touch = ev.pointerType === "touch" || ev.pointerType === "pen";
  if (!touch && ev.pointerType !== "mouse") return;
  if (touch === isTouch() || html.hasAttribute("data-touch-fixed")) return;
  html.classList.toggle("touch", touch);
}

// A mouse that points at the page moves, and a finger that lands presses. The
// browser sends no pointer event of a mouse for the mouse events that it makes
// up after a tap.
window.addEventListener("pointermove", follow, true);

// What is open or lit by the rules of one set, and that the other set would
// leave as it is, is put right when the set changes. Each function given here
// is called with whether the page is now in the touch set. An observer, since
// the docs' switch changes the class from outside. It runs right after the
// handler below of the press that changed the set, before any handler of
// another script.
const onChange = [];
export function onSetChange(fn) {
  onChange.push(fn);
}

let was = isTouch();
new MutationObserver(() => {
  const now = isTouch();
  if (now === was) return;
  was = now;
  for (const fn of onChange) fn(now);
}).observe(html, { attributes: true, attributeFilter: ["class"] });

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

// These listeners are on window, in the capture phase, so they run before
// every other handler of the tap. The press is stopped too: the minimap acts
// on presses, not on clicks. A press that becomes a scroll ends without a
// click and closes nothing. The press sets the class first, so that it is
// already handled by the rules of its own set.
window.addEventListener("pointerdown", (ev) => {
  follow(ev);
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
