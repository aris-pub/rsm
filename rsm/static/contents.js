// contents.js
//
// The List and the Graph of the sidebar's Contents card. This module gives the
// sections on screen a class (braiid.css draws the grey box over them), scrolls
// the list to them inside its panel, and makes each of the two views one Tab
// stop with Up and Down between the sections. minimap.js does the same for the
// Map, which it draws.

const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";

// Ends the work on the HTML that setup saw last.
let stop = null;

export function setup(root = document, { scroller = null } = {}) {
  if (stop) stop();
  stop = null;
  const panel = root.querySelector("main.manuscriptwrapper .rail-doc-map");
  if (panel) stop = watch(panel, scroller);
}

const laidOut = (el) => el.getClientRects().length > 0;

function watch(panel, scroller) {
  const main = panel.closest("main.manuscriptwrapper");
  const sections = [...main.querySelectorAll(".manuscript section:not(.level-1)")];
  const list = panel.querySelector("ul.contents");
  const graph = panel.querySelector(".toc-tree");
  const rows = [...list.querySelectorAll("a")];
  const boxes = graph ? [...graph.querySelectorAll("a.toc-node")] : [];
  const motion = window.matchMedia(REDUCED_MOTION);
  const ends = new AbortController();
  const on = (type, handler) =>
    window.addEventListener(type, handler, {
      capture: true, passive: true, signal: ends.signal,
    });

  // ---- The sections on screen

  // A section reaches from its heading to the next heading, so while the reader
  // is in 2.1 the box is not over 2.
  function onScreen() {
    const page = scroller
      ? scroller.getBoundingClientRect()
      : { top: 0, bottom: window.innerHeight };
    const shown = sections.filter(laidOut);
    const tops = shown.map((s) => s.getBoundingClientRect().top);
    return shown
      .filter((s, k) => tops[k] < page.bottom - 1 && !(tops[k + 1] <= page.top + 1))
      .map((s) => "#" + s.id);
  }

  let marked = null;
  function mark() {
    const now = onScreen();
    if (String(now) === marked) return false;
    marked = String(now);
    for (const link of [...rows, ...boxes]) {
      link.classList.toggle("in-view", now.includes(link.getAttribute("href")));
    }
    const box = rows.filter((a) => a.classList.contains("in-view"));
    for (const a of rows) {
      a.classList.toggle("view-first", a === box[0]);
      a.classList.toggle("view-last", a === box[box.length - 1]);
    }
    return true;
  }

  // ---- The list follows the reader

  // Whether the reader's last wheel, press or key was in the panel. The list
  // then stays where the reader put it, also while the page still moves, until
  // the reader does something outside the panel.
  let held = false;
  for (const type of ["wheel", "pointerdown", "keydown"]) {
    on(type, (ev) => {
      held = panel.contains(ev.target);
    });
  }

  function follow(behavior) {
    const box = rows.filter((a) => a.classList.contains("in-view"));
    if (held || !box.length || !laidOut(list)) return;
    const room = panel.getBoundingClientRect();
    const top = box[0].getBoundingClientRect().top;
    const bottom = box[box.length - 1].getBoundingClientRect().bottom;
    if (top >= room.top && bottom <= room.bottom) return;
    const by =
      bottom - top > room.height
        ? top - room.top
        : (top + bottom - room.top - room.bottom) / 2;
    panel.scrollBy({ top: by, behavior });
  }

  let frame = 0;
  function update() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (laidOut(panel) && mark()) follow(motion.matches ? "instant" : "smooth");
    });
  }
  on("scroll", (ev) => {
    if (ev.target !== panel) update();
  });

  // The panel opens, or the reader chooses the list.
  let shown = false;
  const views = new ResizeObserver(() => {
    const now = laidOut(list);
    if (laidOut(panel)) mark();
    if (now && !shown) {
      held = false;
      follow("instant");
    }
    shown = now;
  });
  views.observe(list);
  if (graph) views.observe(graph);
  const paper = new ResizeObserver(update);
  paper.observe(main);

  // ---- The keyboard

  function reveal(link) {
    const room = panel.getBoundingClientRect();
    const r = link.getBoundingClientRect();
    panel.scrollBy({
      top: Math.max(0, r.bottom - room.bottom) + Math.min(0, r.top - room.top),
      left: Math.max(0, r.right - room.right) + Math.min(0, r.left - room.left),
      behavior: "instant",
    });
  }

  function walk(links) {
    const setStop = (link) => links.forEach((a) => { a.tabIndex = a === link ? 0 : -1; });
    setStop(links[0]);
    links.forEach((link, i) => {
      link.addEventListener("focus", () => setStop(link));
      link.addEventListener("keydown", (ev) => {
        const by = { ArrowDown: 1, ArrowUp: -1 }[ev.key];
        if (!by) return;
        ev.preventDefault();
        ev.stopPropagation();
        const next = links[i + by];
        if (!next) return;
        next.focus({ preventScroll: true });
        reveal(next);
      });
    });
  }
  walk(rows);
  walk(boxes);

  return () => {
    ends.abort();
    views.disconnect();
    paper.disconnect();
    if (frame) cancelAnimationFrame(frame);
  };
}
