// phone.js
//
// Whether the page has its phone layout (the sidebar as a bottom bar, views as
// sheets, the minimap hidden until the page scrolls). The layout depends on the
// width of the page box, not the window, because a host such as Studio shows a
// page in a box narrower than its window. braiid.css decides with a container
// query on the page box and sets --rsm-phone on the manuscript, so the scripts
// read the decision from CSS instead of repeating the width check.

export function isPhone(el) {
  return getComputedStyle(el).getPropertyValue("--rsm-phone").trim() === "1";
}

// Calls back with the new answer whenever it changes. The page box is the
// manuscript's parent (the body, or the element that a host made the
// container), so watching both catches every change of its width.
export function watchPhone(el, callback) {
  const main = el.closest(".manuscriptwrapper") || el;
  let now = isPhone(el);
  const observer = new ResizeObserver(() => {
    const next = isPhone(el);
    if (next === now) return;
    now = next;
    callback(next);
  });
  observer.observe(main);
  if (main.parentElement) observer.observe(main.parentElement);
  return observer;
}
