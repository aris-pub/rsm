// latest.js
//
// Studio puts a paper's HTML into an element of a page that stays open, and
// calls onload again on the same element each time it replaces that HTML. A
// listener on the window, the document or that element stays when the HTML is
// replaced, so it is added on the first call only, and it runs the handler
// that the latest call set under its name.

const handlers = new Map(); // name -> handler of the latest call
const added = new WeakMap(); // target -> names of the listeners added on it

export function listen(target, type, name, handler, options) {
  handlers.set(name, handler);
  let names = added.get(target);
  if (!names) added.set(target, (names = new Set()));
  if (names.has(name)) return;
  names.add(name);
  target.addEventListener(type, (ev) => handlers.get(name)?.(ev), options);
}

// A call whose HTML has nothing to set up drops the handlers that an earlier
// call set, so that they do not act on elements that are gone.
export function drop(prefix) {
  for (const name of [...handlers.keys()]) {
    if (name.startsWith(prefix)) handlers.delete(name);
  }
}
