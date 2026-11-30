// sidebar.js
//
// The strip that opens the sidebar's panel. braiid.css places the text around it.
//
// Wide windows: an icon strip in the left margin, one icon per view (Contents,
// Notation, Proof steps, Proof state, Pinned, Reading) plus Copy link. A view
// opens as a panel in the strip's place. The panel never covers the text: the
// column moves right (CSS, keyed on html.rail-open). The block at the top of
// the window keeps its place while the column moves. Clicking the open view's
// icon again, or Escape, closes the panel. While the panel is open, the button
// at the start of its heading row unfolds the strip over it (CSS, keyed on
// html.rail-strip-unfolded). The strip folds again from its first button, when
// a view or Copy link is chosen in it, or on a click outside it.
//
// Phones (below 768px): the strip becomes a bottom bar with one labelled button
// per scope (Document, Proof, Pinned, Reading, Copy link), and a view opens as
// a sheet above it; a scope with two views switches between them with text
// tabs at the top of the sheet.
//
// prooftree.js owns the panel's content and calls setupStrip with its view API.

const PHONE = "(max-width: 767px)";

// Each strip button's view: [scope, sub-view] (sub-view null: the scope's own
// current one, or none).
const VIEWS = {
  contents: ["document", "doc-map"],
  notation: ["document", "notation"],
  steps: ["proof", "proof-map"],
  state: ["proof", "state"],
  document: ["document", null],
  proof: ["proof", null],
  pinned: ["pinned", null],
  reading: ["reading", null],
};

