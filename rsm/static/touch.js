// touch.js
//
// A touch page: html.touch, which the builder's pre-paint script sets on a
// device with no hover and a coarse pointer, and which a page that shows RSM in
// a frame can set too (the docs' Touch switch). Code that must act as on a
// phone reads this class, not the device, so a mouse on a touch page gets what
// a finger gets. Read at each use, since the class can change.

export const isTouch = () => document.documentElement.classList.contains("touch");

// Whether the reader's last input was a key press and not a press of a finger
// or a mouse. Focus that moves after a key press is keyboard focus. A tap
// moves focus too, and on a touch page that focus must not light anything:
// there the tap itself sets and removes the highlight of a block and the lit
// state of an aside. The listeners are on window so that a press that
// handrails.js stops (a tap that only closes a menu) is still counted.
let keyLast = false;
window.addEventListener("keydown", () => { keyLast = true; }, true);
window.addEventListener("pointerdown", () => { keyLast = false; }, true);

export const lastInputWasKey = () => keyLast;