export function setupStrip(strip, rail, api) {
  const html = document.documentElement;
  const mql = window.matchMedia(PHONE);
  html.classList.add("has-rail");

  let view = null; // the open (or last) view id
  let open = false;

  const buttons = () => [...strip.querySelectorAll(".rail-strip-btn[data-view]")];
  const unfoldBtn = rail.querySelector(".rail-head-views");
  const foldBtn = strip.querySelector(".rail-strip-fold");
  const isPhone = () => mql.matches;
  const mode = () => (isPhone() ? "grouped" : "split");
  const visible = (b) => b.dataset.mode === "both" || b.dataset.mode === mode();
  const has = (id) => buttons().some((b) => b.dataset.view === id && visible(b));

  function subviewNow(scope) {
    if (scope === "document") {
      return rail.classList.contains("doc-view-notation") ? "notation" : "doc-map";
    }
    if (scope === "proof") {
      return rail.classList.contains("proof-view-state") ? "state" : "proof-map";
    }
    return null;
  }

  // The same view in the other arrangement: a phone's Document is the desktop's
  // Contents or Notation (whichever is showing), and back.
  function translate(id) {
    if (!id) return id;
    if (isPhone()) {
      if (id === "contents" || id === "notation") return "document";
      if (id === "steps" || id === "state") return "proof";
      return id;
    }
    if (id === "document") {
      const wantsNotation = subviewNow("document") === "notation";
      if (wantsNotation && has("notation")) return "notation";
      return has("contents") ? "contents" : "notation";
    }
    if (id === "proof") return subviewNow("proof") === "state" ? "state" : "steps";
    return id;
  }

  // ---- the panel head: what is showing and what it shows ----
  const title = rail.querySelector(".rail-title");
  const hint = rail.querySelector(".rail-hint");
  const info = rail.querySelector(".rail-head-info");
  function paintHead() {
    const scope = api.currentScope();
    const sub = subviewNow(scope);
    // On phones a scope with two views shows text tabs instead of the title.
    const row = rail.querySelector(".rail-subtabs-" + scope);
    rail.classList.toggle("has-tabs", !!row && isPhone());
    let name = "";
    let text = "";
    const btn = buttons().find((b) => b.dataset.view === view && visible(b));
    if (btn) name = btn.getAttribute("aria-label") || "";
    if (sub) {
      const tab = row && row.querySelector(`.rail-tab[data-view="${sub}"]`);
      const split = buttons().find(
        (b) => b.dataset.mode === "split" && VIEWS[b.dataset.view][1] === sub,
      );
      text = (tab && tab.dataset.hint) || (split && split.dataset.hint) || "";
      if (split && isPhone() && !row) name = split.getAttribute("aria-label") || name;
    } else if (btn) {
      text = btn.dataset.hint || "";
    }
    if (title) title.textContent = name;
    if (hint) {
      hint.textContent = text;
      hint.hidden = !text;
    }
    // On desktop the hint is the info button's tooltip (braiid.css hides the
    // hint line there and the button on phones).
    if (info) {
      info.dataset.tip = text;
      info.hidden = !text;
    }
  }

  function paintStrip() {
    const scope = api.currentScope();
    const sub = subviewNow(scope);
    for (const b of buttons()) {
      const [bScope, bSub] = VIEWS[b.dataset.view] || [];
      const on = open && visible(b) && bScope === scope && (!bSub || bSub === sub);
      b.setAttribute("aria-pressed", String(on));
    }
  }

  // ---- keeping the reader's place while the column moves ----
  function anchorTop() {
    const els = document.querySelectorAll(
      ".manuscript .hr, .manuscript h2, .manuscript figure",
    );
    let best = null;
    let bestTop = Infinity;
    for (const el of els) {
      const r = el.getBoundingClientRect();
      if (!r.height) continue;
      if (r.bottom > 0 && r.top > -40 && r.top < bestTop) {
        bestTop = r.top;
        best = el;
      }
    }
    return best ? { el: best, top: bestTop } : null;
  }
  // Follow the anchor while the column animates. Anything else that scrolls
  // the page meanwhile (the reader, a jump) wins: holding stops.
  function holdAnchor(a) {
    if (!a) return;
    const t0 = performance.now();
    let expected = window.scrollY;
    const step = () => {
      if (Math.abs(window.scrollY - expected) > 1) return;
      const d = a.el.getBoundingClientRect().top - a.top;
      if (Math.abs(d) > 0.5) window.scrollBy(0, d);
      expected = window.scrollY;
      if (performance.now() - t0 < 450) requestAnimationFrame(step);
    };
    step();
  }

  // A graph (Contents, Proof steps) scales down to fit what is left of the
  // panel below its head, so it is never cut off.
  function fitGraphs() {
    if (!open) return;
    const cs = getComputedStyle(rail);
    const box = rail.getBoundingClientRect();
    const maxH = parseFloat(cs.maxHeight);
    const bottom = box.top + (Number.isFinite(maxH) ? Math.max(maxH, box.height) : box.height);
    for (const svg of rail.querySelectorAll("svg.toc-tree")) {
      if (!svg.getClientRects().length) continue;
      svg.style.maxHeight = "";
      const section = svg.closest(".rail-section");
      const pad =
        parseFloat(cs.paddingBottom) +
        (section ? parseFloat(getComputedStyle(section).paddingBottom) : 0) +
        parseFloat(cs.borderBottomWidth);
      // Measured from the top of the graph's section (just below the head),
      // not the graph itself, which may already overflow it.
      const top = section
        ? section.getBoundingClientRect().top + parseFloat(getComputedStyle(section).paddingTop)
        : svg.getBoundingClientRect().top;
      const room = bottom - pad - top;
      if (room > 0) svg.style.maxHeight = Math.floor(room) + "px";
    }
  }
  window.addEventListener("resize", () => requestAnimationFrame(fitGraphs));

  // braiid.css leaves room at the end of the page for the phone sheet, which
  // sizes to its content: it reads the sheet's height from --rail-sheet-h.
  new ResizeObserver(() => {
    html.style.setProperty("--rail-sheet-h", rail.offsetHeight + "px");
  }).observe(rail);

  function unfold(on) {
    html.classList.toggle("rail-strip-unfolded", on);
    if (unfoldBtn) unfoldBtn.setAttribute("aria-expanded", String(on));
  }

  function setOpen(on, { persist = true } = {}) {
    const anchor = !isPhone() && on !== open ? anchorTop() : null;
    if (!on) unfold(false);
    open = on;
    html.classList.toggle("rail-open", on);
    rail.classList.toggle("open", on);
    paintStrip();
    requestAnimationFrame(fitGraphs);
    holdAnchor(anchor);
    if (persist && !isPhone()) api.saveLayout({ view: view });
  }

  function select(id) {
    const [scope, sub] = VIEWS[id];
    api.selectScope(scope);
    if (sub) api.selectSubview(sub);
    view = id;
    paintHead();
    paintStrip();
    requestAnimationFrame(fitGraphs);
  }

  // Open a view; the open view's own button closes it.
  function openView(id, { toggle = true, persist = true } = {}) {
    id = translate(id);
    if (!VIEWS[id] || !has(id)) return;
    if (toggle && open && id === view) {
      setOpen(false);
      return;
    }
    select(id);
    setOpen(true, { persist });
    if (isPhone()) rail.scrollTop = 0;
  }

  strip.addEventListener("click", (ev) => {
    const b = ev.target.closest(".rail-strip-btn");
    if (b && b.classList.contains("rail-share-view")) {
      // shareview.js copies the link. The strip folds as for a view.
      const inStrip = strip.contains(document.activeElement);
      unfold(false);
      if (open && !isPhone() && unfoldBtn && inStrip) unfoldBtn.focus();
      return;
    }
    if (!b || !b.dataset.view) return;
    unfold(false);
    openView(b.dataset.view);
    // With the panel open the strip is hidden, and the button that was clicked
    // with it, so keyboard focus goes to the button that unfolds the strip.
    if (open && !isPhone() && unfoldBtn && strip.contains(document.activeElement)) {
      unfoldBtn.focus();
    }
  });

  document.addEventListener("click", (ev) => {
    if (!html.classList.contains("rail-strip-unfolded")) return;
    if (strip.contains(ev.target) || (unfoldBtn && unfoldBtn.contains(ev.target))) return;
    unfold(false);
  });

  if (unfoldBtn && foldBtn) {
    unfoldBtn.addEventListener("click", () => {
      unfold(true);
      foldBtn.focus();
    });
    foldBtn.addEventListener("click", () => {
      unfold(false);
      unfoldBtn.focus();
    });
  }

  // Close the panel (and the unfolded strip). Focus left inside the panel goes
  // to the strip button of the view that was open.
  function closePanel() {
    const inside = rail.contains(document.activeElement);
    setOpen(false);
    if (inside) strip.querySelector(`.rail-strip-btn[data-view="${view}"]`)?.focus();
  }

  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape" || !open || ev.defaultPrevented) return;
    // Escape belongs to an open handrail menu, focus mode or reorder first.
    if (document.querySelector(".hr-menu-open, .proof-rail.focusing")) return;
    closePanel();
  });

  rail.querySelector(".rail-head-close")?.addEventListener("click", closePanel);

  // A sub-view chosen in the sheet's text tabs.
  rail.addEventListener("rail:subview", () => {
    paintHead();
    paintStrip();
    requestAnimationFrame(fitGraphs);
  });

  // Other modules ask for a view: { view, open }. Without open, the view is
  // switched only if the panel is already open, so nothing moves the text the
  // reader did not ask for.
  document.addEventListener("rail:show", (ev) => {
    const d = ev.detail || {};
    const sub = VIEWS[d.view] && VIEWS[d.view][1];
    const id = translate(d.view);
    if (!VIEWS[id] || !has(id)) return;
    // A specific view (Notation, say) picks its sub-view first, so a phone's
    // Document sheet opens on that tab. Done only after the target panel is
    // known to exist: otherwise a rail:show for an absent view flips the
    // subview class toward a panel that was never built. On a phone the panel
    // check above used to be skipped (the old bail was desktop-only).
    if (sub) api.selectSubview(sub);
    if (d.open) openView(id, { toggle: false });
    else select(id);
  });

  // Pinning shows the pins. Unpinning the last pin empties the Pinned view, so
  // the panel closes rather than stay open on the empty state.
  document.addEventListener("rail:unpin", (ev) => {
    if (open && !(ev.detail && ev.detail.remaining > 0)) setOpen(false, { persist: false });
  });

  document.addEventListener("rail:pin", (ev) => {
    const persist = !(ev.detail && ev.detail.transient);
    requestAnimationFrame(() => openView("pinned", { toggle: false, persist }));
  });

  // Crossing the phone breakpoint switches arrangement; the open view (if any)
  // is carried over, but a sheet never opens by itself.
  function arrange() {
    html.classList.toggle("rail-phone", isPhone());
    view = translate(view);
    if (isPhone() && open) setOpen(false, { persist: false });
    paintHead();
    paintStrip();
  }
  mql.addEventListener("change", arrange);

  // Start: the first view, or the reader's last one (re-opened on desktop).
  const saved = api.savedLayout() || {};
  html.classList.toggle("rail-phone", isPhone());
  const first = buttons().find(visible);
  const restore = saved.view && VIEWS[translate(saved.view)] && has(translate(saved.view))
    ? translate(saved.view)
    : first && first.dataset.view;
  if (restore) select(restore);
  // The panel always starts closed; only the view is remembered.
  paintHead();
  paintStrip();
  requestAnimationFrame(() =>
    requestAnimationFrame(() => html.classList.add("rail-ready")),
  );

  return { open: (id) => openView(id, { toggle: false }), close: () => setOpen(false) };
}
