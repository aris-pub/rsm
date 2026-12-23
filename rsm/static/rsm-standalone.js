var RSM = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // rsm/static/onload.js
  var onload_exports = {};
  __export(onload_exports, {
    onload: () => onload,
    onrender: () => onrender
  });

  // rsm/static/notation.js
  var _macros = null;
  function storageKey() {
    return "rsm-notation:" + location.pathname;
  }
  function loadOverrides() {
    try {
      return JSON.parse(localStorage.getItem(storageKey())) || {};
    } catch {
      return {};
    }
  }
  function saveOverride(macro, latex) {
    const overrides = loadOverrides();
    overrides[macro] = latex;
    try {
      localStorage.setItem(storageKey(), JSON.stringify(overrides));
    } catch {
    }
  }
  function getNotationMacros() {
    if (_macros) return _macros;
    _macros = {};
    document.querySelectorAll("script.rsm-notation").forEach((s) => {
      try {
        for (const e of JSON.parse(s.textContent)) _macros[e.macro] = e.default;
      } catch {
      }
    });
    Object.assign(_macros, loadOverrides());
    return _macros;
  }
  var MARK_PREFIX = "nt-";
  var _markingCache = null;
  function markingOn() {
    if (_markingCache === null) {
      _markingCache = !!document.querySelector(".proof-rail .rail-notation");
      queueMicrotask(() => {
        _markingCache = null;
      });
    }
    return _markingCache;
  }
  function notationMacros() {
    const macros = { ...getNotationMacros() };
    if (markingOn()) {
      for (const k of Object.keys(macros)) {
        macros[k] = `\\class{${MARK_PREFIX}${k.slice(1)}}{${macros[k]}}`;
      }
    }
    return macros;
  }
  function notationSample(latex) {
    const params = latex.match(/#[1-9]/g);
    const n = params ? Math.max(...params.map((s) => +s[1])) : 0;
    let defArgs = "";
    for (let i = 1; i <= n; i++) defArgs += `#${i}`;
    return `\\def\\rsmNotationPreview${defArgs}{${latex}}\\rsmNotationPreview` + "{\\square}".repeat(n);
  }
  function isValid(latex) {
    if (!latex || !latex.trim()) return false;
    if (!window.MathJax?.tex2mml) return true;
    try {
      const mml = window.MathJax.tex2mml(notationSample(latex));
      return !/<merror|mathcolor="red"[^>]*>\\/.test(mml);
    } catch {
      return false;
    }
  }
  function reRenderAll(root2 = document) {
    return retypesetMath(root2);
  }
  function getMacro(macro) {
    return getNotationMacros()[macro];
  }
  function announce(macro) {
    const macros = { ...getNotationMacros() };
    document.dispatchEvent(
      new CustomEvent("rsm:notation-change", {
        detail: { macro, latex: macros[macro], macros }
      })
    );
  }
  function announceChangedNotation() {
    for (const e of listNotation()) {
      if (e.current !== e.default) announce(e.macro);
    }
  }
  function setMacro(macro, latex) {
    if (!isValid(latex)) return false;
    getNotationMacros()[macro] = latex;
    saveOverride(macro, latex);
    reRenderAll().then(() => announce(macro));
    return true;
  }
  function resetMacro(macro) {
    const entry = listNotation().find((e) => e.macro === macro);
    const overrides = loadOverrides();
    delete overrides[macro];
    try {
      localStorage.setItem(storageKey(), JSON.stringify(overrides));
    } catch {
    }
    if (entry) {
      getNotationMacros()[macro] = entry.default;
      reRenderAll().then(() => announce(macro));
    }
  }
  function listNotation() {
    const macros = getNotationMacros();
    const out = [];
    const seen = /* @__PURE__ */ new Set();
    document.querySelectorAll("script.rsm-notation").forEach((s) => {
      try {
        for (const e of JSON.parse(s.textContent)) {
          if (seen.has(e.macro)) continue;
          seen.add(e.macro);
          out.push({
            macro: e.macro,
            label: e.label || e.macro,
            default: e.default,
            current: macros[e.macro] ?? e.default
          });
        }
      } catch {
      }
    });
    return out;
  }
  var _LOCATE_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0 -18 0"/><path d="M12 12m-5 0a5 5 0 1 0 10 0a5 5 0 1 0 -10 0"/><path d="M12 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/></svg>';
  function usesOf(macro, root2 = document) {
    const re = new RegExp(macro.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "(?![a-zA-Z])");
    return [
      ...root2.querySelectorAll("span.math[data-latex], div.mathblock[data-latex]")
    ].filter((el) => re.test(el.dataset.latex));
  }
  function flash(el) {
    el.classList.add("notation-located");
    setTimeout(() => el.classList.remove("notation-located"), 1800);
  }
  function nearestOf(els) {
    const center = window.innerHeight / 2;
    let best = null;
    let bestDist = Infinity;
    for (const el of els) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      const dist = Math.abs(r.top + r.height / 2 - center);
      if (dist < bestDist) {
        bestDist = dist;
        best = el;
      }
    }
    return best;
  }
  function jumpTo(el) {
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    flash(el);
  }
  function mountNotationPanel(root2 = document) {
    const panel = root2.querySelector(".rail-notation");
    if (!panel) return;
    const entries = listNotation();
    panel.innerHTML = "";
    if (!entries.length) {
      const empty = document.createElement("div");
      empty.className = "rail-notation-empty";
      empty.textContent = "This manuscript declares no rebindable notation.";
      panel.appendChild(empty);
      return;
    }
    for (const e of entries) {
      let renderPreview = function(latex) {
        loadMathJax().then(() => {
          if (!isValid(latex)) {
            input.classList.add("invalid");
            return;
          }
          input.classList.remove("invalid");
          return renderMath(notationSample(latex), preview);
        }).catch((err) => console.error("notation preview:", err));
      };
      const row2 = document.createElement("div");
      row2.className = "rail-notation-row";
      row2.dataset.macro = e.macro;
      const label2 = document.createElement("div");
      label2.className = "rail-notation-label";
      label2.textContent = e.label;
      const edit = document.createElement("div");
      edit.className = "rail-notation-edit";
      const input = document.createElement("input");
      input.type = "text";
      input.className = "rail-notation-input";
      input.value = e.current;
      input.spellcheck = false;
      input.setAttribute("aria-label", `LaTeX for ${e.label}`);
      const preview = document.createElement("span");
      preview.className = "rail-notation-preview";
      const apply = document.createElement("button");
      apply.type = "button";
      apply.className = "rail-notation-apply";
      apply.textContent = "Rename";
      apply.setAttribute("data-tip", "Rename this symbol everywhere in the manuscript");
      const locate = document.createElement("button");
      locate.type = "button";
      locate.className = "rail-notation-locate";
      locate.setAttribute("aria-label", "Scroll to the nearest occurrence of this symbol");
      locate.setAttribute("data-tip", "Scroll to the nearest occurrence of this symbol");
      locate.innerHTML = _LOCATE_ICON;
      const reset = document.createElement("button");
      reset.type = "button";
      reset.className = "rail-notation-reset";
      reset.setAttribute("aria-label", "Reset to the author's default");
      reset.setAttribute("data-tip", "Reset to the author's default");
      reset.textContent = "\u21BA";
      renderPreview(input.value);
      let lastApplied = e.current;
      async function commit() {
        if (input.value === lastApplied) return;
        const ok = setMacro(e.macro, input.value);
        input.classList.toggle("invalid", !ok);
        if (ok) {
          lastApplied = input.value;
          await mathIdle();
          const uses = usesOf(e.macro, root2);
          uses.forEach(flash);
          const nearest = nearestOf(uses);
          if (nearest) nearest.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      }
      input.addEventListener("input", () => renderPreview(input.value));
      input.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
          ev.preventDefault();
          commit();
        }
      });
      input.addEventListener("blur", commit);
      for (const btn of [apply, locate, reset]) {
        btn.addEventListener("mousedown", (ev) => ev.preventDefault());
      }
      apply.addEventListener("click", commit);
      locate.addEventListener("click", () => {
        const el = nearestOf(usesOf(e.macro, root2));
        if (el) jumpTo(el);
      });
      reset.addEventListener("click", () => {
        resetMacro(e.macro);
        input.value = e.default;
        lastApplied = e.default;
        renderPreview(input.value);
        usesOf(e.macro, root2).forEach(flash);
      });
      const actions = document.createElement("div");
      actions.className = "rail-notation-actions";
      actions.append(apply, locate, reset);
      edit.append(input, preview);
      row2.append(label2, edit, actions);
      panel.appendChild(row2);
    }
  }
  var entryWired = false;
  function setupSymbolEntry() {
    if (entryWired || !markingOn()) return;
    entryWired = true;
    const SEL = `.manuscript [class^="${MARK_PREFIX}"], .manuscript [class*=" ${MARK_PREFIX}"]`;
    const macroOf = (el) => {
      const c = [...el.classList].find((k) => k.startsWith(MARK_PREFIX));
      return c ? "\\" + c.slice(MARK_PREFIX.length) : null;
    };
    document.addEventListener(
      "mousedown",
      (ev) => {
        if (ev.target.closest && ev.target.closest(SEL)) ev.preventDefault();
      },
      true
    );
    document.addEventListener(
      "click",
      (ev) => {
        const sym = ev.target.closest && ev.target.closest(SEL);
        if (!sym) return;
        const macro = macroOf(sym);
        if (!macro) return;
        ev.preventDefault();
        ev.stopPropagation();
        document.dispatchEvent(
          new CustomEvent("rail:show", { detail: { view: "notation", open: true } })
        );
        requestAnimationFrame(
          () => requestAnimationFrame(() => {
            const row2 = [...document.querySelectorAll(".rail-notation-row")].find(
              (r) => r.dataset.macro === macro
            );
            if (!row2) return;
            row2.scrollIntoView({ block: "nearest" });
            row2.classList.remove("rail-notation-row-hi");
            void row2.offsetWidth;
            row2.classList.add("rail-notation-row-hi");
            const input = row2.querySelector(".rail-notation-input");
            if (input) {
              input.focus({ preventScroll: true });
              input.select();
            }
          })
        );
        const cls = MARK_PREFIX + macro.slice(1);
        for (const use of document.querySelectorAll(".manuscript ." + cls)) {
          use.classList.remove("notation-located");
          void use.getBoundingClientRect();
          flash(use);
        }
      },
      true
    );
  }

  // rsm/static/libraries.js
  var import_meta = {};
  var MATHJAX_FILE = "mathjax-3.2.2/tex-chtml-full.js";
  var MATHJAX_CDN = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml-full.js";
  var PSEUDOCODE_FILE = "pseudocode-2.4.1.min.js";
  var PSEUDOCODE_CDN = "https://cdn.jsdelivr.net/npm/pseudocode@2.4.1/build/pseudocode.min.js";
  function besideThisFile(name) {
    try {
      return new URL(`./${name}`, import_meta.url).href;
    } catch {
      return null;
    }
  }
  function loadScript(urls, parent, attrs = {}) {
    const candidates = urls.filter(Boolean);
    return new Promise((res, rej) => {
      const tryNext = (i) => {
        if (i >= candidates.length) {
          rej(new Error(`could not load ${urls.join(" or ")}`));
          return;
        }
        const script = document.createElement("script");
        Object.assign(script, attrs);
        script.src = candidates[i];
        script.onload = () => res();
        script.onerror = () => {
          script.remove();
          tryNext(i + 1);
        };
        parent.appendChild(script);
      };
      tryNext(0);
    });
  }
  var UNTRUSTED_HTML_MACROS = ["href", "style", "cssId"];
  function mathRendered(root2) {
    document.dispatchEvent(new CustomEvent("rsm:math-rendered", { detail: { root: root2 } }));
  }
  var STANDALONE_MENU_REMOVED = [
    [["Accessibility", "Activate"], "explorer"],
    [["Accessibility", "Collapsible"], "collapsible"],
    [["Accessibility", "Speech", "A11yLanguage"], "locale"],
    [["Settings", "Renderer", "SVG"], "renderer"]
  ];
  var STANDALONE_MENU_GREYED = [
    "Speech",
    "Highlight",
    "Magnification",
    "Semantic Info",
    "AutoCollapse"
  ];
  var MATHJAX_MENU_STORAGE = "MathJax-Menu-Settings";
  function dropSavedStandaloneMenuSettings() {
    try {
      const saved = JSON.parse(localStorage.getItem(MATHJAX_MENU_STORAGE) || "null");
      if (!saved) return;
      for (const [, variable] of STANDALONE_MENU_REMOVED) delete saved[variable];
      if (Object.keys(saved).length) {
        localStorage.setItem(MATHJAX_MENU_STORAGE, JSON.stringify(saved));
      } else {
        localStorage.removeItem(MATHJAX_MENU_STORAGE);
      }
    } catch {
    }
  }
  function trimStandaloneMenu(MJ) {
    const menu = MJ.startup.document?.menu?.menu;
    if (!menu) return;
    for (const [path, variable] of STANDALONE_MENU_REMOVED) {
      menu.findID(...path)?.hide();
      const v = menu.pool.lookup(variable);
      if (v) v.setter = () => {
      };
    }
    const a11y = menu.findID("Accessibility");
    if (!a11y?.submenu) return;
    for (const id of STANDALONE_MENU_GREYED) menu.findID("Accessibility", id)?.hide();
    const items2 = a11y.submenu.items;
    for (const item of items2) if (item.type === "rule") item.hide();
    if (items2.every((item) => item.isHidden())) a11y.hide();
  }
  function mathJaxConfig(resolve, reject) {
    return {
      startup: {
        typeset: false,
        ready() {
          const MJ = window.MathJax;
          const html = MJ._?.input?.tex?.MapHandler?.MapHandler?.getMap("html_macros");
          for (const name of UNTRUSTED_HTML_MACROS) html?.remove(name);
          MJ.startup.defaultReady();
          if (typeof window.__rsmMathJax === "function") trimStandaloneMenu(MJ);
          MJ.startup.promise.then(resolve, reject);
        }
      },
      tex: {
        inlineMath: [["\\(", "\\)"]],
        displayMath: [["$$", "$$"]],
        processEscapes: false,
        processEnvironments: false
      },
      // MathJax scales math so its x-height matches the text's (its default),
      // chosen over a fixed size so math reads at the text's size.
      chtml: {
        matchFontHeight: true
      },
      options: {
        // Runs after MathJax has put its output in the page, on every render,
        // including the re-renders that the MathJax menu starts itself.
        renderActions: {
          rsmRendered: [1e3, () => {
            queueMicrotask(() => mathRendered(document));
          }, () => {
          }, false]
        },
        menuOptions: {
          settings: {
            inTabOrder: false
          }
        }
      }
    };
  }
  var mathJaxPromise = null;
  function loadMathJax() {
    if (mathJaxPromise) return mathJaxPromise;
    mathJaxPromise = new Promise((resolve, reject) => {
      if (window.MathJax?.startup?.promise) {
        window.MathJax.startup.promise.then(resolve, reject);
        return;
      }
      window.MathJax = mathJaxConfig(resolve, reject);
      if (typeof window.__rsmMathJax === "function") {
        dropSavedStandaloneMenuSettings();
        window.__rsmMathJax();
        return;
      }
      loadScript(
        [besideThisFile(MATHJAX_FILE), MATHJAX_CDN],
        document.head,
        { id: "MathJax-script" }
      ).catch(reject);
    });
    return mathJaxPromise;
  }
  var mathQueue = Promise.resolve();
  function enqueue(task) {
    const run = mathQueue.then(task);
    mathQueue = run.catch(() => {
    });
    return run;
  }
  var mathPending = 0;
  function track(promise) {
    mathPending++;
    return promise.finally(() => {
      mathPending--;
    });
  }
  async function mathIdle() {
    for (; ; ) {
      const q = mathQueue;
      await q;
      await new Promise((r) => setTimeout(r, 0));
      if (q === mathQueue && mathPending === 0) return;
    }
  }
  var FONT_WAIT_MS = 3e3;
  var fontsArrived = !document.querySelector("link[data-rsm-fonts]");
  var fontsPromise = null;
  var earlyMath = false;
  function noteEarlyMath() {
    if (!fontsArrived) earlyMath = true;
  }
  function stylesheetSettled(link) {
    return new Promise((resolve) => {
      const check = () => {
        if (link.dataset.rsmFonts === "failed" || link.rel === "stylesheet" && link.sheet) {
          link.removeEventListener("load", check);
          link.removeEventListener("error", check);
          resolve();
        }
      };
      link.addEventListener("load", check);
      link.addEventListener("error", check);
      check();
    });
  }
  function readerPlace() {
    if (window.scrollY <= 0) return null;
    const blocks = document.querySelectorAll(
      ".manuscript :is(p, h1, h2, h3, h4, h5, h6, li, .mathblock, figure, table)"
    );
    for (const el of blocks) {
      const box = el.getBoundingClientRect();
      if (box.top >= 0 && box.height > 0) return { el, top: box.top };
    }
    return null;
  }
  function redrawEarlyMath() {
    return track(enqueue(async () => {
      const MJ = window.MathJax;
      const doc = MJ?.startup?.document;
      if (!doc) return;
      const place4 = readerPlace();
      const focused = document.activeElement?.closest?.("mjx-container") ? document.activeElement.closest("span.math, div.mathblock") : null;
      const drawn = /* @__PURE__ */ new Set();
      const byDrawing = /* @__PURE__ */ new Map();
      for (const item of doc.math) {
        drawn.add(item.typesetRoot);
        if (!byDrawing.has(item.typesetRoot.innerHTML)) {
          byDrawing.set(item.typesetRoot.innerHTML, item);
        }
      }
      const copies = [];
      for (const root2 of [document, ...closedTooltipContent()]) {
        for (const container of root2.querySelectorAll("mjx-container")) {
          const item = drawn.has(container) ? null : byDrawing.get(container.innerHTML);
          if (item) copies.push([container, item]);
        }
      }
      doc.rerender(MJ._.core.MathItem.STATE.METRICS);
      for (const [container, item] of copies) {
        container.replaceWith(item.typesetRoot.cloneNode(true));
      }
      mathRendered(document);
      if (place4 && place4.el.isConnected) {
        window.scrollBy(0, place4.el.getBoundingClientRect().top - place4.top);
      }
      if (focused && !focused.contains(document.activeElement)) {
        focused.querySelector("mjx-container")?.focus({ preventScroll: true });
      }
    }).catch((err) => {
      console.error("Redrawing math for the arrived fonts FAILED!", err);
    }));
  }
  function closedTooltipContent() {
    const tooltipster = window.jQuery?.tooltipster;
    if (!tooltipster) return [];
    return tooltipster.instances().flatMap((instance) => {
      const content = instance.content();
      if (!content?.jquery) return [];
      return content.toArray().filter((el) => el instanceof Element && !el.isConnected);
    });
  }
  function fontsSettle() {
    if (fontsPromise) return fontsPromise;
    const links = [...document.querySelectorAll("link[data-rsm-fonts]")];
    fontsPromise = Promise.all(links.map(stylesheetSettled)).then(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))).then(() => document.fonts?.ready).then(() => {
      fontsArrived = true;
      return links.some((link) => link.dataset.rsmFonts !== "failed");
    });
    return fontsPromise;
  }
  function fontsOrLimit() {
    if (fontsArrived) return Promise.resolve();
    const left = FONT_WAIT_MS - performance.now();
    if (left <= 0) return Promise.resolve();
    return Promise.race([fontsSettle(), new Promise((r) => setTimeout(r, left))]);
  }
  function redrawMathWhenFontsArrive() {
    fontsSettle().then((anyArrived) => {
      if (earlyMath && anyArrived) {
        earlyMath = false;
        return redrawEarlyMath();
      }
      return null;
    }).finally(() => {
      window.__rsmFontsArrived = true;
    });
  }
  var definedNotation = null;
  function defineNotation() {
    const entries = Object.entries(notationMacros());
    const key = JSON.stringify(entries);
    if (key === definedNotation) return;
    definedNotation = key;
    for (const [name, value] of entries) {
      const params = value.match(/#[1-9]/g);
      const n = params ? Math.max(...params.map((s) => Number(s[1]))) : 0;
      let args = "";
      for (let i = 1; i <= n; i++) args += `#${i}`;
      try {
        window.MathJax.tex2mml(`\\def${name}${args}{${value}}`);
      } catch (err) {
        console.error(`notation ${name}:`, err);
      }
    }
  }
  function definePreambles() {
    document.querySelectorAll(".math-preamble").forEach((el) => {
      let src = el.dataset.latex;
      if (src === void 0) {
        const text = el.textContent.trim();
        const inline = text.startsWith("\\(") && text.endsWith("\\)");
        const display = text.startsWith("$$") && text.endsWith("$$");
        if (!inline && !display) return;
        src = text.slice(2, -2);
      }
      try {
        window.MathJax.tex2mml(src);
      } catch (err) {
        console.error("math preamble:", err);
      }
    });
  }
  function within(root2, selector) {
    const found = [...root2.querySelectorAll(selector)];
    if (root2 instanceof Element && root2.matches(selector)) found.unshift(root2);
    return found;
  }
  function rawMath(root2) {
    const targets = [];
    within(root2, "span.math").forEach((el) => {
      const src = el.textContent;
      if (!src.startsWith("\\(") || !src.endsWith("\\)")) return;
      if (el.dataset.latex === void 0) el.dataset.latex = src.slice(2, -2);
      else el.textContent = `\\(${el.dataset.latex}\\)`;
      targets.push(el);
    });
    within(root2, "div.mathblock").forEach((el) => {
      const zone = el.querySelector(".hr-content-zone") || el;
      const src = zone.textContent.trim();
      if (!src.startsWith("$$") || !src.endsWith("$$")) return;
      if (el.dataset.latex === void 0) el.dataset.latex = src.slice(2, -2).trim();
      else zone.textContent = `$$${el.dataset.latex}$$`;
      targets.push(zone);
    });
    return targets;
  }
  function typesetMath(root2 = document) {
    const element = root2 === document ? document.body : root2;
    if (!within(element, "span.math, div.mathblock").length) return Promise.resolve();
    return track(loadMathJax().then(fontsOrLimit).then(() => enqueue(() => typesetRaw(element))).then(() => {
      mathRendered(element);
    }).catch((err) => {
      console.error("MathJax typeset error:", err);
    }));
  }
  async function typesetRaw(element) {
    const targets = rawMath(element);
    if (!targets.length) return;
    noteEarlyMath();
    defineNotation();
    definePreambles();
    await window.MathJax.typesetPromise(targets);
  }
  function retypesetMath(root2 = document) {
    if (!window.MathJax?.typesetPromise) return Promise.resolve();
    const element = root2 === document ? document.body : root2;
    return enqueue(() => {
      const zones = [];
      root2.querySelectorAll("span.math[data-latex]").forEach((el) => {
        zones.push([el, `\\(${el.dataset.latex}\\)`]);
      });
      root2.querySelectorAll("div.mathblock[data-latex]").forEach((el) => {
        zones.push([el.querySelector(".hr-content-zone") || el, `$$${el.dataset.latex}$$`]);
      });
      window.MathJax.typesetClear(zones.map(([zone]) => zone));
      for (const [zone, src] of zones) zone.textContent = src;
      return typesetRaw(element);
    }).catch((err) => {
      console.error("MathJax re-typeset error:", err);
    });
  }
  function renderMath(latex, el, { display = false } = {}) {
    return track(loadMathJax().then(fontsOrLimit).then(() => enqueue(async () => {
      window.MathJax.typesetClear([el]);
      el.textContent = display ? `$$${latex}$$` : `\\(${latex}\\)`;
      noteEarlyMath();
      defineNotation();
      definePreambles();
      await window.MathJax.typesetPromise([el]);
    })));
  }
  function refreshMathStyles() {
    const MJ = window.MathJax;
    if (!MJ?.startup?.output || !MJ.startup.document) return;
    const sheet = MJ.startup.output.styleSheet(MJ.startup.document);
    if (sheet && !sheet.isConnected) document.head.appendChild(sheet);
  }
  var pseudocodeLoaded = false;
  var pseudocodeLoadPromise = null;
  function loadPseudocode() {
    if (pseudocodeLoaded) {
      return Promise.resolve();
    }
    if (pseudocodeLoadPromise) {
      return pseudocodeLoadPromise;
    }
    if (window.pseudocode) {
      pseudocodeLoaded = true;
      return Promise.resolve();
    }
    pseudocodeLoadPromise = loadScript(
      [besideThisFile(PSEUDOCODE_FILE), PSEUDOCODE_CDN],
      document.body,
      { type: "text/javascript", id: "pseudocode-script" }
    ).then(() => {
      pseudocodeLoaded = true;
    });
    return pseudocodeLoadPromise;
  }

  // rsm/static/touch.js
  var isTouch = () => document.documentElement.classList.contains("touch");
  var LONG_PRESS_MS = 500;
  var keyLast = false;
  window.addEventListener("keydown", () => {
    keyLast = true;
  }, true);
  var lastInputWasKey = () => keyLast;
  var pressStart = 0;
  var wasLongPress = (click) => click.timeStamp - pressStart > LONG_PRESS_MS;
  var closers = [];
  function closesOnTapOutside(closer) {
    closers.push(closer);
  }
  var toClose = [];
  var spent = false;
  function spendPress() {
    spent = true;
  }
  var pressIsSpent = () => spent || toClose.length > 0;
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
  window.addEventListener("mousedown", (ev) => {
    if (toClose.length) ev.preventDefault();
  }, true);
  window.addEventListener("click", (ev) => {
    const closing = toClose;
    const stop2 = spent || closing.length > 0;
    toClose = [];
    spent = false;
    if (!stop2 || keyLast) return;
    for (const close of closing) close();
    ev.preventDefault();
    ev.stopImmediatePropagation();
  }, true);

  // rsm/static/tocarcs.js
  function buildAdj(graph, dir = "up") {
    const adj = /* @__PURE__ */ new Map();
    for (const e of graph.querySelectorAll(".toc-edge")) {
      if (e.classList.contains("fwd")) continue;
      const a = dir === "down" ? e.dataset.to : e.dataset.from;
      const b = dir === "down" ? e.dataset.from : e.dataset.to;
      if (!adj.has(a)) adj.set(a, []);
      adj.get(a).push(b);
    }
    return adj;
  }
  function coneOver(graph, idx, dir = "up") {
    const adj = buildAdj(graph, dir);
    const start = String(idx);
    const seen = /* @__PURE__ */ new Set([start]);
    const stack = [start];
    while (stack.length) {
      for (const next of adj.get(stack.pop()) || []) {
        if (!seen.has(next)) {
          seen.add(next);
          stack.push(next);
        }
      }
    }
    return seen;
  }
  function wireTree(graph) {
    const nodes = [...graph.querySelectorAll(".toc-node")];
    const edges = [...graph.querySelectorAll(".toc-edge")];
    if (!nodes.length) return;
    const closure = (idx) => coneOver(graph, idx, "up");
    function applyCone(idx) {
      if (idx == null) {
        for (const x of graph.querySelectorAll(".toc-faded")) x.classList.remove("toc-faded");
        return;
      }
      const cone = closure(idx);
      for (const e of edges) {
        const on = !e.classList.contains("fwd") && cone.has(e.dataset.from) && cone.has(e.dataset.to);
        e.classList.toggle("toc-faded", !on);
      }
      for (const n of nodes) {
        n.classList.toggle("toc-faded", !cone.has(n.getAttribute("data-idx")));
      }
    }
    graph.__applyCone = applyCone;
    nodes.forEach((node) => {
      node.addEventListener("mouseenter", () => {
        if (!isTouch()) lightPath(node, true);
      });
      node.addEventListener("mouseleave", () => {
        if (!isTouch()) lightPath(node, false);
      });
    });
    if (graph.__pinnedIdx != null) applyCone(graph.__pinnedIdx);
  }
  function lightPath(node, on) {
    const graph = node.closest(".toc-tree");
    if (!graph || !graph.__applyCone) return;
    graph.__applyCone(on ? node.getAttribute("data-idx") : graph.__pinnedIdx ?? null);
  }
  function pinTreeCurrent(graph, idx) {
    graph.__pinnedIdx = idx;
    if (graph.__applyCone) graph.__applyCone(idx);
  }
  function wireAll(root2) {
    root2.querySelectorAll(".toc .toc-tree").forEach((graph) => {
      if (graph.dataset.wired) return;
      graph.dataset.wired = "1";
      wireTree(graph);
    });
  }
  function setTocView(toc, tree2) {
    toc.classList.toggle("tree", tree2);
    for (const btn of toc.querySelectorAll(".toc-switch-btn")) {
      btn.setAttribute("aria-pressed", String(btn.dataset.tocView === "tree" === tree2));
    }
    for (const sw of toc.querySelectorAll(".toc-graph-toggle")) {
      sw.setAttribute("aria-checked", String(tree2));
    }
  }
  function setupSwitch(root2) {
    const buttons = root2.querySelectorAll(".toc .toc-switch-btn, .toc .toc-graph-toggle");
    if (!buttons.length) return;
    for (const btn of buttons) {
      btn.addEventListener("click", () => {
        const toc = btn.closest(".toc");
        if (!toc) return;
        const tree2 = btn.classList.contains("toc-graph-toggle") ? !toc.classList.contains("tree") : btn.dataset.tocView === "tree";
        setTocView(toc, tree2);
      });
    }
    document.documentElement.classList.add("has-toc-switch");
  }
  function setup(root2 = document) {
    wireAll(root2);
    setupSwitch(root2);
  }

  // rsm/static/latest.js
  var handlers = /* @__PURE__ */ new Map();
  var added = /* @__PURE__ */ new WeakMap();
  function listen(target, type, name, handler, options) {
    handlers.set(name, handler);
    let names = added.get(target);
    if (!names) added.set(target, names = /* @__PURE__ */ new Set());
    if (names.has(name)) return;
    names.add(name);
    target.addEventListener(type, (ev) => handlers.get(name)?.(ev), options);
  }
  function drop(prefix) {
    for (const name of [...handlers.keys()]) {
      if (name.startsWith(prefix)) handlers.delete(name);
    }
  }

  // rsm/static/paperlook.js
  var ATTRS = ["data-accent", "data-typography"];
  var MARK = "data-paper-look";
  function carryPaperLook(el) {
    const main2 = document.querySelector("main.manuscriptwrapper");
    el.setAttribute(MARK, "");
    for (const name of ATTRS) {
      const value = main2 && main2.getAttribute(name);
      if (value) el.setAttribute(name, value);
      else el.removeAttribute(name);
    }
  }
  function refreshPaperLook() {
    for (const el of document.querySelectorAll(`[${MARK}]`)) carryPaperLook(el);
  }

  // rsm/static/deplens.js
  var endPrevious = null;
  var closeOnTap = () => null;
  var closerAdded = false;
  var isDagStep = (el) => !el.closest(".calc");
  var stepsOf = (proofEl) => [...proofEl.querySelectorAll(".step")].filter(isDagStep);
  var RESULT_SELECTOR = ".theorem[id], .lemma[id], .corollary[id], .proposition[id]";
  var isResultEl = (el) => el.matches(RESULT_SELECTOR) && !el.classList.contains("definition");
  var stepNumber = (st) => {
    const el = st && st.querySelector(":scope > .hr-info-zone .step-number");
    return el ? el.textContent.trim().replace(/[^0-9.]/g, "") : "";
  };
  var resultLabel = (el) => el && (el.dataset.menuLabel || el.id) || "";
  var docMapGraph = () => document.querySelector(".rail-doc-map .toc-tree");
  var railItemForProof = (proof) => {
    const id = proof.dataset.nodeid;
    return id ? document.querySelector(`.proof-rail-item[data-proof="${id}"]`) : null;
  };
  function closureMap(adj, start) {
    const seen = /* @__PURE__ */ new Set([start]);
    const stack = [start];
    while (stack.length) {
      for (const n of adj.get(stack.pop()) || []) {
        if (!seen.has(n)) {
          seen.add(n);
          stack.push(n);
        }
      }
    }
    return seen;
  }
  var _resultGraph = null;
  function resultGraph() {
    if (_resultGraph) return _resultGraph;
    const results = /* @__PURE__ */ new Map();
    for (const el of document.querySelectorAll(RESULT_SELECTOR)) {
      if (el.id && !el.classList.contains("definition")) results.set(el.id, el);
    }
    const up = /* @__PURE__ */ new Map();
    const down = /* @__PURE__ */ new Map();
    const add = (a, b) => {
      if (a === b || !results.has(a) || !results.has(b)) return;
      if (!up.has(a)) up.set(a, /* @__PURE__ */ new Set());
      up.get(a).add(b);
      if (!down.has(b)) down.set(b, /* @__PURE__ */ new Set());
      down.get(b).add(a);
    };
    for (const proof of document.querySelectorAll(".proof[data-of]")) {
      const r = proof.dataset.of;
      if (!results.has(r)) continue;
      const item = railItemForProof(proof);
      if (item) {
        for (const node of item.querySelectorAll("a.toc-node.toc-node-result")) {
          const href = node.getAttribute("href") || "";
          if (href.startsWith("#")) add(r, href.slice(1));
        }
      }
      for (const a of proof.querySelectorAll('a[href^="#"]')) {
        add(r, a.getAttribute("href").slice(1));
      }
    }
    for (const [id, el] of results) {
      for (const a of el.querySelectorAll('a[href^="#"]')) {
        add(id, a.getAttribute("href").slice(1));
      }
    }
    _resultGraph = { results, up, down };
    return _resultGraph;
  }
  function stepModel(step) {
    const proofEl = step.closest(".proof[data-nodeid]");
    if (!proofEl) return null;
    const rail = document.querySelector(".proof-rail");
    if (!rail) return null;
    const railItem = rail.querySelector(
      `.proof-rail-item[data-proof="${proofEl.dataset.nodeid}"]`
    );
    const graph = railItem && railItem.querySelector(".toc-tree");
    if (!graph) return null;
    const steps = stepsOf(proofEl);
    const idx = steps.indexOf(step);
    if (idx < 0) return null;
    const lim = steps.length;
    const toIdx = (raw) => {
      const out = /* @__PURE__ */ new Set();
      for (const s of raw) {
        const i = Number(s);
        if (i !== idx && i >= 0 && i < lim) out.add(String(i));
      }
      return out;
    };
    return {
      units: steps.map((bodyEl, i) => ({ key: String(i), bodyEl })),
      anchorKey: String(idx),
      coneUp: () => toIdx(coneOver(graph, idx, "up")),
      coneDown: () => toIdx(coneOver(graph, idx, "down")),
      railGraph: graph,
      scope: "proof",
      // The graph also has the results proved elsewhere and the goal, which are
      // no steps of the proof, so its cones are taken from the graph itself.
      applyRail: (up, down, upActive, downActive) => {
        const cone = (dir, on) => {
          const set = on ? coneOver(graph, idx, dir) : /* @__PURE__ */ new Set();
          set.delete(String(idx));
          return set;
        };
        applyGraphRail(
          graph,
          cone("up", upActive),
          cone("down", downActive),
          String(idx),
          upActive,
          (n) => n.dataset.idx
        );
      },
      label: (k) => `Step ${stepNumber(steps[Number(k)]) || Number(k) + 1}`,
      noun: "step"
    };
  }
  function resultModel(el) {
    const g = resultGraph();
    if (!g.results.has(el.id)) return null;
    const exclude = (set, k) => {
      const out = new Set(set);
      out.delete(k);
      return out;
    };
    const sectionOf = (id) => {
      const r = g.results.get(id);
      const sec = r && r.closest("section, .section");
      return sec ? sec.id : null;
    };
    return {
      units: [...g.results].map(([key, bodyEl]) => ({ key, bodyEl })),
      anchorKey: el.id,
      coneUp: () => exclude(closureMap(g.up, el.id), el.id),
      coneDown: () => exclude(closureMap(g.down, el.id), el.id),
      railGraph: docMapGraph(),
      scope: "document",
      applyRail: (up, down, upActive) => {
        const graph = docMapGraph();
        if (!graph) return;
        const upSecs = new Set([...up].map(sectionOf).filter(Boolean));
        const downSecs = new Set([...down].map(sectionOf).filter(Boolean));
        const anchorSec = sectionOf(el.id);
        applyGraphRail(
          graph,
          upSecs,
          downSecs,
          anchorSec,
          upActive,
          (node) => {
            const h = node.getAttribute("href") || "";
            return h.startsWith("#") ? h.slice(1) : null;
          }
        );
      },
      label: () => resultLabel(el),
      noun: "result"
    };
  }
  function buildModel(anchorEl) {
    if (!anchorEl) return null;
    if (anchorEl.classList.contains("step") && !anchorEl.closest(".calc")) {
      return stepModel(anchorEl);
    }
    if (isResultEl(anchorEl)) return resultModel(anchorEl);
    return null;
  }
  function applyGraphRail(graph, up, down, anchorKey, upActive, keyOf) {
    for (const n of graph.querySelectorAll(".toc-node")) {
      const k = keyOf(n);
      const isAnchor = k != null && k === anchorKey;
      const isUp = k != null && up.has(k);
      const isDown = k != null && down.has(k);
      n.classList.toggle("deplens-anchor", isAnchor);
      n.classList.toggle("deplens-up", isUp && !isAnchor);
      n.classList.toggle("deplens-down", isDown && !isAnchor);
      n.classList.toggle("deplens-faded", upActive && !isAnchor && !isUp && !isDown);
    }
    const upSet = /* @__PURE__ */ new Set([...up, anchorKey]);
    const downSet = /* @__PURE__ */ new Set([...down, anchorKey]);
    for (const e of graph.querySelectorAll(".toc-edge")) {
      const fwd = e.classList.contains("fwd");
      const f = e.dataset.from;
      const t = e.dataset.to;
      const isUp = !fwd && up.size && upSet.has(f) && upSet.has(t);
      const isDown = !fwd && down.size && downSet.has(f) && downSet.has(t);
      e.classList.toggle("deplens-up", !!isUp);
      e.classList.toggle("deplens-down", !!isDown);
      e.classList.toggle("deplens-faded", upActive && !isUp && !isDown);
    }
  }
  var MARK_CLASSES = [
    "deplens-anchor",
    "deplens-up",
    "deplens-down",
    "deplens-faded"
  ];
  function lensConeSizes(anchorEl) {
    const m = buildModel(anchorEl);
    if (!m) return { up: 0, down: 0 };
    return { up: m.coneUp().size, down: m.coneDown().size };
  }
  function setup2(root2 = document) {
    if (endPrevious) endPrevious();
    endPrevious = teardown;
    const rail = root2.querySelector(".proof-rail");
    let active = null;
    let liveRegion2 = null;
    function announce3(msg) {
      if (!liveRegion2) {
        liveRegion2 = document.createElement("div");
        liveRegion2.className = "deplens-sr-status";
        liveRegion2.setAttribute("role", "status");
        liveRegion2.setAttribute("aria-live", "polite");
        document.body.appendChild(liveRegion2);
      }
      liveRegion2.textContent = "";
      requestAnimationFrame(() => {
        liveRegion2.textContent = msg;
      });
    }
    function showRail(model) {
      if (!rail) return;
      document.dispatchEvent(
        new CustomEvent("rail:show", {
          detail: { view: model.scope === "proof" ? "steps" : "contents" }
        })
      );
    }
    function clearMarks2() {
      if (!active) return;
      for (const u of active.model.units) u.bodyEl.classList.remove(...MARK_CLASSES);
      const graph = active.model.railGraph;
      if (graph) {
        graph.querySelectorAll("." + MARK_CLASSES.join(", .")).forEach((x) => x.classList.remove(...MARK_CLASSES));
      }
    }
    function applyMarks() {
      const { model, dirs } = active;
      const upActive = dirs.has("up");
      const up = upActive ? model.coneUp() : /* @__PURE__ */ new Set();
      const down = dirs.has("down") ? model.coneDown() : /* @__PURE__ */ new Set();
      for (const u of model.units) {
        const isAnchor = u.key === model.anchorKey;
        const isUp = up.has(u.key);
        const isDown = down.has(u.key);
        u.bodyEl.classList.toggle("deplens-anchor", isAnchor);
        u.bodyEl.classList.toggle("deplens-up", isUp);
        u.bodyEl.classList.toggle("deplens-down", isDown);
        u.bodyEl.classList.toggle(
          "deplens-faded",
          upActive && !isAnchor && !isUp && !isDown
        );
      }
      model.applyRail(up, down, upActive, dirs.has("down"));
    }
    let bar2 = null;
    function setBar() {
      if (!rail) return;
      const { model, dirs } = active;
      const upN = dirs.has("up") ? model.coneUp().size : 0;
      const downN = dirs.has("down") ? model.coneDown().size : 0;
      const sizes = { up: model.coneUp().size, down: model.coneDown().size };
      const other = dirs.has("up") && !dirs.has("down") && sizes.down > 0 ? "down" : dirs.has("down") && !dirs.has("up") && sizes.up > 0 ? "up" : null;
      if (!bar2) {
        bar2 = document.createElement("div");
        bar2.className = "deplens-bar";
        bar2.setAttribute("role", "status");
      }
      const noun = model.noun;
      const parts = [];
      if (upN) parts.push(`${upN} ${noun}${upN === 1 ? "" : "s"} it rests on`);
      if (downN) parts.push(`${downN} rest on it`);
      bar2.innerHTML = `<span class="deplens-bar-badge">Dependency lens</span><span class="deplens-bar-label">${model.label(model.anchorKey)} \xB7 ${parts.join(", ")}</span>` + (other ? `<span class="deplens-add" role="button" tabindex="0" data-dir="${other}">${other === "up" ? "Also: what it rests on" : "Also: what rests on it"}</span>` : "") + '<span class="deplens-exit" role="button" tabindex="0" aria-label="Clear dependency lens"><kbd class="deplens-kbd">Esc</kbd> Clear <span class="deplens-exit-x" aria-hidden="true">\xD7</span></span>';
      bar2.querySelector(".deplens-exit").onclick = exit;
      const add = bar2.querySelector(".deplens-add");
      if (add) add.onclick = () => toggleDir(add.dataset.dir);
      bar2.onkeydown = (ev) => {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const t = ev.target.closest(".deplens-exit, .deplens-add");
        if (!t) return;
        ev.preventDefault();
        if (t.classList.contains("deplens-exit")) exit();
        else toggleDir(t.dataset.dir);
      };
      carryPaperLook(bar2);
      if (!bar2.isConnected) document.body.appendChild(bar2);
      if (rail) rail.classList.add("deplensing");
    }
    function render() {
      applyMarks();
      setBar();
      const { model, dirs } = active;
      const label2 = model.label(model.anchorKey);
      const upN = dirs.has("up") ? model.coneUp().size : 0;
      const downN = dirs.has("down") ? model.coneDown().size : 0;
      const noun = model.noun;
      let msg;
      if (upN && downN) {
        msg = `Showing ${label2}'s dependencies: the ${upN} ${noun}s it rests on and the ${downN} that rest on it. Press Escape to clear.`;
      } else if (upN) {
        msg = `Showing the ${upN} ${noun}s that ${label2} rests on. Press Escape to clear.`;
      } else {
        msg = `Showing the ${downN} ${noun}s that rest on ${label2}. Press Escape to clear.`;
      }
      announce3(msg);
    }
    function teardown() {
      if (!active) return;
      clearMarks2();
      if (bar2) bar2.remove();
      if (rail) rail.classList.remove("deplensing");
      document.removeEventListener("keydown", onKeydown2);
      document.removeEventListener("click", onClickAway, true);
      active = null;
    }
    function exit() {
      if (!active) return;
      teardown();
      announce3("Dependency lens cleared.");
    }
    function onKeydown2(ev) {
      if (ev.key === "Escape") exit();
    }
    function outsideLens(t) {
      return !(t.closest(".deplens-bar") || t.closest(".proof-rail") || t.closest("#hr-menu-singleton") || active.anchorEl.contains(t) || active.model.units.some((u) => u.bodyEl.contains(t)));
    }
    function onClickAway(ev) {
      if (active && ev.target.closest && outsideLens(ev.target)) exit();
    }
    closeOnTap = (target) => active && outsideLens(target) ? exit : null;
    if (!closerAdded) {
      closerAdded = true;
      closesOnTapOutside((target) => closeOnTap(target));
    }
    function toggleDir(dir) {
      if (!active) return;
      clearMarks2();
      if (active.dirs.has(dir)) active.dirs.delete(dir);
      else active.dirs.add(dir);
      if (!active.dirs.size) {
        exit();
        return;
      }
      render();
    }
    function show(anchorEl, dir) {
      const model = buildModel(anchorEl);
      if (!model) return;
      if (active && active.anchorEl === anchorEl) {
        toggleDir(dir);
        return;
      }
      teardown();
      active = { model, anchorEl, dirs: /* @__PURE__ */ new Set([dir]) };
      showRail(model);
      render();
      document.addEventListener("keydown", onKeydown2);
      document.addEventListener("click", onClickAway, true);
      document.dispatchEvent(new CustomEvent("rsm:focus-enter"));
    }
    listen(root2, "deplens:show", "deplens:show", (ev) => {
      const anchor = ev.target.closest && ev.target.closest(".step, " + RESULT_SELECTOR);
      if (!anchor) return;
      const dir = ev.detail && ev.detail.direction;
      if (dir !== "up" && dir !== "down") return;
      show(anchor, dir);
    });
  }

  // rsm/static/margin.js
  var READY_CLASS = "has-margin";
  var MARGIN_GAP_REM = 1;
  var STACK_GAP_REM = 0.75;
  var items = /* @__PURE__ */ new Map();
  var resizeObs = null;
  var frame = 0;
  function addMarginItem(anchor, item) {
    if (items.get(item) === anchor) return;
    items.set(item, anchor);
    item.classList.add("rsm-margin-item");
    if (resizeObs) {
      resizeObs.observe(item);
      resizeObs.observe(anchor);
    }
    schedule();
  }
  function marginOn() {
    const el = document.querySelector("main.manuscriptwrapper") || document.documentElement;
    const on = getComputedStyle(el).getPropertyValue("--rsm-margin-on");
    return on.trim() === "1";
  }
  function clear(item) {
    item.style.removeProperty("left");
    item.style.removeProperty("top");
  }
  function layoutMargin() {
    frame = 0;
    for (const [item, anchor] of items) {
      if (!item.isConnected || !anchor.isConnected) items.delete(item);
    }
    const live = [...items].filter(([, a]) => a.getClientRects().length);
    if (!marginOn()) {
      for (const [item] of items) clear(item);
    } else if (live.length) {
      place(live);
    }
    document.dispatchEvent(new CustomEvent("rsm:margin-layout"));
  }
  function place(live) {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    for (const [item] of live) {
      item.style.left = "0px";
      item.style.top = "0px";
    }
    const rows = live.map(([item, anchor]) => {
      const column = anchor.closest(".manuscript") || document.body;
      return {
        item,
        zero: item.getBoundingClientRect(),
        anchorTop: anchor.getBoundingClientRect().top,
        x: column.getBoundingClientRect().right + MARGIN_GAP_REM * rem
      };
    });
    rows.sort((a, b) => a.anchorTop - b.anchorTop);
    let floor2 = -Infinity;
    for (const r of rows) {
      const top = Math.max(r.anchorTop, floor2);
      r.item.style.left = r.x - r.zero.left + "px";
      r.item.style.top = top - r.zero.top + "px";
      floor2 = top + r.zero.height + STACK_GAP_REM * rem;
    }
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(layoutMargin);
  }
  var ready = false;
  function setup3() {
    if (ready) return;
    ready = true;
    const html = document.documentElement;
    html.classList.add(READY_CLASS);
    new MutationObserver(schedule).observe(html, {
      attributes: true,
      attributeFilter: ["class", "data-reading-measure"]
    });
    window.addEventListener("resize", schedule);
    if (window.ResizeObserver) {
      resizeObs = new ResizeObserver(schedule);
      for (const [item, anchor] of items) {
        resizeObs.observe(item);
        resizeObs.observe(anchor);
      }
      for (const m of document.querySelectorAll(".manuscript")) resizeObs.observe(m);
    }
    let sliding = 0;
    const follow2 = () => {
      layoutMargin();
      if (sliding) frame = requestAnimationFrame(follow2);
    };
    document.addEventListener("transitionrun", (ev) => {
      if (!ev.target.matches || !ev.target.matches("main.manuscriptwrapper")) return;
      if (!sliding++) {
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(follow2);
      }
    });
    const stop2 = (ev) => {
      if (!ev.target.matches || !ev.target.matches("main.manuscriptwrapper")) return;
      sliding = Math.max(0, sliding - 1);
      if (!sliding) schedule();
    };
    document.addEventListener("transitionend", stop2);
    document.addEventListener("transitioncancel", stop2);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(schedule);
    window.addEventListener("load", schedule);
    schedule();
  }

  // rsm/static/asides.js
  var READY_CLASS2 = "has-asides";
  var OPEN = "rsm-aside-open";
  var LIT = "rsm-aside-lit";
  var MARKERS = ".manuscriptwrapper a.aside-phrase";
  var listening = false;
  var keyLit = null;
  function asideOf(marker) {
    const id = (marker.getAttribute("href") || "").replace(/^#/, "");
    const el = id && document.getElementById(id);
    return el && el.matches(".aside") ? el : null;
  }
  function markerOf(aside) {
    return document.getElementById("call-" + aside.id);
  }
  function setup4(root2 = document) {
    document.documentElement.classList.add(READY_CLASS2);
    for (const marker of root2.querySelectorAll(MARKERS)) {
      const aside = asideOf(marker);
      if (!aside) continue;
      marker.setAttribute("aria-controls", aside.id);
      addMarginItem(marker, aside);
    }
    syncExpanded();
    if (listening) return;
    listening = true;
    document.addEventListener("click", onClick);
    document.addEventListener("keydown", onKeydown);
    document.addEventListener("mouseover", onPointer);
    document.addEventListener("mouseout", onPointer);
    document.addEventListener("focusin", onFocus);
    document.addEventListener("focusout", onFocus);
    window.addEventListener("hashchange", openHashTarget);
    openHashTarget();
    document.addEventListener("rsm:margin-layout", syncExpanded);
  }
  function syncExpanded() {
    const toggles = !marginOn();
    for (const marker of document.querySelectorAll(MARKERS)) {
      const aside = asideOf(marker);
      if (!aside) continue;
      if (toggles) {
        marker.setAttribute("aria-expanded", String(aside.classList.contains(OPEN)));
      } else {
        marker.removeAttribute("aria-expanded");
      }
    }
  }
  function toggle(marker, open) {
    const aside = asideOf(marker);
    if (!aside) return;
    const now = open === void 0 ? !aside.classList.contains(OPEN) : open;
    aside.classList.toggle(OPEN, now);
    if (!marginOn()) marker.setAttribute("aria-expanded", String(now));
    if (now) closePreview(marker);
  }
  function closestMarker(target) {
    return target && target.closest ? target.closest(MARKERS) : null;
  }
  function onClick(ev) {
    const marker = closestMarker(ev.target);
    if (marker && asideOf(marker)) {
      ev.preventDefault();
      const aside = asideOf(marker);
      if (marginOn()) {
        if (isTouch()) tapLight(marker, aside);
        return;
      }
      toggle(marker);
      if (isTouch()) {
        keyLit = null;
        if (aside.classList.contains(OPEN)) lightOnly(marker, aside);
        else light(marker, aside, false);
      }
      return;
    }
    if (!isTouch() || !marginOn()) return;
    if (ev.target.closest("a[href], button")) return;
    const pair = pairFrom(ev.target);
    if (pair) tapLight(pair.marker, pair.aside);
  }
  function tapLight(marker, aside) {
    keyLit = null;
    if (aside.classList.contains(LIT)) light(marker, aside, false);
    else lightOnly(marker, aside);
  }
  function lightOnly(marker, aside) {
    for (const el of document.querySelectorAll("." + LIT)) el.classList.remove(LIT);
    light(marker, aside, true);
  }
  function onKeydown(ev) {
    if (ev.key !== " " && ev.key !== "Spacebar") return;
    const marker = closestMarker(ev.target);
    if (!marker || !asideOf(marker)) return;
    ev.preventDefault();
    ev.stopPropagation();
    if (!marginOn()) toggle(marker);
  }
  function light(marker, aside, on) {
    marker.classList.toggle(LIT, on);
    aside.classList.toggle(LIT, on);
  }
  function pairFrom(target) {
    if (!target || !target.closest) return null;
    const marker = target.closest(MARKERS);
    if (marker) {
      const aside2 = asideOf(marker);
      return aside2 ? { marker, aside: aside2 } : null;
    }
    const aside = target.closest(".manuscriptwrapper .aside");
    if (!aside) return null;
    const m = markerOf(aside);
    return m ? { marker: m, aside } : null;
  }
  function onPointer(ev) {
    if (isTouch()) return;
    const pair = pairFrom(ev.target);
    if (!pair) return;
    const into = pairFrom(ev.relatedTarget);
    if (into && into.aside === pair.aside) return;
    light(pair.marker, pair.aside, ev.type === "mouseover");
  }
  function onFocus(ev) {
    const marker = closestMarker(ev.target);
    if (!marker) return;
    const aside = asideOf(marker);
    if (!aside) return;
    const on = ev.type === "focusin";
    if (isTouch()) {
      if (on ? !lastInputWasKey() : keyLit !== marker) return;
      keyLit = on ? marker : null;
      if (on) {
        lightOnly(marker, aside);
        return;
      }
    }
    light(marker, aside, on);
  }
  function openHashTarget() {
    const id = decodeURIComponent((location.hash || "").slice(1));
    const aside = id && document.getElementById(id);
    if (!aside || !aside.matches(".aside")) return;
    const marker = markerOf(aside);
    if (marker) toggle(marker, true);
  }
  function closePreview(marker) {
    const $2 = window.jQuery;
    if (!$2 || !marker.classList.contains("tooltipstered")) return;
    try {
      $2(marker).tooltipster("close");
    } catch (err) {
    }
  }
  function previewWanted(marker) {
    const aside = asideOf(marker);
    if (!aside || marginOn()) return false;
    if (aside.classList.contains(OPEN)) return false;
    return !isTouch();
  }

  // rsm/static/rawhtml.js
  function swapIn(root2) {
    for (const el of root2.querySelectorAll(".rawhtml:not([data-fallback])")) {
      const alt = el.querySelector(":scope > .rawhtml-alt");
      el.replaceChildren(...alt ? alt.childNodes : []);
      el.setAttribute("data-fallback", "");
    }
  }
  function withoutRawHtml(html) {
    if (!html || !html.includes("rawhtml")) return html;
    const t = document.createElement("template");
    t.innerHTML = html;
    swapIn(t.content);
    return t.innerHTML;
  }
  function cloneWithoutRawHtml(el) {
    if (!el.matches(".rawhtml") && !el.querySelector(".rawhtml")) {
      return el.cloneNode(true);
    }
    const t = document.createElement("template");
    t.innerHTML = el.outerHTML;
    swapIn(t.content);
    return document.importNode(t.content.firstElementChild, true);
  }

  // rsm/static/phone.js
  function isPhone(el) {
    return getComputedStyle(el).getPropertyValue("--rsm-phone").trim() === "1";
  }
  function watchPhone(el, callback) {
    const main2 = el.closest(".manuscriptwrapper") || el;
    let now = isPhone(el);
    const observer2 = new ResizeObserver(() => {
      const next = isPhone(el);
      if (next === now) return;
      now = next;
      callback(next);
    });
    observer2.observe(main2);
    if (main2.parentElement) observer2.observe(main2.parentElement);
    return observer2;
  }

  // rsm/static/mathscroll.js
  var BLOCKS = ".mathblock, .calc";
  var ROW_ZONE = ".hr-content-zone > .statement > .paragraph > .hr-content-zone";
  var ROW = `.step > ${ROW_ZONE}`;
  var ZONES = `.mathblock > .hr-content-zone, .calc > .hr-content-zone > ${ROW}`;
  var TABLES = ".table-scroll";
  var CODE = ".codeblock pre, .tooltipster-base pre";
  var CAPTIONED = `${TABLES}, ${CODE}`;
  var SCROLLERS = `${ZONES}, ${CAPTIONED}`;
  var SLACK = 0.5;
  var TOLERANCE = 4e-3;
  var MAX_ROUNDS = 10;
  var observer = null;
  var observed = /* @__PURE__ */ new Set();
  var listening2 = false;
  var scheduled = false;
  var printing = window.matchMedia("print");
  function zoneOverflows(zone) {
    return zone.scrollWidth > zone.clientWidth;
  }
  function label(zone) {
    if (zone.matches(CAPTIONED)) {
      const table = zone.matches(TABLES);
      const box = table ? zone.parentElement : zone.closest(".codeblock") || zone.closest(".hr")?.parentElement;
      const caption = box?.querySelector(":scope > figcaption .label");
      const name = caption ? caption.textContent.replace(/\s+/g, " ").trim().replace(/\.$/, "") : "";
      return `${name || (table ? "Table" : "Code Block")}, scrolls horizontally`;
    }
    const number = zone.parentElement?.matches(".mathblock") ? zone.parentElement.querySelector(":scope > .hr-info-zone .eqn-number") : zone.closest(".calc")?.querySelector(":scope > .hr-content-zone > .step > .hr-info-zone .eqn-number");
    const text = number ? number.textContent.trim() : "";
    return text ? `Equation ${text}, scrolls horizontally` : "Equation, scrolls horizontally";
  }
  function numbered(zone) {
    if (zone.matches(CAPTIONED)) return /\d/.test(label(zone));
    const el = zone.parentElement?.matches(".mathblock") ? zone.parentElement : zone.closest(".step");
    return Boolean(el?.querySelector(":scope > .hr-info-zone .eqn-number"));
  }
  function role(zone) {
    if (!zone.closest(".manuscript") || !numbered(zone)) return "group";
    if (!zone.matches(CAPTIONED)) return "region";
    const name = label(zone);
    const same = [...document.querySelectorAll(`.manuscript :is(${CAPTIONED})`)].filter((z) => label(z) === name);
    return same.length > 1 ? "group" : "region";
  }
  function shadow(zone) {
    const end = zone.scrollWidth - zone.clientWidth;
    zone.classList.toggle("math-more-start", end > 0 && zone.scrollLeft > SLACK);
    zone.classList.toggle("math-more-end", end > 0 && zone.scrollLeft < end - SLACK);
  }
  function update(zone) {
    if (zoneOverflows(zone)) {
      zone.setAttribute("tabindex", "0");
      zone.setAttribute("role", role(zone));
      zone.setAttribute("aria-label", label(zone));
    } else {
      zone.removeAttribute("tabindex");
      zone.removeAttribute("role");
      zone.removeAttribute("aria-label");
    }
    if (zone.matches(ZONES)) shadow(zone);
  }
  function zoomOf(el) {
    const width = el.offsetWidth;
    return width ? el.getBoundingClientRect().width / width : 1;
  }
  function sidePadding(el) {
    const style = getComputedStyle(el);
    return parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
  }
  function mathWidth(zone, zoom) {
    let width = 0;
    for (const math of zone.querySelectorAll("mjx-container > mjx-math")) {
      width = Math.max(width, math.getBoundingClientRect().width);
    }
    return width / zoom;
  }
  function floor() {
    if (printing.matches) return 0;
    return parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--math-fit-floor")) || 1;
  }
  function fitOf(block) {
    return parseFloat(block.style.getPropertyValue("--math-fit")) || 1;
  }
  function scaleFor(need, room, least) {
    if (need <= room + SLACK) return 1;
    return Math.max(least, Math.floor((room - SLACK) / need * 1e3) / 1e3);
  }
  function reachOf(info, width, zoom) {
    const cell = info.querySelector(":scope > .hr-info");
    if (!cell) return 0;
    const reach = sidePadding(info) + parseFloat(getComputedStyle(cell).minWidth);
    return width / zoom + SLACK >= reach ? reach : 0;
  }
  function measureRow(el, zone, fit) {
    const zoom = zoomOf(zone);
    const width = mathWidth(zone, zoom);
    const need = width / fit;
    const z = zone.getBoundingClientRect();
    const info = el.querySelector(":scope > .hr-info-zone");
    const i = info ? info.getBoundingClientRect() : null;
    const hasInfo = i && i.width > 0;
    const beside = ((hasInfo ? i.left : z.right) - z.left) / zoom - sidePadding(zone);
    const pinned2 = el.matches(".mathblock.pin-hr");
    const hasCell = hasInfo && !pinned2 && (!el.matches(".mathblock") || info.querySelector(".eqn-number"));
    const reach = hasCell ? reachOf(info, i.width, zoom) : 0;
    const under = reach > 0 && need > beside + SLACK;
    const room = under ? beside + reach : beside;
    return { el, zone, width, need, under, room };
  }
  function measureRows(block, fit) {
    const rows = block.matches(".calc") ? [...block.querySelectorAll(":scope > .hr-content-zone > .step")].map((row2) => [row2, row2.querySelector(`:scope > ${ROW_ZONE}`)]) : [[block, block.querySelector(":scope > .hr-content-zone")]];
    return rows.filter(([, zone]) => zone && zone.querySelector("mjx-container")).map(([el, zone]) => measureRow(el, zone, fit));
  }
  function nearFullSize(rows) {
    const ratio = Math.max(...rows.map(({ need, room }) => need / (room + SLACK)));
    return Math.abs(ratio - 1) < TOLERANCE;
  }
  function overflows({ el, zone, width, under, room }, moving = false) {
    if (width > room + SLACK) return true;
    const inPlace = !moving && el.classList.contains("math-number-under") === under;
    return inPlace && width > room - SLACK && zoneOverflows(zone);
  }
  function scaleOf(rows, least) {
    return Math.min(...rows.map(({ need, room }) => scaleFor(need, room, least)));
  }
  function scaleFromFullSize(rows, least) {
    const scale = scaleOf(rows, least);
    if (scale < 1 || !rows.some((row2) => overflows(row2))) return scale;
    const fits = Math.min(...rows.map(({ need, room }) => room / need));
    return Math.max(least, Math.min(0.999, Math.floor(fits * 1e3) / 1e3));
  }
  function keeps({ fit, rows }, least) {
    if (fit >= 1 || nearFullSize(rows)) return false;
    const scale = scaleOf(rows, least);
    if (fit === least && scale === least) return true;
    return scale < 1 && Math.abs(scale - fit) < TOLERANCE && rows.every((row2) => {
      return row2.el.classList.contains("math-number-under") === row2.under && !overflows(row2);
    });
  }
  function setStyle(el, name, value) {
    if (value === null) {
      if (el.style.getPropertyValue(name)) el.style.removeProperty(name);
    } else if (el.style.getPropertyValue(name) !== value) {
      el.style.setProperty(name, value);
    }
  }
  function moveNumbers(rows) {
    const moving = rows.filter(({ el, under }) => el.classList.contains("math-number-under") !== under);
    for (const { el, under } of moving) el.classList.toggle("math-number-under", under);
    return moving.length > 0;
  }
  function setScale(block, scale) {
    setStyle(block, "--math-fit", scale < 1 ? String(scale) : null);
  }
  function refreshMath(root2) {
    const least = floor();
    const all = within2(root2, BLOCKS).map((block) => ({ block, fit: fitOf(block) })).map((state) => ({ ...state, rows: measureRows(state.block, state.fit) })).filter(({ rows }) => rows.length);
    const changing = [];
    for (const state of all) {
      state.scale = state.fit;
      if (!keeps(state, least)) changing.push(state);
    }
    const shrunk = changing.filter(({ fit }) => fit < 1);
    for (const { block } of shrunk) setScale(block, 1);
    for (const state of shrunk) state.rows = measureRows(state.block, 1);
    for (const state of changing) state.scale = scaleFromFullSize(state.rows, least);
    for (const state of all) {
      state.moving = moveNumbers(state.rows);
      setScale(state.block, state.scale);
    }
    let check = changing;
    for (let round = 0; check.length && round < MAX_ROUNDS; round += 1) {
      check = check.filter(({ scale }) => scale < 1 && scale > least);
      check = check.filter(({ block, scale, moving }) => measureRows(block, scale).some((row2) => overflows(row2, moving)));
      for (const state of check) {
        state.scale = Math.max(least, Math.round(state.scale * 1e3 - 1) / 1e3);
        setScale(state.block, state.scale);
      }
    }
  }
  function within2(root2, selector) {
    const found = [...root2.querySelectorAll(selector)];
    if (root2 instanceof Element && root2.matches(selector)) found.unshift(root2);
    return found;
  }
  function refresh(root2 = document) {
    refreshMath(root2);
    within2(root2, SCROLLERS).forEach(update);
  }
  function refreshAll() {
    scheduled = false;
    refresh(document);
  }
  function schedule2() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(refreshAll);
  }
  function watch(root2) {
    if (!observer && typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(schedule2);
    }
    if (!observer) return;
    observed.forEach((zone) => {
      if (!zone.isConnected) {
        observer.unobserve(zone);
        observed.delete(zone);
      }
    });
    within2(root2, SCROLLERS).forEach((zone) => {
      if (!observed.has(zone)) {
        observer.observe(zone);
        observed.add(zone);
      }
    });
  }
  function listen2() {
    if (listening2) return;
    listening2 = true;
    document.addEventListener("scroll", (event) => {
      const zone = event.target;
      if (zone instanceof Element && zone.matches(ZONES)) shadow(zone);
    }, { capture: true, passive: true });
    document.addEventListener("rsm:math-rendered", (event) => {
      const root2 = event.detail?.root || document;
      watch(root2);
      refresh(root2);
    });
    document.addEventListener("rail:pin", (event) => {
      const node = event.detail?.node;
      if (!node) return;
      for (const zone of within2(node, SCROLLERS)) {
        if (zone.hasAttribute("role")) zone.setAttribute("role", "group");
      }
      watch(node);
      schedule2();
    });
    new MutationObserver(refreshAll).observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-reading-size", "data-reading-measure", "data-reading-typeface"]
    });
    document.fonts?.addEventListener?.("loadingdone", refreshAll);
    window.addEventListener("beforeprint", refreshAll);
    window.addEventListener("afterprint", refreshAll);
    printing.addEventListener?.("change", refreshAll);
  }
  async function setup5(root2 = document) {
    listen2();
    watch(root2);
    refresh(root2);
    await mathIdle();
    refresh(root2);
    if (document.fonts) {
      document.fonts.ready.then(() => refresh(root2));
    }
  }

  // rsm/static/highlights.js
  var COLORS = ["yellow", "green", "blue", "pink", "purple"];
  var STORE_PREFIX = "rsm-highlights:";
  var LAST_KEY = "rsm-highlight-color";
  var SHOW_DELAY_MS = 150;
  var GAP_PX = 8;
  var EDGE_PX = 8;
  var CHROME = [
    ".hr-collapse-zone",
    ".hr-menu-zone",
    ".hr-border-zone",
    ".hr-spacer-zone",
    ".hr-info-zone",
    ".stepnum-runin",
    ".math-preamble",
    "button",
    "svg",
    "script",
    "style",
    "template",
    ".rsm-minimap",
    ".rail-strip",
    ".rsm-hl-row"
  ].join(",");
  var COPIES = ".proof-rail, .tooltipster-base, .rsm-minimap, .rail-strip";
  var COPY_ROOTS = ".tooltipster-base, [data-pin-target]:not(.ref-pin), [data-hl-copy]";
  var MATH = "span.math, div.mathblock";
  var main = null;
  var list = [];
  var hosted = false;
  var lastColor = "yellow";
  var row = null;
  var rowFor = null;
  var showTimer = null;
  var selected = null;
  var rowPressed = false;
  var pointerDown = false;
  var dismissed = false;
  var editing = null;
  var touchStartAt = 0;
  var touchMoved = false;
  var skipClick = false;
  var bound = false;
  var copyWatch = null;
  var pendingCopies = /* @__PURE__ */ new Set();
  var flushQueued = false;
  function setup6(root2 = document, { highlights } = {}) {
    const m = root2.querySelector("main.manuscriptwrapper");
    if (!m || m.getAttribute("data-highlights") === "false") {
      main = null;
      return;
    }
    main = m;
    closeRow();
    try {
      lastColor = localStorage.getItem(LAST_KEY) || "yellow";
    } catch (e) {
      lastColor = "yellow";
    }
    if (!COLORS.includes(lastColor)) lastColor = "yellow";
    hosted = Array.isArray(highlights);
    list = hosted ? highlights.filter(valid).map((h) => structuredClone(h)) : load();
    renderAll();
    bind();
  }
  function storeKey() {
    return STORE_PREFIX + location.pathname;
  }
  function load() {
    try {
      const raw = JSON.parse(localStorage.getItem(storeKey()) || "[]");
      return Array.isArray(raw) ? raw.filter(valid) : [];
    } catch (e) {
      return [];
    }
  }
  function save() {
    if (hosted) return;
    try {
      if (list.length) localStorage.setItem(storeKey(), JSON.stringify(list));
      else localStorage.removeItem(storeKey());
    } catch (e) {
    }
  }
  function validPoint(p) {
    return !!p && typeof p.src === "string" && Number.isInteger(p.offset);
  }
  function valid(h) {
    return !!h && typeof h.id === "string" && COLORS.includes(h.color) && validPoint(h.start) && validPoint(h.end) && typeof h.text === "string";
  }
  function fireChange(action, h) {
    main.dispatchEvent(
      new CustomEvent("rsm:highlight", { bubbles: true, detail: { action, highlight: structuredClone(h) } })
    );
  }
  function newId() {
    return "h" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  }
  function inCopy(el) {
    return !!el.closest(COPIES);
  }
  function surfaceOf(node) {
    const el = closestEl(node);
    if (!el || !main) return null;
    if (el.closest(".rsm-hl-row, .rail-strip, .rsm-minimap")) return null;
    const copy = el.closest(COPY_ROOTS);
    if (copy) return copy;
    return main.contains(el) && !inCopy(el) ? main : null;
  }
  function ownedBy(el, root2) {
    return root2 === main ? !inCopy(el) : el.closest(COPY_ROOTS) === root2;
  }
  function within3(root2, sel) {
    const found = [...root2.querySelectorAll(sel)];
    if (root2.matches(sel)) found.unshift(root2);
    return found.filter((el) => ownedBy(el, root2));
  }
  function isBlock(el) {
    return el.hasAttribute("data-source-start") && !el.matches("span") && !el.matches(MATH);
  }
  function blockOf(node, root2) {
    let el = closestEl(node);
    while (el) {
      if (isBlock(el)) return el;
      if (el === root2) break;
      el = el.parentElement;
    }
    return null;
  }
  var PART = "span[data-source-start]:not(.math)";
  function partsOf(root2) {
    const parts = within3(root2, PART).filter((el) => !blockOf(el, root2));
    return parts.filter((el) => !parts.some((o) => o !== el && o.contains(el)));
  }
  function paperPartOf(part) {
    const src = part.getAttribute("data-source-start");
    const found = within3(main, `span[data-source-start="${src}"]`);
    return found.find((el) => el.className === part.className) || found[0] || null;
  }
  function frameOf(node, root2) {
    const block = blockOf(node, root2);
    if (block) return { el: block, src: block.getAttribute("data-source-start"), base: 0 };
    if (root2 === main) return null;
    const part = closestEl(node).closest(PART);
    if (!part || !ownedBy(part, root2)) return null;
    const paper = paperPartOf(part);
    const pb = paper && blockOf(paper, main);
    if (!pb) return null;
    return { el: part, src: pb.getAttribute("data-source-start"), base: offsetIn(pb, paper, 0, false) };
  }
  function findBlock(src, root2) {
    const found = within3(root2, `[data-source-start="${src}"]`).filter(isBlock);
    return found.find((el) => !found.some((o) => o !== el && el.contains(o))) || null;
  }
  function unitsOf(block) {
    const out = [];
    let pos = 0;
    const visit = (node) => {
      if (node.nodeType === 3) {
        const len = node.textContent.length;
        if (len) out.push({ kind: "text", node, start: pos, len });
        pos += len;
        return;
      }
      if (node.nodeType !== 1) return;
      if (node !== block && node.matches(CHROME)) return;
      if (node.matches(MATH)) {
        out.push({ kind: "math", node, start: pos, len: 1 });
        pos += 1;
        return;
      }
      for (const c of node.childNodes) visit(c);
    };
    visit(block);
    return out;
  }
  function pointAtOrBefore(r, node, offset) {
    return r.comparePoint(node, offset);
  }
  function offsetIn(block, node, offset, isEnd) {
    const units = unitsOf(block);
    const here = document.createRange();
    here.setStart(node, offset);
    for (const u of units) {
      if (u.kind === "text" && u.node === node) return u.start + Math.min(offset, u.len);
      if (u.kind === "math" && u.node.contains(node)) return isEnd ? u.start + 1 : u.start;
      if (pointAtOrBefore(here, u.node, 0) >= 0) return u.start;
    }
    const last = units[units.length - 1];
    return last ? last.start + last.len : 0;
  }
  function pointIn(block, offset, isEnd) {
    const units = unitsOf(block);
    for (const u of units) {
      if (u.kind === "text") {
        const inside = isEnd ? offset <= u.start + u.len : offset < u.start + u.len;
        if (inside && offset >= u.start) return [u.node, offset - u.start];
      } else {
        if (!isEnd && offset === u.start) return before(u.node);
        if (isEnd && offset === u.start + 1) return after(u.node);
      }
    }
    const last = units[units.length - 1];
    if (!last) return null;
    return last.kind === "text" ? [last.node, last.len] : after(last.node);
  }
  function before(el) {
    return [el.parentNode, Array.prototype.indexOf.call(el.parentNode.childNodes, el)];
  }
  function after(el) {
    const [p, i] = before(el);
    return [p, i + 1];
  }
  function widened(range) {
    const r = range.cloneRange();
    const startMath = closestEl(r.startContainer)?.closest(MATH);
    const endMath = closestEl(r.endContainer)?.closest(MATH);
    if (startMath) r.setStartBefore(startMath);
    if (endMath) r.setEndAfter(endMath);
    return r;
  }
  function closestEl(node) {
    return node && (node.nodeType === 1 ? node : node.parentElement);
  }
  function anchorOf(range, root2) {
    const r = widened(range);
    const sf = frameOf(r.startContainer, root2);
    const ef = frameOf(r.endContainer, root2);
    if (!sf || !ef) return null;
    return {
      start: { src: sf.src, offset: sf.base + offsetIn(sf.el, r.startContainer, r.startOffset, false) },
      end: { src: ef.src, offset: ef.base + offsetIn(ef.el, r.endContainer, r.endOffset, true) }
    };
  }
  function rangeOf(h, root2 = main) {
    const sb = findBlock(h.start.src, root2);
    const eb = findBlock(h.end.src, root2);
    if (!sb || !eb) return null;
    const s = pointIn(sb, h.start.offset, false);
    const e = pointIn(eb, h.end.offset, true);
    if (!s || !e) return null;
    const r = document.createRange();
    r.setStart(...s);
    r.setEnd(...e);
    return r.collapsed ? null : r;
  }
  function textOf(range) {
    let out = "";
    const visit = (node) => {
      if (!range.intersectsNode(node)) return;
      if (node.nodeType === 3) {
        let s = node.textContent;
        if (node === range.endContainer) s = s.slice(0, range.endOffset);
        if (node === range.startContainer) s = s.slice(range.startOffset);
        out += s;
        return;
      }
      if (node.nodeType !== 1) return;
      if (node.matches(CHROME)) return;
      if (node.matches(MATH)) {
        const latex = (node.dataset.latex || "").trim();
        out += node.matches("div.mathblock") ? ` $$${latex}$$ ` : `$${latex}$`;
        return;
      }
      for (const c of node.childNodes) visit(c);
    };
    const root2 = range.commonAncestorContainer;
    if (root2.nodeType === 3) visit(root2);
    else for (const c of root2.childNodes) visit(c);
    return out.replace(/\s+/g, " ").trim();
  }
  function clearMarks(root2) {
    const parents = /* @__PURE__ */ new Set();
    within3(root2, "mark.rsm-hl").forEach((m) => {
      parents.add(m.parentNode);
      m.replaceWith(...m.childNodes);
    });
    parents.forEach((p) => p.isConnected && p.normalize());
    within3(root2, ".mathblock[data-hl-id]").forEach((el) => {
      el.removeAttribute("data-hl-color");
      el.removeAttribute("data-hl-id");
      el.removeAttribute("data-minimap-mark");
    });
  }
  function renderAll() {
    if (!main) return;
    clearMarks(main);
    const kept = [];
    for (const h of list) {
      const r = rangeOf(h);
      if (!r || textOf(r) !== h.text) continue;
      draw(h, r, main);
      kept.push(h);
    }
    if (kept.length !== list.length) {
      list = kept;
      save();
    }
    for (const c of document.querySelectorAll(COPY_ROOTS)) renderCopy(c);
    if (copyWatch) copyWatch.takeRecords();
  }
  function renderCopy(root2) {
    clearMarks(root2);
    const parts = partsOf(root2);
    for (const h of list) {
      const r = rangeOf(h, root2);
      if (r && textOf(r) === h.text) {
        draw(h, r, root2);
        continue;
      }
      for (const part of parts) drawInPart(h, part, root2);
    }
  }
  function drawInPart(h, part, root2) {
    const paper = paperPartOf(part);
    const pb = paper && blockOf(paper, main);
    if (!pb) return;
    const src = pb.getAttribute("data-source-start");
    if (h.start.src !== src && h.end.src !== src) return;
    const base = offsetIn(pb, paper, 0, false);
    const units = unitsOf(part);
    const len = units.length ? units[units.length - 1].start + units[units.length - 1].len : 0;
    const from = Math.max(0, (h.start.src === src ? h.start.offset : 0) - base);
    const to = Math.min(len, (h.end.src === src ? h.end.offset : Infinity) - base);
    if (to <= from) return;
    const make = (el, a, b) => {
      const s = pointIn(el, a, false);
      const e = pointIn(el, b, true);
      if (!s || !e) return null;
      const r = document.createRange();
      r.setStart(...s);
      r.setEnd(...e);
      return r.collapsed ? null : r;
    };
    const inCopy2 = make(part, from, to);
    const inPaper = make(pb, base + from, base + to);
    if (inCopy2 && inPaper && textOf(inCopy2) === textOf(inPaper)) draw(h, inCopy2, root2);
  }
  function watchCopies() {
    if (copyWatch) return;
    copyWatch = new MutationObserver((records) => {
      for (const rec of records) {
        for (const n of rec.addedNodes) {
          if (n.nodeType !== 1 || n.matches("mark.rsm-hl, .rsm-hl-row")) continue;
          const own = n.closest(COPY_ROOTS);
          if (own) pendingCopies.add(own);
          else n.querySelectorAll(COPY_ROOTS).forEach((c) => pendingCopies.add(c));
        }
      }
      if (pendingCopies.size && !flushQueued) {
        flushQueued = true;
        queueMicrotask(flushCopies);
      }
    });
    copyWatch.observe(document.body, { childList: true, subtree: true });
  }
  function flushCopies() {
    flushQueued = false;
    const roots = [...pendingCopies];
    pendingCopies.clear();
    if (!main) return;
    for (const r of roots) if (r.isConnected) renderCopy(r);
    copyWatch.takeRecords();
  }
  var BLOCK_PARENTS = "div, section, main, ol, ul, table, thead, tbody, tr, figure";
  function draw(h, range, root2) {
    const pieces = [];
    const visit = (node) => {
      if (!range.intersectsNode(node)) return;
      if (node.nodeType === 3) {
        if (!node.textContent.trim() && node.parentElement.matches(BLOCK_PARENTS)) return;
        pieces.push(node);
        return;
      }
      if (node.nodeType !== 1) return;
      if (node.matches(CHROME)) return;
      if (node.matches(MATH)) {
        pieces.push(node);
        return;
      }
      for (const c of [...node.childNodes]) visit(c);
    };
    const top = range.commonAncestorContainer;
    if (top.nodeType === 3) visit(top);
    else for (const c of [...top.childNodes]) visit(c);
    const { startContainer: sc, startOffset: so, endContainer: ec, endOffset: eo } = range;
    const marks = [];
    for (let node of pieces) {
      if (node.nodeType === 3) {
        let end = node.textContent.length;
        if (node === ec) end = eo;
        if (node === sc && so > 0) {
          node = node.splitText(so);
          end -= so;
        }
        if (end <= 0) continue;
        if (end < node.textContent.length) node.splitText(end);
        marks.push(wrap(node, h));
      } else if (node.matches("div.mathblock")) {
        node.setAttribute("data-hl-color", h.color);
        node.setAttribute("data-hl-id", h.id);
      } else {
        marks.push(wrap(node, h));
      }
    }
    if (marks.length) {
      marks[0].classList.add("hl-first");
      marks[marks.length - 1].classList.add("hl-last");
    }
    if (root2 !== main) return;
    const first = marks[0] || within3(main, `.mathblock[data-hl-id="${h.id}"]`)[0];
    if (first) first.setAttribute("data-minimap-mark", h.color);
  }
  function wrap(node, h) {
    const m = document.createElement("mark");
    m.className = "rsm-hl";
    m.dataset.color = h.color;
    m.dataset.hlId = h.id;
    node.parentNode.insertBefore(m, node);
    m.appendChild(node);
    return m;
  }
  function create(range, color, root2) {
    const a = anchorOf(range, root2);
    if (!a) return;
    const h = { id: newId(), color, start: a.start, end: a.end, text: "", created: Date.now() };
    const r = rangeOf(h);
    if (!r) return;
    h.text = textOf(r);
    if (!h.text) return;
    list.push(h);
    remember(color);
    save();
    renderAll();
    fireChange("create", h);
  }
  function recolor(id, color) {
    const h = list.find((x) => x.id === id);
    if (!h) return;
    h.color = color;
    remember(color);
    save();
    renderAll();
    fireChange("recolor", h);
  }
  function remove(id) {
    const h = list.find((x) => x.id === id);
    if (!h) return;
    list = list.filter((x) => x !== h);
    save();
    renderAll();
    fireChange("remove", h);
  }
  function samePoint(a, b) {
    return a.src === b.src && a.offset === b.offset;
  }
  function marksRange(id, root2) {
    const pieces = within3(root2, `mark.rsm-hl[data-hl-id="${id}"], .mathblock[data-hl-id="${id}"]`);
    if (!pieces.length) return null;
    const first = pieces[0];
    const last = pieces[pieces.length - 1];
    const r = document.createRange();
    if (first.matches("mark")) r.setStart(first, 0);
    else r.setStartBefore(first);
    if (last.matches("mark")) r.setEnd(last, last.childNodes.length);
    else r.setEndAfter(last);
    return r;
  }
  function pointKey(node, offset, root2) {
    if (!node) return null;
    const f = frameOf(node, root2);
    return f ? f.src + ":" + (f.base + offsetIn(f.el, node, offset, false)) : null;
  }
  function endsOf(sel, root2) {
    return [pointKey(sel.anchorNode, sel.anchorOffset, root2), pointKey(sel.focusNode, sel.focusOffset, root2)];
  }
  function isBackward(sel) {
    const r = document.createRange();
    r.setStart(sel.anchorNode, sel.anchorOffset);
    return r.comparePoint(sel.focusNode, sel.focusOffset) < 0;
  }
  function selectWords(id, root2) {
    const r = marksRange(id, root2);
    if (!r) return;
    const sel = document.getSelection();
    sel.removeAllRanges();
    sel.addRange(r);
    if (editing) editing.ends = endsOf(sel, root2);
  }
  function startEdit(id, root2, mark) {
    const h = list.find((x) => x.id === id);
    if (!h) return;
    if (editing && editing.id !== id) finishEdit();
    if (!editing) editing = { id, root: root2, before: { start: { ...h.start }, end: { ...h.end } }, ends: [] };
    editing.root = root2;
    focusBefore = document.activeElement;
    openRow({ kind: "edit", id, root: root2 }, rectOf(id, root2) || mark.getBoundingClientRect());
    selectWords(id, root2);
  }
  function finishEdit(clear2 = true) {
    if (!editing) return;
    follow(true);
    if (!editing) return;
    const { id, before: before2 } = editing;
    editing = null;
    const h = list.find((x) => x.id === id);
    if (h && (!samePoint(h.start, before2.start) || !samePoint(h.end, before2.end))) {
      save();
      fireChange("move", h);
    }
    if (clear2) document.getSelection().removeAllRanges();
  }
  function follow(closing = false) {
    const sel = document.getSelection();
    const now = currentSelection();
    if (!now || now.root !== editing.root) return;
    const h = list.find((x) => x.id === editing.id);
    if (!h) return;
    const ends = endsOf(sel, now.root);
    if (!ends.some((k) => k && editing.ends.includes(k))) {
      if (closing) return;
      finishEdit(false);
      closeRow();
      onSelectionChange();
      return;
    }
    const a = anchorOf(now.range, now.root);
    if (!a) return;
    if (samePoint(a.start, h.start) && samePoint(a.end, h.end)) {
      editing.ends = ends;
      return;
    }
    const r = rangeOf({ start: a.start, end: a.end });
    const text = r && textOf(r);
    if (!text) return;
    const backward = isBackward(sel);
    h.start = a.start;
    h.end = a.end;
    h.text = text;
    renderAll();
    const nr = marksRange(h.id, now.root);
    if (nr) {
      const s = [nr.startContainer, nr.startOffset];
      const e = [nr.endContainer, nr.endOffset];
      if (backward) sel.setBaseAndExtent(...e, ...s);
      else sel.setBaseAndExtent(...s, ...e);
    }
    editing.ends = endsOf(sel, now.root);
    if (!closing) replace();
  }
  function remember(color) {
    lastColor = color;
    try {
      localStorage.setItem(LAST_KEY, color);
    } catch (e) {
    }
  }
  function currentSelection() {
    const sel = document.getSelection();
    if (!main || !sel || sel.rangeCount === 0 || sel.isCollapsed) return null;
    const range = sel.getRangeAt(0);
    const root2 = surfaceOf(range.startContainer);
    if (!root2 || surfaceOf(range.endContainer) !== root2) return null;
    if (closestEl(range.startContainer).closest("input, textarea, [contenteditable]")) return null;
    if (!frameOf(range.startContainer, root2) || !frameOf(range.endContainer, root2)) return null;
    if (!range.toString().trim() && !closestEl(range.commonAncestorContainer).closest(MATH)) {
      if (!range.cloneContents().querySelector(MATH)) return null;
    }
    return { range, root: root2 };
  }
  function highlightAround(range) {
    const marks = (node) => {
      const el = closestEl(node);
      const m = el && el.closest("mark.rsm-hl");
      return m ? m.dataset.hlId : null;
    };
    const a = marks(range.startContainer);
    const b = marks(range.endContainer);
    return a && a === b ? a : null;
  }
  function onSelectionChange() {
    clearTimeout(showTimer);
    dismissed = false;
    if (editing) {
      follow();
      return;
    }
    if (rowFor && rowFor.kind === "edit") return;
    showTimer = setTimeout(() => {
      if (pointerDown || dismissed) return;
      const now = currentSelection();
      if (now) {
        selected = { range: now.range.cloneRange(), root: now.root };
        openRow({ kind: "select", root: now.root }, now.range.getBoundingClientRect());
      } else if (rowFor && rowFor.kind === "select" && !rowPressed) {
        closeRow();
      }
    }, SHOW_DELAY_MS);
  }
  function buildRow() {
    const el = document.createElement("div");
    el.className = "rsm-hl-row";
    el.setAttribute("role", "toolbar");
    el.setAttribute("aria-label", "Highlight");
    el.innerHTML = COLORS.map(
      (c) => `<button type="button" class="rsm-hl-swatch" data-color="${c}" aria-label="Highlight ${c}" aria-pressed="false" tabindex="-1"></button>`
    ).join("") + '<span class="rsm-hl-divider" aria-hidden="true"></span><button type="button" class="rsm-hl-remove" aria-label="Remove highlight" tabindex="-1"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7l16 0"/><path d="M10 11l0 6"/><path d="M14 11l0 6"/><path d="M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2 -2l1 -12"/><path d="M9 7v-3a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v3"/></svg></button>';
    el.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      rowPressed = true;
    });
    el.addEventListener("pointercancel", () => rowPressed = false);
    el.addEventListener("mousedown", (ev) => ev.preventDefault());
    el.addEventListener("click", onRowClick);
    el.addEventListener("keydown", onRowKey);
    carryPaperLook(el);
    document.body.appendChild(el);
    return el;
  }
  function bar() {
    if (!main || !isPhone(main)) return null;
    return main.querySelector(":scope > .rail-strip");
  }
  function openRow(what, rect) {
    if (!row || !row.isConnected) row = buildRow();
    const host = bar() || document.body;
    if (row.parentNode !== host) host.appendChild(row);
    rowFor = what;
    const editing2 = what.kind === "edit";
    const current = editing2 ? list.find((h) => h.id === what.id)?.color : null;
    row.classList.toggle("is-editing", editing2);
    row.querySelectorAll(".rsm-hl-swatch").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.color === current));
    });
    row.hidden = false;
    row.classList.add("is-open");
    if (host === document.body) place2(rect);
    else row.style.left = row.style.top = "";
  }
  function closeRow() {
    finishEdit();
    rowFor = null;
    selected = null;
    rowPressed = false;
    if (!row) return;
    row.classList.remove("is-open");
    row.hidden = true;
  }
  function place2(rect) {
    const w = row.offsetWidth;
    const h = row.offsetHeight;
    let top = rect.top - h - GAP_PX;
    if (top < EDGE_PX) top = rect.bottom + GAP_PX;
    let left = rect.left + rect.width / 2 - w / 2;
    left = Math.max(EDGE_PX, Math.min(left, window.innerWidth - w - EDGE_PX));
    row.style.left = left + window.scrollX + "px";
    row.style.top = top + window.scrollY + "px";
  }
  function replace() {
    if (!rowFor || !row || row.hidden) return;
    const host = bar() || document.body;
    if (row.parentNode !== host) {
      closeRow();
      return;
    }
    if (host !== document.body) return;
    if (rowFor.kind === "select") {
      const now = currentSelection();
      if (now) place2(now.range.getBoundingClientRect());
      else closeRow();
    } else {
      const rect = rectOf(rowFor.id, rowFor.root);
      if (rect) place2(rect);
      else closeRow();
    }
  }
  function onRowClick(ev) {
    const sw = ev.target.closest(".rsm-hl-swatch");
    const rm = ev.target.closest(".rsm-hl-remove");
    if (!sw && !rm) return;
    const what = rowFor;
    if (!what) return;
    if (what.kind === "select") {
      const now = currentSelection() || (selected && !selected.range.collapsed ? selected : null);
      if (now && sw) create(now.range, sw.dataset.color, now.root);
      document.getSelection().removeAllRanges();
    } else if (sw) {
      finishEdit();
      recolor(what.id, sw.dataset.color);
    } else if (rm) {
      remove(what.id);
    }
    closeRow();
    returnFocus();
  }
  function rowButtons() {
    return [...row.querySelectorAll("button")].filter((b) => b.offsetParent !== null);
  }
  function onRowKey(ev) {
    const buttons = rowButtons();
    const i = buttons.indexOf(document.activeElement);
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
      const next = ev.key === "ArrowRight" ? Math.min(buttons.length - 1, i + 1) : Math.max(0, i - 1);
      buttons[next].focus();
      ev.preventDefault();
    } else if (ev.key === "Home" || ev.key === "End") {
      buttons[ev.key === "Home" ? 0 : buttons.length - 1].focus();
      ev.preventDefault();
    }
  }
  var focusBefore = null;
  function returnFocus() {
    if (focusBefore && focusBefore.isConnected) focusBefore.focus({ preventScroll: true });
    focusBefore = null;
  }
  function ignoreKey(ev) {
    if (ev.metaKey || ev.ctrlKey || ev.altKey) return true;
    const t = ev.target;
    if (!t || t.nodeType !== 1) return false;
    if (t.isContentEditable) return true;
    return t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT";
  }
  function onKeyDown(ev) {
    if (!main) return;
    if (ev.key === "Escape") {
      if (row && !row.hidden) {
        const inRow = row.contains(document.activeElement);
        closeRow();
        dismissed = true;
        if (inRow) returnFocus();
      }
      return;
    }
    if (ev.key === "Tab" && !ev.shiftKey && row && !row.hidden && !row.contains(document.activeElement)) {
      focusBefore = document.activeElement;
      const first = rowButtons()[0];
      if (first) {
        first.focus();
        ev.preventDefault();
      }
      return;
    }
    if (ev.key !== "m" || ignoreKey(ev)) return;
    if (rowFor && rowFor.kind === "edit") {
      ev.preventDefault();
      remove(rowFor.id);
      closeRow();
      return;
    }
    const now = currentSelection();
    if (!now) return;
    ev.preventDefault();
    ev.stopPropagation();
    const around = highlightAround(now.range);
    if (around) remove(around);
    else create(now.range, lastColor, now.root);
    document.getSelection().removeAllRanges();
    closeRow();
  }
  function onClick2(ev) {
    if (!main || ev.button !== 0) return;
    if (row && row.contains(ev.target)) return;
    if (skipClick) {
      skipClick = false;
      return;
    }
    const t = ev.target.nodeType === 1 ? ev.target : ev.target.parentElement;
    if (!t) return;
    const mark = t.closest("mark.rsm-hl, .mathblock[data-hl-id]");
    const root2 = mark && surfaceOf(mark);
    const sel = document.getSelection();
    const selecting = sel && !sel.isCollapsed;
    if (editing && selecting && !t.closest("a")) return;
    if (!mark || !root2 || t.closest("a") || selecting) {
      if (rowFor && rowFor.kind === "edit") closeRow();
      return;
    }
    startEdit(mark.dataset.hlId, root2, mark);
  }
  function onTouchEnd(ev) {
    if (!main || touchMoved || ev.touches.length) return;
    if (ev.timeStamp - touchStartAt > LONG_PRESS_MS || pressIsSpent()) return;
    if (row && row.contains(ev.target)) return;
    const t = ev.target.nodeType === 1 ? ev.target : ev.target.parentElement;
    const mark = t && t.closest("mark.rsm-hl, .mathblock[data-hl-id]");
    const root2 = mark && surfaceOf(mark);
    if (!mark || !root2 || t.closest("a")) return;
    const sel = document.getSelection();
    if (!editing && sel && !sel.isCollapsed) return;
    startEdit(mark.dataset.hlId, root2, mark);
    skipClick = true;
  }
  function rectOf(id, root2) {
    if (!main || !root2 || !root2.isConnected) return null;
    const pieces = within3(root2, `mark.rsm-hl[data-hl-id="${id}"], .mathblock[data-hl-id="${id}"]`);
    if (!pieces.length) return null;
    const r = document.createRange();
    r.setStartBefore(pieces[0]);
    r.setEndAfter(pieces[pieces.length - 1]);
    return r.getBoundingClientRect();
  }
  function holds(tip) {
    if (!main || !tip) return false;
    const inTip = (root2) => !!root2 && (root2 === tip || tip.contains(root2));
    if (row && !row.hidden && rowFor && inTip(rowFor.root)) return true;
    const now = currentSelection();
    return !!now && !dismissed && inTip(now.root);
  }
  function bind() {
    watchCopies();
    if (bound) return;
    bound = true;
    document.addEventListener("selectionchange", onSelectionChange);
    document.addEventListener("pointerdown", (ev) => {
      skipClick = false;
      if (row && row.contains(ev.target)) return;
      pointerDown = true;
    }, true);
    document.addEventListener("pointerup", () => {
      pointerDown = false;
      onSelectionChange();
    }, true);
    document.addEventListener("pointercancel", () => {
      pointerDown = false;
      touchMoved = true;
      onSelectionChange();
    }, true);
    document.addEventListener("touchstart", (ev) => {
      touchStartAt = ev.timeStamp;
      touchMoved = false;
    }, { capture: true, passive: true });
    document.addEventListener("touchend", onTouchEnd, { passive: true });
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("click", onClick2);
    document.addEventListener("scroll", replace, { capture: true, passive: true });
    window.addEventListener("resize", replace);
  }

  // rsm/static/tooltips.js
  var copyOf = ($el) => $($el.toArray().map(cloneWithoutRawHtml));
  var PIN_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 4.5l-4 4l-4 1.5l-1.5 1.5l7 7l1.5 -1.5l1.5 -4l4 -4"/><path d="M9 15l-4.5 4.5"/><path d="M14.5 4l5.5 5.5"/></svg>';
  var PIN_FILLED_ICON = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M15.113 3.21l.094 .083l5.5 5.5a1 1 0 0 1 -1.175 1.59l-3.172 3.171l-1.424 3.797a1 1 0 0 1 -.158 .277l-.07 .08l-1.5 1.5a1 1 0 0 1 -1.32 .082l-.095 -.083l-2.793 -2.792l-3.793 3.792a1 1 0 0 1 -1.497 -1.32l.083 -.094l3.792 -3.793l-2.792 -2.793a1 1 0 0 1 -.083 -1.32l.083 -.094l1.5 -1.5a1 1 0 0 1 .258 -.187l.098 -.042l3.796 -1.425l3.171 -3.17a1 1 0 0 1 1.497 -1.26z"/></svg>';
  var PIN_LABEL = "Pin to the sidebar";
  var PINNED_LABEL = "Pinned in the sidebar";
  var pinned = [];
  function currentPins() {
    return [...pinned];
  }
  function isPinned(href) {
    return pinned.includes(href);
  }
  function buildExcerpt(rawHref) {
    if (!rawHref) return { content: "", error: "no-href" };
    const target = rawHref.replaceAll(".", "\\.").replaceAll(":", "\\:");
    if (target === "#") return { content: "", error: "no-label" };
    const $t = $(target);
    if (!$t[0]) return { content: "", error: "unknown" };
    const tag = $t.prop("tagName");
    const classes = $t[0].classList;
    let content = "";
    let clone;
    if (tag === "LI" && classes.contains("note")) {
      clone = copyOf($t);
      clone.find(".note-backlink").remove();
      const zone = clone.find(".hr-content-zone").first();
      content = `<div class="note-preview">${(zone[0] ? zone : clone).html()}</div>`;
    } else if (tag === "DIV" && classes.contains("aside")) {
      content = `<div class="aside-preview">${$t.html()}</div>`;
    } else if (["P", "LI"].includes(tag)) {
      content = `<div>${$t.html()}</div>`;
    } else if (tag === "FIGURE" && classes.contains("html")) {
      content = widgetPreview($t[0]);
    } else if (tag === "FIGURE") {
      clone = copyOf($t);
      stripHandrail(clone);
      clone.find("[data-menu-label]").removeAttr("data-menu-label data-menu-link data-menu-code data-menu-static-toggle tabindex");
      if (classes.contains("video") && $t[0].getAttribute("data-static")) {
        clone.find("video").replaceWith(videoStill($t[0]));
      }
      content = `<div>${clone.html()}</div>`;
    } else if (tag === "SPAN" && classes.contains("math")) {
      content = `<div>${$t.html()}</div>`;
    } else if (tag === "SPAN") {
      content = `<div>${$t.parent().html()}</div>`;
    } else if (tag === "DT") {
      content = $t.next().html() || "";
    } else if (tag === "TABLE") {
      content = `<div class="table-scroll">${$t[0].outerHTML}</div>`;
    } else if (tag === "SECTION") {
      clone = copyOf($t);
      clone.children().slice(2).remove();
      stripHandrail(clone);
      clone.find(".hr-labeled").removeClass("hr-labeled");
      content = clone.html();
    } else if (tag === "A") {
      content = `<div>${$t.parent().html()}</div>`;
    } else if (tag === "DIV") {
      if (classes.contains("calc")) {
        content = calcPreview($t);
      } else if (classes.contains("step")) {
        clone = copyOf($t.find(".statement"));
        stripHandrail(clone);
        content = clone.html();
      } else if (classes.contains("proof")) {
        clone = copyOf($t);
        clone.children(".hr-content-zone").children(".hide").removeClass("hide");
        stripHandrail(clone);
        content = clone.html();
      } else if (["math", "algorithm"].some((c) => classes.contains(c))) {
        clone = copyOf($t);
        stripHandrail(clone);
        content = clone.html();
      } else if ([
        "paragraph",
        "mathblock",
        "theorem",
        "lemma",
        "corollary",
        "example",
        "exercise",
        "proposition",
        "problem",
        "porism",
        "remark",
        "definition",
        "bibitem"
      ].some((c) => classes.contains(c))) {
        clone = copyOf($t);
        stripHandrail(clone);
        content = clone.html();
        if (classes.contains("mathblock")) content = `<div class="mathblock">${content}</div>`;
      }
    }
    content = withWidgetStills(content);
    content = withVideoStills(content);
    content = withoutRawHtml(content);
    return { content: content || "", error: content ? null : "unsupported" };
  }
  function withWidgetStills(html) {
    if (!html || !html.includes("html")) return html;
    const t = document.createElement("template");
    t.innerHTML = html;
    const widgets = t.content.querySelectorAll("figure.html");
    if (!widgets.length) return html;
    for (const fig of widgets) fig.replaceWith(widgetStill(fig));
    return t.innerHTML;
  }
  function videoStill(fig) {
    const img = document.createElement("img");
    img.src = fig.getAttribute("data-static");
    img.alt = fig.getAttribute("data-alt") || "";
    return img;
  }
  function withVideoStills(html) {
    if (!html || !html.includes("<video")) return html;
    const t = document.createElement("template");
    t.innerHTML = html;
    const figs = t.content.querySelectorAll("figure.video");
    if (!figs.length) return html;
    for (const fig of figs) {
      for (const video of fig.querySelectorAll("video")) {
        if (fig.getAttribute("data-static")) video.replaceWith(videoStill(fig));
        else video.remove();
      }
    }
    return t.innerHTML;
  }
  function widgetStill(fig) {
    const still = document.createElement("div");
    const imgs = fig.querySelectorAll(".static-fallback img");
    if (imgs.length) {
      still.className = "widget-preview-still";
      for (const img of imgs) still.append(img.cloneNode());
    } else {
      still.className = "widget-preview-alt";
      still.textContent = fig.getAttribute("data-alt") || "";
    }
    return still;
  }
  function widgetPreview(fig) {
    const esc = (s) => String(s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");
    const capLabel = fig.querySelector(":scope > figcaption .label");
    const number = fig.getAttribute("data-number");
    const label2 = capLabel && capLabel.textContent.replace(/\s+/g, " ").trim().replace(/\.$/, "") || (number ? `Figure ${number}` : "Figure");
    let body = "";
    const imgs = fig.querySelectorAll(".static-fallback img");
    if (imgs.length) {
      body = '<div class="widget-preview-still">';
      for (const img of imgs) {
        const cls = img.className ? ` class="${esc(img.className)}"` : "";
        body += `<img${cls} src="${esc(img.getAttribute("src") || "")}" alt="${esc(img.alt)}">`;
      }
      body += "</div>";
    } else if (fig.getAttribute("data-alt")) {
      body = `<p class="widget-preview-alt">${esc(fig.getAttribute("data-alt"))}</p>`;
    }
    const cap = fig.querySelector(":scope > figcaption");
    if (cap) {
      const c = copyOf($(cap));
      stripHandrail(c);
      c.find(".label").first().remove();
      c.find("[data-menu-label]").removeAttr(
        "data-menu-label data-menu-link data-menu-code data-menu-static-toggle tabindex"
      );
      const text = c.text().trim();
      if (text) body += `<div class="widget-preview-caption">${c.html()}</div>`;
    }
    return `<div class="widget-preview"><p class="widget-preview-label">${esc(label2)}</p>` + body + '<p class="widget-preview-note">Interactive in the manuscript.</p></div>';
  }
  function pinBar(href) {
    if (!document.querySelector(".proof-rail")) return "";
    if (!pinBlockOf(targetOf(href))) return "";
    const h = (href || "").replaceAll('"', "&quot;");
    const on = isPinned(href);
    const label2 = on ? PINNED_LABEL : PIN_LABEL;
    return `<div class="ref-pin-bar"><button type="button" class="ref-pin" data-pin-target="${h}" aria-label="${label2}" data-tip="${label2}" aria-pressed="${on}"${on ? " data-pinned" : ""}>` + (on ? PIN_FILLED_ICON : PIN_ICON) + "</button></div>";
  }
  function paintPins(root2 = document) {
    for (const btn of root2.querySelectorAll(".ref-pin")) {
      const on = isPinned(btn.dataset.pinTarget);
      const label2 = on ? PINNED_LABEL : PIN_LABEL;
      btn.toggleAttribute("data-pinned", on);
      btn.setAttribute("aria-pressed", String(on));
      btn.setAttribute("aria-label", label2);
      btn.dataset.tip = label2;
      btn.innerHTML = on ? PIN_FILLED_ICON : PIN_ICON;
    }
  }
  var UNPIN_BUTTON = '<button type="button" class="pin-unpin" aria-label="Unpin" data-tip="Unpin"><svg aria-hidden="true"><use href="#hr-icon-unpin" width="100%" height="100%"/></svg></button>';
  function goToButton(label2) {
    const text = `Go to ${label2}`.replaceAll("&", "&amp;").replaceAll('"', "&quot;");
    return `<button type="button" class="pin-goto" aria-label="${text}" data-tip="${text}"><svg aria-hidden="true"><use href="#hr-icon-goto" width="100%" height="100%"/></svg></button>`;
  }
  function goToLabel(block) {
    if (block.matches(".note")) return "Footnote";
    if (block.matches(".bibitem")) return "Reference";
    const hr = handrailOf(block);
    const menuLabel = hr && hr.dataset.menuLabel || "";
    if (block.matches("figure:not(.as-paragraph), .table-wrapper")) {
      const capLabel = block.querySelector(":scope > figcaption .label");
      const text = capLabel && capLabel.textContent.replace(/\s+/g, " ").trim().replace(/\.$/, "");
      if (text) return text;
      const kind2 = menuLabel || (block.matches(".video") ? "Video" : "Figure");
      const number = block.getAttribute("data-number");
      return number ? `${kind2} ${number}` : kind2;
    }
    if (menuLabel) return menuLabel;
    const kind = block.classList[0] || "block";
    return kind.charAt(0).toUpperCase() + kind.slice(1);
  }
  function goTo(href) {
    const target = targetOf(href);
    if (!target) return;
    if (decodeURIComponent(location.hash) === decodeURIComponent(href)) {
      target.scrollIntoView({ block: "start" });
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    } else {
      location.hash = href;
    }
  }
  function targetOf(href) {
    const id = decodeURIComponent((href || "").replace(/^#/, ""));
    return id ? document.getElementById(id) : null;
  }
  function handrailOf(block) {
    if (block.matches(".hr")) return block;
    return block.querySelector(":scope > figcaption.hr") || block.querySelector(":scope > .hr");
  }
  function pinBlockOf(target) {
    if (!target) return null;
    const block = target.matches("table") ? target.closest(".table-wrapper") : target;
    const hr = block && handrailOf(block);
    return hr && hr.querySelector(":scope > .hr-info-zone") ? block : null;
  }
  function pinCopy(href) {
    const block = pinBlockOf(targetOf(href));
    if (!block) return null;
    const copy = cloneWithoutRawHtml(block);
    if (copy.matches("section")) [...copy.children].slice(2).forEach((el) => el.remove());
    const hr = handrailOf(copy);
    const info = hr.querySelector(":scope > .hr-info-zone");
    for (const el of [copy, ...copy.querySelectorAll("[id], [data-nodeid]")]) {
      el.removeAttribute("id");
      el.removeAttribute("data-nodeid");
    }
    copy.querySelectorAll(".aside").forEach((e) => e.remove());
    for (const el of [copy, ...copy.querySelectorAll(".hr-menu-open")]) {
      el.classList.remove("hr-menu-open");
    }
    copy.classList.remove("hr-offset");
    hr.classList.add("pin-hr");
    info.insertAdjacentHTML("afterbegin", UNPIN_BUTTON + goToButton(goToLabel(block)));
    if (copy.matches("figure.html")) {
      const zone = copy.querySelector(":scope > .hr-content-zone") || copy.querySelector(":scope > .hr:not(figcaption) > .hr-content-zone");
      if (zone) zone.replaceChildren(widgetStill(block));
    }
    for (const fig of copy.querySelectorAll("figure.html")) fig.replaceWith(widgetStill(fig));
    copy.dataset.pinTarget = href;
    return copy;
  }
  function pinTarget(href, origin = document, { transient = false } = {}) {
    if (isPinned(href)) {
      document.dispatchEvent(
        new CustomEvent("rail:show", { detail: { view: "pinned", open: true } })
      );
      return true;
    }
    const node = pinCopy(href);
    if (!node) return false;
    pinned.unshift(href);
    origin.dispatchEvent(
      new CustomEvent("rail:pin", { bubbles: true, detail: { node, target: href, transient } })
    );
    paintPins();
    return true;
  }
  function unpinTarget(href) {
    const i = pinned.indexOf(href);
    if (i < 0) return;
    pinned.splice(i, 1);
    document.dispatchEvent(
      new CustomEvent("rail:unpin", { detail: { target: href, remaining: pinned.length } })
    );
    paintPins();
  }
  var pinDelegated = false;
  function setupPinDelegation() {
    if (pinDelegated) return;
    pinDelegated = true;
    document.addEventListener("click", (ev) => {
      if (!ev.target.closest) return;
      const go = ev.target.closest(".pin-goto");
      if (go) {
        const copy = go.closest("[data-pin-target]");
        if (copy) goTo(copy.dataset.pinTarget);
        return;
      }
      const unpin = ev.target.closest(".pin-unpin");
      if (unpin) {
        const copy = unpin.closest("[data-pin-target]");
        if (!copy) return;
        const pins = [...copy.parentElement.querySelectorAll(":scope > [data-pin-target]")];
        const i = pins.indexOf(copy);
        const next = pins[i + 1] || pins[i - 1];
        unpinTarget(copy.dataset.pinTarget);
        const to = next ? next.querySelector(".pin-unpin") : document.querySelector('.rail-strip-btn[data-view="pinned"]');
        if (to) to.focus();
        return;
      }
      const btn = ev.target.closest(".ref-pin");
      if (!btn) return;
      pinTarget(btn.dataset.pinTarget, btn);
      if (document.documentElement.classList.contains("rail-phone")) closePreviewOf(btn);
    });
  }
  function closePreviewOf(btn) {
    const tip = btn.closest(".tooltipster-base");
    if (!tip) return;
    for (const instance of $.tooltipster.instances()) {
      if (instance.elementTooltip() !== tip) continue;
      const hadFocus = tip.contains(document.activeElement);
      instance.close();
      if (hadFocus) instance.elementOrigin().focus({ preventScroll: true });
    }
  }
  var LINK_TRIGGERS = {
    trigger: "custom",
    triggerOpen: { mouseenter: true },
    triggerClose: { click: true, mouseleave: true, originClick: true, tap: true }
  };
  var PREVIEW_OPTIONS = {
    theme: ["tooltipster-shadow", "tooltipster-shadow-rsm"],
    delay: 200,
    minWidth: 100,
    maxWidth: 500,
    // Interactive so the reader can move into the preview to click its pin
    // button without it closing on the way.
    interactive: true,
    ...LINK_TRIGGERS,
    functionInit: function(instance, helper) {
      const rawHref = $(helper.origin).attr("href");
      const { content, error } = buildExcerpt(rawHref);
      if (error === "no-href") {
        console.warn("Target does not have an href attribute");
        return;
      }
      if (error === "no-label") {
        setTooltipContent(
          instance,
          '<span class="error">target node has no label</span>'
        );
        helper.origin.classList.add("error");
        return;
      }
      if (error === "unknown") return;
      if (!content) {
        setTooltipContent(instance, "");
        return;
      }
      const target = targetOf(rawHref);
      const src = target && target.getAttribute("data-source-start");
      setTooltipContent(instance, pinBar(rawHref) + content, src);
    },
    functionReady: excerptReady
  };
  function excerptReady(instance, helper) {
    let el = instance.elementTooltip ? instance.elementTooltip() : helper.tooltip;
    if (!el) return;
    if (el instanceof $) el = el[0];
    paintPins(el);
    typesetMath(el);
    setup5(el);
  }
  var tapBound = /* @__PURE__ */ new WeakSet();
  function tapToPreview(el) {
    if (tapBound.has(el)) return;
    tapBound.add(el);
    let touched = false;
    el.addEventListener("pointerdown", (ev) => {
      touched = ev.pointerType === "touch" || isTouch();
    });
    el.addEventListener("click", (ev) => {
      if (!touched) return;
      touched = false;
      if ($(el).tooltipster("status").open) return;
      $(el).tooltipster("open");
      if (!$(el).tooltipster("status").open) return;
      ev.preventDefault();
      closeOnEarlyTap(el);
    });
  }
  function closeOnEarlyTap(el) {
    let tapped = false;
    const onPointerUp = (ev) => {
      if (!el.contains(ev.target) && !ev.target.closest?.(".tooltipster-base")) tapped = true;
    };
    document.addEventListener("pointerup", onPointerUp, true);
    setTimeout(() => {
      document.removeEventListener("pointerup", onPointerUp, true);
      if (tapped) $(el).tooltipster("close");
    }, 0);
  }
  var tapOutsideSet = false;
  function closeOnTapOutside() {
    if (tapOutsideSet) return;
    tapOutsideSet = true;
    closesOnTapOutside((target) => {
      if (!document.querySelector(".tooltipster-base")) return null;
      const open = $.tooltipster.instances().filter((instance) => {
        const state = instance.status().state;
        if (state !== "appearing" && state !== "stable") return false;
        return !instance.elementOrigin().contains(target) && !instance.elementTooltip().contains(target);
      });
      if (!open.length) return null;
      return () => open.forEach((instance) => {
        if (!instance.status().destroyed) instance.close();
      });
    });
  }
  var pointingStopped = false;
  function stopPointingOnTouchPages() {
    if (pointingStopped) return;
    pointingStopped = true;
    $.tooltipster.on("start", (ev) => {
      if (isTouch() && ev.event && ev.event.type === "mouseenter") ev.stop();
    });
  }
  var holdBound = false;
  function holdWhileHighlighting() {
    if (holdBound || !$.tooltipster) return;
    holdBound = true;
    $.tooltipster.on("close", (event) => {
      if (holds(event.tooltip)) event.stop();
    });
  }
  var lookBound = false;
  function tooltipsCarryPaperLook() {
    if (lookBound || !$.tooltipster) return;
    lookBound = true;
    $.tooltipster.on("created", (event) => carryPaperLook(event.tooltip));
  }
  function lightWhileOpen(el) {
    $(el).tooltipster("instance").on("state", (ev) => {
      if (!isTouch()) return;
      if (ev.state === "appearing") lightPath(el, true);
      else if (ev.state === "disappearing") lightPath(el, false);
    });
  }
  var SIDES = ["top", "bottom", "right", "left"];
  function openBesideThePanel(el) {
    const instance = $(el).tooltipster("instance");
    instance.on("before", () => {
      instance.option("side", isPhone(el) ? SIDES : ["right", "bottom", "top"]);
    });
    instance.on("created", (ev) => {
      ev.tooltip.classList.toggle("rsm-tip-beside", !isPhone(el));
    });
  }
  function createTooltips() {
    setupPinDelegation();
    holdWhileHighlighting();
    tooltipsCarryPaperLook();
    stopPointingOnTouchPages();
    closeOnTapOutside();
    const $previewed = $(
      '.manuscriptwrapper a.reference:not(.external):not(.tooltipstered), .manuscriptwrapper a.note-marker[data-note-kind="note"]:not(.tooltipstered)'
    );
    $previewed.tooltipster(PREVIEW_OPTIONS);
    $previewed.each((_, el) => tapToPreview(el));
    $previewed.filter(".toc-node").each((_, el) => lightWhileOpen(el));
    $previewed.filter(".rail-doc-map a").each((_, el) => openBesideThePanel(el));
    const $proofLinks = $(".proof-rail a.rail-proof-link:not(.tooltipstered)");
    $proofLinks.tooltipster({
      ...PREVIEW_OPTIONS,
      side: "right"
    });
    $proofLinks.each((_, el) => tapToPreview(el));
    $(".manuscriptwrapper a.aside-phrase:not(.tooltipstered)").tooltipster({
      ...PREVIEW_OPTIONS,
      triggerOpen: { mouseenter: true },
      triggerClose: { click: true, mouseleave: true, originClick: true },
      functionBefore: (instance, helper) => previewWanted(helper.origin)
    });
    const $authorMarks = $(
      ".manuscriptwrapper .author-names sup:is([data-affiliation], [data-note]):not(.tooltipstered)"
    );
    $authorMarks.tooltipster({
      theme: ["tooltipster-shadow", "tooltipster-shadow-rsm"],
      delay: 200,
      minWidth: 100,
      maxWidth: 500,
      ...LINK_TRIGGERS,
      functionInit: function(instance, helper) {
        const tip = $("<div></div>");
        for (const key of ["affiliation", "note"]) {
          tip.append(authorDetail(helper.origin, key));
        }
        instance.content($('<div class="manuscriptwrapper"></div>').append(tip));
      }
    });
    $authorMarks.each((_, el) => tapToPreview(el));
    const $authorNames = $(
      ".manuscriptwrapper .author-name-text:is([data-affiliation], [data-note]):not(.tooltipstered)"
    );
    $authorNames.tooltipster({
      ...PREVIEW_OPTIONS,
      interactive: false,
      functionInit: function(instance, helper) {
        const tip = $('<div class="author-tip"></div>');
        for (const key of ["affiliation", "note"]) {
          const detail = authorDetail(helper.origin, key);
          if (detail) tip.append($("<p></p>").append(detail));
        }
        instance.content($('<div class="manuscriptwrapper"></div>').append(tip));
      },
      functionReady: void 0
    });
    $authorNames.each((_, el) => tapToPreview(el));
    const $nodes = $(".proof-rail a.toc-node:not(.reference):not(.tooltipstered)");
    $nodes.tooltipster({
      theme: ["tooltipster-shadow", "tooltipster-shadow-rsm"],
      delay: 200,
      maxWidth: 360,
      side: "bottom",
      ...LINK_TRIGGERS,
      functionInit: function(instance, helper) {
        const rawHref = $(helper.origin).attr("href");
        const { content } = buildExcerpt(rawHref);
        if (content) {
          setTooltipContent(instance, content);
        } else {
          setTooltipContent(
            instance,
            `<div class="rail-tip">${$(helper.origin).attr("data-tooltip") || ""}</div>`
          );
        }
      },
      functionReady: excerptReady
    });
    $nodes.each((_, el) => {
      tapToPreview(el);
      lightWhileOpen(el);
    });
    $('#hr-menu-singleton [data-role="deplens-up"]:not(.tooltipstered), #hr-menu-singleton [data-role="deplens-down"]:not(.tooltipstered)').tooltipster({
      theme: ["tooltipster-shadow", "tooltipster-shadow-rsm"],
      delay: 200,
      minWidth: 100,
      maxWidth: 280,
      side: ["right", "bottom", "top"],
      trigger: "custom",
      triggerOpen: { mouseenter: true, touchstart: true },
      triggerClose: { click: true, mouseleave: true, originClick: true, touchleave: true },
      functionBefore: function(instance, helper) {
        const text = $(helper.origin).attr("data-tooltip");
        if (!text) return false;
        instance.content($(`<div class="rail-tip">${text}</div>`));
      }
    });
  }
  function calcPreview($calc) {
    const clone = copyOf($calc);
    clone.children(".hr-content-zone").children(".step").each((_, row2) => {
      $(row2).children(".hr-content-zone").children(":not(.statement)").remove();
      row2.classList.remove("hr-collapsed");
    });
    clone.find(".hr-collapse-zone, .hr-menu-zone, .hr-border-zone, .hr-spacer-zone").remove();
    clone.find(".hr-collapse").remove();
    clone.find(".hr-info-zone").not(clone.find(".step").children(".hr-info-zone")).remove();
    clone.find("[data-menu-label], [tabindex]").addBack().removeAttr(
      "data-menu-label data-menu-link data-menu-code data-menu-collapse data-menu-collapse-all data-menu-static-toggle data-start-collapsed tabindex"
    );
    return `<div class="calc-preview">${clone[0].outerHTML}</div>`;
  }
  function authorDetail(origin, key) {
    const value = origin.getAttribute(`data-${key}`);
    if (!value) return null;
    const source = $(origin).closest(".author-block").find(`.author-details [data-${key}]`).filter((_, el) => el.getAttribute(`data-${key}`) === value).first();
    if (!source.length) return null;
    const nodes = source.clone().contents();
    const first = nodes.first();
    return first.is("sup") ? nodes.slice(1) : nodes;
  }
  function stripHandrail(hr) {
    hr.find(".hr-collapse-zone").remove();
    hr.find(".hr-menu-zone").remove();
    hr.find(".hr-border-zone").remove();
    hr.find(".hr-spacer-zone").remove();
    hr.find(".hr-info-zone").remove();
  }
  function setTooltipContent(tt, content, src = null) {
    const $content = $(`<div class="manuscriptwrapper">${content}</div>`);
    if (src) $content.attr("data-source-start", src);
    $content.find("[id]").removeAttr("id");
    $content.find(".aside").remove();
    $content.find("[data-nodeid]").removeAttr("data-nodeid");
    tt.content($content);
  }

  // rsm/static/authors.js
  var BLOCK = ".author-block";
  function isBook() {
    return document.documentElement.getAttribute("data-theme") === "book";
  }
  function hasTwoStates(block) {
    return !!block.querySelector(".author-hidden-names, .author-details");
  }
  function setup7(root2) {
    const book = isBook();
    for (const block of (root2 || document).querySelectorAll(BLOCK)) {
      if (book) {
        const details = block.querySelector(".author-details");
        const names = block.querySelector(".author-names");
        if (details && names) addMarginItem(names, details);
        continue;
      }
      if (block.hasAttribute("data-authors") || !hasTwoStates(block)) continue;
      setOpen(block, false);
    }
    setupClicks();
  }
  function handrailOf2(block) {
    return block.querySelector(":scope > .hr");
  }
  function authorBlockOf(hr) {
    const block = hr.parentElement;
    return block && block.matches(`${BLOCK}[data-authors]`) ? block : null;
  }
  function isOpen(block) {
    return block.getAttribute("data-authors") === "open";
  }
  function setOpen(block, open) {
    block.setAttribute("data-authors", open ? "open" : "closed");
    const hr = handrailOf2(block);
    if (hr) {
      hr.classList.toggle("hr-collapsed", !open);
      setFoldIcon(hr, !open);
    }
  }
  function toggle2(block) {
    const hr = handrailOf2(block);
    const open = !isOpen(block);
    if (hr) (open ? openHandrail : closeHandrail)(hr);
    else setOpen(block, open);
  }
  var clicksAttached = false;
  function setupClicks() {
    if (clicksAttached) return;
    clicksAttached = true;
    document.addEventListener("click", (ev) => {
      const control = ev.target.closest(
        `${BLOCK} .author-more-button, ${BLOCK} .author-summary`
      );
      if (!control) return;
      const block = control.closest(`${BLOCK}[data-authors]`);
      if (block) toggle2(block);
    });
  }

  // rsm/static/handrails.js
  var PINNABLE = [
    "paragraph",
    "mathblock",
    "theorem",
    "lemma",
    "corollary",
    "example",
    "exercise",
    "proposition",
    "problem",
    "porism",
    "remark",
    "definition",
    "proof"
  ];
  function pinnableOf(hr) {
    if (hr.id && PINNABLE.some((c) => hr.classList.contains(c))) return hr;
    if (hr.id && hr.matches(".figure.as-paragraph")) return hr;
    if (hr.matches("figcaption")) {
      return hr.closest("figure[id]") || hr.parentElement.querySelector(":scope > .table-scroll > table[id]");
    }
    return null;
  }
  function pinHrefOf(hr) {
    const block = pinnableOf(hr);
    if (block) return "#" + block.id;
    const owner = hr.id ? hr : hr.parentElement;
    const href = owner && owner.id ? "#" + owner.id : null;
    return href && isPinned(href) ? href : null;
  }
  var singletonMenu = null;
  var activeHr = null;
  var lit = null;
  function setLit(el) {
    if (lit === el) return;
    if (lit) lit.classList.remove("active");
    lit = el;
    if (lit) lit.classList.add("active");
  }
  var TAP_TARGETS = [
    "a[href]",
    "button",
    "input",
    "select",
    "textarea",
    "label",
    "summary",
    "[role='button']",
    "[contenteditable]",
    "video",
    "audio",
    "iframe",
    ".rawhtml",
    ".aside",
    ".author-name",
    ".author-names sup"
  ].join(", ");
  var FOLD_LABEL = ".hr-collapsed > .hr-content-zone[data-fold-label], .hr-collapsed > .hr-content-zone > .hr-label[data-fold-label]";
  function isBlock2(el) {
    return el.matches('.manuscript .hr[tabindex="0"]');
  }
  function hasCaptionRail(el) {
    return el.matches(".manuscript figure, .manuscript .table-wrapper") && !!el.querySelector(":scope > figcaption.hr");
  }
  function blockAt(el) {
    for (let n = el; n; n = n.parentElement) {
      if (isBlock2(n) || hasCaptionRail(n)) return n;
    }
    return null;
  }
  function dotsAt(ev) {
    const dots = ev.target.closest ? ev.target.closest(".hr-border-dots") : null;
    if (!dots || !isTouch()) return dots;
    const { clientX: x, clientY: y } = ev;
    const drawn = document.elementsFromPoint(x, y).find((el) => {
      if (!el.matches(".hr-border-dots")) return false;
      const box = el.getBoundingClientRect();
      return x >= box.left && x <= box.right && y >= box.top && y <= box.bottom;
    });
    return drawn || dots;
  }
  function outsideMenu(ev) {
    if (!ev.target.closest) return true;
    if (ev.target.closest("#hr-menu-singleton")) return false;
    const dots = dotsAt(ev);
    const hr = dots && dots.closest(".hr");
    return !(hr && dotsGroup(hr).includes(activeHr));
  }
  var pressHadSelection = false;
  function onTap(ev) {
    const target = ev.target;
    if (!target.closest) return;
    if (!target.closest(".manuscript")) return;
    if (wasLongPress(ev)) return;
    const selecting = pressHadSelection || !window.getSelection().isCollapsed;
    pressHadSelection = false;
    if (selecting) return;
    if (target.closest(TAP_TARGETS)) return;
    if (target.closest("mark.rsm-hl, .mathblock[data-hl-id]")) return;
    if (target.matches(FOLD_LABEL)) {
      openHandrail(target.closest(".hr"));
      return;
    }
    const block = blockAt(target);
    setLit(block === lit ? null : block);
  }
  function highlightTarget(el) {
    if (!isTouch()) return;
    const block = el.matches("table") ? el.closest(".table-wrapper") : el;
    setLit(block && (isBlock2(block) || hasCaptionRail(block)) ? block : null);
  }
  function hasDots(el) {
    return el.classList.contains("hr") && !el.matches(".calc .step, .calc .step *") && !!el.querySelector(":scope > .hr-border-zone > .hr-border-dots");
  }
  function firstBlockIn(hr) {
    let el = hr.querySelector(":scope > .hr-content-zone");
    while (el) {
      let next = null;
      for (const node of el.childNodes) {
        if (node.nodeType === Node.TEXT_NODE && node.textContent.trim()) return null;
        if (node.nodeType === Node.ELEMENT_NODE) {
          next = node;
          break;
        }
      }
      if (!next) return null;
      if (hasDots(next)) return next;
      el = next.classList.contains("hr") ? next.querySelector(":scope > .hr-content-zone") : next;
    }
    return null;
  }
  function outerSharer(hr) {
    for (let el = hr.parentElement; el; el = el.parentElement) {
      if (el.classList.contains("hr") && hasDots(el)) return firstBlockIn(el) === hr ? el : null;
    }
    return null;
  }
  function dotsGroup(hr) {
    if (hr.closest(".rail-pinned") || !hasDots(hr)) return [hr];
    let top = hr;
    for (let up = outerSharer(top); up; up = outerSharer(top)) top = up;
    const group = [top];
    for (let b = firstBlockIn(top); b; b = firstBlockIn(b)) group.push(b);
    return group;
  }
  function blockAround(hr) {
    for (let el = hr.parentElement; el; el = el.parentElement) {
      if (el.matches(".hr[data-menu-label]")) return el;
      if (el.matches("section, .abstract") && !el.matches("section.level-1")) {
        const h = el.querySelector(":scope > .heading.hr[data-menu-label]");
        if (h && h !== hr) return h;
      }
    }
    return null;
  }
  function treeOf(hr) {
    const group = dotsGroup(hr).filter((b) => b.getAttribute("data-menu-label"));
    if (!group.length) return { blocks: [], first: 0 };
    const around = [];
    for (let b = blockAround(group[0]); b; b = blockAround(b)) around.unshift(b);
    return { blocks: [...around, ...group], first: around.length };
  }
  var TREE_DELAY = 300;
  var DOUBLE_CLICK = 400;
  var tree = { blocks: [], first: 0 };
  var treeOpen = false;
  var treeOpenedAt = -Infinity;
  var pickedAt = -Infinity;
  var restTimer = null;
  var treeCloseTimer = null;
  var leaveTimer = null;
  var noRest = false;
  var awaitEnter = false;
  var byKeys = false;
  var delegationAttached = false;
  function setup8() {
    if (delegationAttached) return;
    delegationAttached = true;
    document.addEventListener("click", function(ev) {
      const dots = dotsAt(ev);
      if (dots && dots.closest(".hr")) {
        const group = dotsGroup(dots.closest(".hr"));
        if (group.includes(activeHr)) {
          hideMenu();
        } else {
          singletonMenu = document.getElementById("hr-menu-singleton");
          showMenuFor(group[0]);
        }
        return;
      }
      if (ev.target.closest("#hr-menu-singleton")) {
        const keys = byKeys;
        if (ev.target.closest(".hr-menu-label.hr-menu-trigger")) {
          clickHeading();
          return;
        }
        if (ev.target.closest(".hr-menu-tree")) {
          const row2 = ev.target.closest(".hr-menu-tree-row");
          if (row2 && !row2.classList.contains("disabled") && !soonAfterPick()) {
            pick(tree.blocks[Number(row2.dataset.index)], keys);
          }
          return;
        }
        if (soonAfterPick()) return;
      }
      const menuItem = ev.target.closest("[data-role]");
      if (menuItem && menuItem.closest("#hr-menu-singleton")) {
        const role2 = menuItem.getAttribute("data-role");
        if (menuItem.classList.contains("disabled")) return;
        if (!activeHr) return;
        if (role2 === "link") copyLink(activeHr);
        else if (role2 === "code") showSource(activeHr);
        else if (role2 === "collapse") {
          toggleHandrail(activeHr);
          refreshCollapseLabels(activeHr);
        } else if (role2 === "collapse-all") {
          const withinSubproof = activeHr.classList.contains("step");
          collapseAll(activeHr, withinSubproof);
          refreshCollapseLabels(activeHr);
        } else if (role2 === "static-toggle") toggleStaticView(activeHr, menuItem);
        else if (role2 === "toc-view") toggleTocView(activeHr, menuItem);
        else if (role2 === "reorder") toggleReorder(activeHr);
        else if (role2 === "focus") triggerFocus(activeHr);
        else if (role2 === "deplens-up") triggerDeplens(activeHr, "up");
        else if (role2 === "deplens-down") triggerDeplens(activeHr, "down");
        else if (role2 === "pin") pinBlock(activeHr);
        if (isTouch() && activeHr) hideMenu();
        return;
      }
      if (ev.target.closest("#hr-menu-singleton")) return;
      const collapseBtn = ev.target.closest(".hr-collapse");
      if (collapseBtn && collapseBtn.closest(".hr-collapse-zone")) {
        toggleHandrail(ev.target);
        return;
      }
      if (isTouch()) onTap(ev);
    });
    closesOnTapOutside((target, press) => activeHr && outsideMenu(press) ? hideMenu : null);
    window.addEventListener("pointerdown", function() {
      pressHadSelection = !window.getSelection().isCollapsed;
    }, true);
    document.addEventListener("focusin", function(ev) {
      if (!isTouch() || !lastInputWasKey()) return;
      if (ev.target.matches && isBlock2(ev.target)) setLit(ev.target);
    });
    new MutationObserver(() => {
      if (!isTouch()) setLit(null);
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    document.addEventListener("keydown", function(ev) {
      if (ev.key !== "Enter" && ev.key !== " " && ev.key !== "Spacebar") return;
      const hr = ev.target;
      if (!hr || !hr.classList || !hr.classList.contains("hr")) return;
      if (!hr.classList.contains("hr-collapsed")) return;
      ev.preventDefault();
      openHandrail(hr);
    });
    document.addEventListener("mousedown", function(ev) {
      if (!ev.target.closest) return;
      if (ev.target.closest(".hr-collapse-zone") || ev.target.closest(".hr-border-zone") || ev.target.closest("#hr-menu-singleton")) {
        ev.preventDefault();
        return;
      }
      const zone = ev.target.closest(
        ".as-paragraph > .hr-content-zone, mark.rsm-hl, .mathblock[data-hl-id]"
      );
      if (!zone) return;
      const blocks = [];
      for (let el = zone.closest(".hr[tabindex]"); el; el = el.parentElement.closest(".hr[tabindex]")) {
        blocks.push([el, el.getAttribute("tabindex")]);
        el.removeAttribute("tabindex");
      }
      setTimeout(() => blocks.forEach(([el, tabindex]) => el.setAttribute("tabindex", tabindex)), 0);
    });
    document.addEventListener("mouseout", function(ev) {
      const menu = ev.target.closest && ev.target.closest("#hr-menu-singleton .hr-menu");
      if (!menu) return;
      if (ev.relatedTarget && menu.contains(ev.relatedTarget)) return;
      if (isTouch()) return;
      if (awaitEnter) return;
      if (treeOpen) {
        clearTimeout(leaveTimer);
        leaveTimer = setTimeout(hideMenu, TREE_DELAY);
        return;
      }
      hideMenu();
    }, true);
    document.addEventListener("mouseover", function(ev) {
      if (!activeHr || !ev.target.closest) return;
      const inMenu = ev.target.closest("#hr-menu-singleton .hr-menu");
      if (!inMenu) return;
      clearTimeout(leaveTimer);
      awaitEnter = false;
      const head = ev.target.closest(".hr-menu-label.hr-menu-trigger");
      if (head) {
        clearTimeout(treeCloseTimer);
        if (!treeOpen && !noRest && !restTimer) {
          restTimer = setTimeout(() => {
            restTimer = null;
            openTree();
          }, TREE_DELAY);
        }
        return;
      }
      clearTimeout(restTimer);
      restTimer = null;
      noRest = false;
      if (ev.target.closest(".hr-menu-tree")) {
        clearTimeout(treeCloseTimer);
      } else if (treeOpen && ev.target.closest(".hr-menu > .hr-menu-item")) {
        clearTimeout(treeCloseTimer);
        treeCloseTimer = setTimeout(closeTree, TREE_DELAY);
      }
    });
    document.addEventListener("pointerdown", function(ev) {
      if (isTouch()) return;
      if (!activeHr || !awaitEnter || !ev.target.closest) return;
      if (ev.target.closest("#hr-menu-singleton, .hr-border-dots")) return;
      if (soonAfterPick()) return;
      hideMenu();
    }, true);
  }
  function showMenuFor(hr) {
    if (!singletonMenu) return;
    if (hr.closest(".rail-pinned")) return;
    if (activeHr) hideMenu();
    activeHr = hr;
    hr.classList.add("hr-menu-open");
    configureMenu(hr);
    const zone = hr.querySelector(":scope > .hr-menu-zone");
    if (zone) {
      zone.appendChild(singletonMenu);
      singletonMenu.hidden = false;
      placeMenu();
      portalMenuToBody();
    }
  }
  function configureMenu(hr) {
    const label2 = hr.getAttribute("data-menu-label") || "";
    let collapse = hr.getAttribute("data-menu-collapse");
    const collapseAll2 = hr.getAttribute("data-menu-collapse-all");
    if (isTouch() && (!collapse || collapse === "disabled") && hr.querySelector(":scope > .hr-collapse-zone .hr-collapse")) {
      collapse = "enabled";
      hr.setAttribute("data-menu-collapse", collapse);
    }
    const link = hr.getAttribute("data-menu-link");
    const code = hr.getAttribute("data-menu-code");
    const labelEl = singletonMenu.querySelector('[data-role="label"]');
    const labelSep = singletonMenu.querySelector('[data-role="label-sep"]');
    if (labelEl) {
      labelEl.textContent = label2;
      labelEl.closest(".hr-menu-label").hidden = !label2;
    }
    if (labelSep) labelSep.hidden = !label2;
    configureItem(singletonMenu.querySelector('[data-role="collapse"]'), collapse);
    configureItem(singletonMenu.querySelector('[data-role="collapse-all"]'), collapseAll2);
    refreshCollapseLabels(hr);
    const collapseSep = singletonMenu.querySelector('[data-role="collapse-sep"]');
    if (collapseSep) {
      const anyCollapse = collapse || collapseAll2;
      collapseSep.hidden = !anyCollapse;
    }
    const pinHref = document.querySelector(".proof-rail .rail-pinned") ? pinHrefOf(hr) : null;
    const pinEl = singletonMenu.querySelector('[data-role="pin"]');
    configureItem(pinEl, pinHref ? "true" : null);
    if (pinEl && pinHref) {
      const on = isPinned(pinHref);
      const textEl = pinEl.querySelector(".hr-menu-item-text");
      if (textEl) textEl.textContent = on ? "Unpin" : "Pin";
      const useEl = pinEl.querySelector("svg use");
      if (useEl) useEl.setAttribute("href", on ? "#hr-icon-unpin" : "#hr-icon-pin");
    }
    configureItem(singletonMenu.querySelector('[data-role="link"]'), link);
    const codeEl = singletonMenu.querySelector('[data-role="code"]');
    if (code && code !== "disabled" && !hrHasSource(hr)) {
      configureItem(codeEl, "disabled");
      setDisabledHint(codeEl, "disabled", "no source available");
    } else {
      configureItem(codeEl, code);
      setDisabledHint(codeEl, null, "no source available");
    }
    const staticToggle = hr.getAttribute("data-menu-static-toggle");
    const staticToggleEl = singletonMenu.querySelector('[data-role="static-toggle"]');
    const staticSep = singletonMenu.querySelector('[data-role="static-sep"]');
    configureItem(staticToggleEl, staticToggle);
    if (staticSep) staticSep.hidden = !staticToggle;
    if (staticToggleEl && staticToggle && staticToggle !== "disabled") {
      const figure = hr.closest("figure") || hr.closest("figcaption")?.parentElement;
      const isShowingStatic = figure && figure.classList.contains("showing-static");
      const textEl = staticToggleEl.querySelector(".hr-menu-item-text");
      if (textEl) textEl.textContent = isShowingStatic ? "Interactive" : "Static";
      const useEl = staticToggleEl.querySelector("svg use");
      if (useEl) useEl.setAttribute("href", isShowingStatic ? "#hr-icon-play" : "#hr-icon-image");
    }
    const tocView = hr.getAttribute("data-menu-toc-view");
    const tocViewEl = singletonMenu.querySelector('[data-role="toc-view"]');
    const tocViewSep = singletonMenu.querySelector('[data-role="toc-view-sep"]');
    configureItem(tocViewEl, tocView);
    if (tocViewSep) tocViewSep.hidden = !tocView;
    if (tocViewEl && tocView && tocView !== "disabled") {
      const toc = hr.closest(".toc");
      const isTree = toc && toc.classList.contains("tree");
      const textEl = tocViewEl.querySelector(".hr-menu-item-text");
      if (textEl) textEl.textContent = isTree ? "View as list" : "View as tree";
    }
    const id = hr.dataset.nodeid;
    const isProof = hr.classList.contains("proof") && !!id && !!document.querySelector(`.proof-rail-item[data-proof="${id}"]`);
    const touch = isTouch();
    const reorder = isProof ? touch ? "disabled" : "true" : null;
    const reorderEl = singletonMenu.querySelector('[data-role="reorder"]');
    const reorderSep = singletonMenu.querySelector('[data-role="reorder-sep"]');
    configureItem(reorderEl, reorder);
    if (reorderSep) reorderSep.hidden = !reorder;
    if (reorderEl && reorder) {
      const textEl = reorderEl.querySelector(".hr-menu-item-text");
      if (touch) {
        reorderEl.setAttribute("aria-disabled", "true");
        reorderEl.removeAttribute("aria-pressed");
        if (textEl) textEl.textContent = "Reorder (desktop only)";
      } else {
        const on = hr.classList.contains("reorder-active");
        reorderEl.removeAttribute("aria-disabled");
        reorderEl.setAttribute("aria-pressed", on ? "true" : "false");
        if (textEl) textEl.textContent = on ? "Done" : "Reorder";
      }
    }
    const isStep = hr.classList.contains("step") && !hr.closest(".calc");
    const hasRail = !!document.querySelector(".proof-rail");
    const focusOn = document.documentElement.getAttribute("data-focus-mode") === "on";
    const focus = isStep && hasRail && focusOn ? "true" : null;
    const focusEl = singletonMenu.querySelector('[data-role="focus"]');
    const focusSep = singletonMenu.querySelector('[data-role="focus-sep"]');
    configureItem(focusEl, focus);
    if (focusSep) focusSep.hidden = !focus;
    const isResult = !!hr.id && (hr.classList.contains("theorem") || hr.classList.contains("lemma") || hr.classList.contains("corollary") || hr.classList.contains("proposition")) && !hr.classList.contains("definition");
    let lensUp = null;
    let lensDown = null;
    if ((isStep || isResult) && document.querySelector(".proof-rail")) {
      const sizes = lensConeSizes(hr);
      lensUp = sizes.up > 0 ? "true" : "disabled";
      lensDown = sizes.down > 0 ? "true" : "disabled";
    }
    const lensUpEl = singletonMenu.querySelector('[data-role="deplens-up"]');
    const lensDownEl = singletonMenu.querySelector('[data-role="deplens-down"]');
    const lensSep = singletonMenu.querySelector('[data-role="deplens-sep"]');
    configureItem(lensUpEl, lensUp);
    configureItem(lensDownEl, lensDown);
    setDisabledHint(
      lensUpEl,
      lensUp,
      isStep ? "This step depends on nothing earlier in the proof." : "This result depends on no other result."
    );
    setDisabledHint(
      lensDownEl,
      lensDown,
      isStep ? "Nothing else in the proof uses this step." : "No other result uses this one."
    );
    if (lensSep) lensSep.hidden = !(lensUp || lensDown);
    configureHeading(hr, label2);
  }
  function configureHeading(hr, label2) {
    const head = singletonMenu.querySelector(".hr-menu-label");
    const names = singletonMenu.querySelector(".hr-menu-label-names");
    const box = singletonMenu.querySelector('[data-role="tree"]');
    if (!head || !names || !box) return;
    closeTree();
    names.querySelectorAll(".hr-menu-name").forEach((n) => n.remove());
    tree = label2 ? treeOf(hr) : { blocks: [], first: 0 };
    const trigger = tree.blocks.length > 1;
    head.classList.toggle("hr-menu-trigger", trigger);
    if (trigger) {
      head.setAttribute("role", "button");
      head.setAttribute("aria-haspopup", "true");
      head.setAttribute("aria-expanded", "false");
    } else {
      ["role", "aria-haspopup", "aria-expanded"].forEach((a) => head.removeAttribute(a));
      tree = { blocks: [], first: 0 };
    }
    for (const b of tree.blocks.slice(tree.first)) {
      if (b === hr) continue;
      const name = document.createElement("span");
      name.className = "hr-menu-item-text hr-menu-name";
      name.setAttribute("aria-hidden", "true");
      name.textContent = b.getAttribute("data-menu-label");
      names.append(name);
    }
  }
  function treeRow(block, index) {
    const row2 = document.createElement("div");
    row2.className = "hr-menu-item hr-menu-tree-row";
    row2.dataset.index = index;
    row2.dataset.level = index;
    const text = document.createElement("span");
    text.className = "hr-menu-item-text";
    text.textContent = block.getAttribute("data-menu-label");
    row2.append(text);
    if (index < tree.first) {
      row2.classList.add("disabled");
      row2.setAttribute("aria-disabled", "true");
    } else if (block === activeHr) {
      row2.classList.add("current");
      row2.setAttribute("aria-current", "true");
    }
    return row2;
  }
  function openTree() {
    if (!singletonMenu || !activeHr || treeOpen || !tree.blocks.length) return;
    const box = singletonMenu.querySelector('[data-role="tree"]');
    const head = singletonMenu.querySelector(".hr-menu-label");
    const rows = tree.blocks.map(treeRow);
    if (tree.first > 0) {
      const line = document.createElement("div");
      line.className = "hr-menu-separator";
      rows.splice(tree.first, 0, line);
    }
    box.replaceChildren(...rows);
    box.classList.remove("hr-menu-tree-left", "hr-menu-tree-up", "hr-menu-tree-narrow");
    box.hidden = false;
    treeOpen = true;
    treeOpenedAt = performance.now();
    head.setAttribute("aria-expanded", "true");
    placeTree(box);
  }
  function placeTree(box) {
    const menu = menuPopup().getBoundingClientRect();
    const width = box.getBoundingClientRect().width;
    const right = document.documentElement.clientWidth - menu.right;
    const left = menu.left;
    box.classList.toggle("hr-menu-tree-left", width > right && left > right);
    box.classList.toggle("hr-menu-tree-narrow", width > Math.max(left, right));
    box.classList.toggle("hr-menu-tree-up", box.getBoundingClientRect().bottom > window.innerHeight);
  }
  function closeTree() {
    clearTimeout(treeCloseTimer);
    clearTimeout(restTimer);
    restTimer = null;
    if (!treeOpen || !singletonMenu) return;
    treeOpen = false;
    const box = singletonMenu.querySelector('[data-role="tree"]');
    const head = singletonMenu.querySelector(".hr-menu-label");
    const rowActive = box.querySelector(".active");
    box.hidden = true;
    box.replaceChildren();
    head.setAttribute("aria-expanded", "false");
    if (rowActive) head.classList.add("active");
  }
  function treeIsOpen() {
    return treeOpen;
  }
  function clickHeading() {
    if (!treeOpen) {
      openTree();
      return;
    }
    if (performance.now() - treeOpenedAt < DOUBLE_CLICK) return;
    closeTree();
    noRest = true;
  }
  function soonAfterPick() {
    return performance.now() - pickedAt < DOUBLE_CLICK;
  }
  function pick(block, fromKeys) {
    if (!block) return;
    pickedAt = performance.now();
    closeTree();
    singletonMenu.querySelectorAll(".active").forEach((el) => el.classList.remove("active"));
    if (block !== activeHr) {
      activeHr.classList.remove("hr-menu-open");
      activeHr = block;
      block.classList.add("hr-menu-open");
      configureMenu(block);
    }
    if (fromKeys) block.focus({ preventScroll: true });
    else awaitEnter = true;
  }
  function activateFromKeys(el) {
    byKeys = true;
    try {
      el.click();
    } finally {
      byKeys = false;
    }
  }
  function toggleReorder(hr) {
    const active = hr.classList.toggle("reorder-active");
    hideMenu();
    hr.dispatchEvent(
      new CustomEvent("reorder:toggle", { bubbles: true, detail: { active } })
    );
  }
  function pinBlock(hr) {
    const href = pinHrefOf(hr);
    if (!href) return;
    hideMenu();
    if (isPinned(href)) unpinTarget(href);
    else pinTarget(href, hr);
  }
  function triggerFocus(hr) {
    hideMenu();
    hr.dispatchEvent(new CustomEvent("focus:step", { bubbles: true }));
  }
  function triggerDeplens(hr, direction) {
    hideMenu();
    hr.dispatchEvent(
      new CustomEvent("deplens:show", { bubbles: true, detail: { direction } })
    );
  }
  function placeMenu() {
    const popup = menuPopup();
    if (!popup) return;
    popup.classList.remove("hr-menu-up");
    const bar2 = document.documentElement.classList.contains("rail-phone") ? document.querySelector(".rail-strip") : null;
    const barBox = bar2 && bar2.getBoundingClientRect();
    const floor2 = barBox && barBox.height ? barBox.top : window.innerHeight;
    if (popup.getBoundingClientRect().bottom <= floor2) return;
    popup.classList.add("hr-menu-up");
    if (popup.getBoundingClientRect().top < 0) popup.classList.remove("hr-menu-up");
  }
  function menuPopup() {
    return singletonMenu && singletonMenu.querySelector(".hr-menu");
  }
  function portalMenuToBody() {
    const popup = menuPopup();
    if (!popup) return;
    const rect = popup.getBoundingClientRect();
    carryPaperLook(singletonMenu);
    document.body.appendChild(singletonMenu);
    singletonMenu.classList.add("hr-menu-portaled");
    popup.style.position = "absolute";
    popup.style.left = `${rect.left + window.scrollX}px`;
    popup.style.top = `${rect.top + window.scrollY}px`;
  }
  function setDisabledHint(el, value, disabledText) {
    if (!el) return;
    if (value === "disabled") {
      el.setAttribute("data-tooltip", disabledText);
      el.setAttribute("aria-disabled", "true");
      const label2 = el.querySelector(".hr-menu-item-text");
      el.setAttribute(
        "aria-label",
        `${label2 ? label2.textContent.trim() + " " : ""}(unavailable: ${disabledText})`
      );
    } else {
      el.removeAttribute("data-tooltip");
      el.removeAttribute("aria-disabled");
      el.removeAttribute("aria-label");
    }
  }
  function configureItem(el, value) {
    if (!el) return;
    if (!value) {
      el.hidden = true;
      el.classList.remove("disabled");
      return;
    }
    el.hidden = false;
    if (value === "disabled") {
      el.classList.add("disabled");
    } else {
      el.classList.remove("disabled");
    }
  }
  function syncCollapseLabel(item, collapsed, opts) {
    if (!item) return;
    const [text, iconClass, href] = collapsed ? opts.expand : opts.collapse;
    const textEl = item.querySelector(".hr-menu-item-text");
    if (textEl) textEl.textContent = text;
    const icon = item.querySelector(".icon");
    if (icon) {
      icon.classList.remove(opts.collapse[1], opts.expand[1]);
      icon.classList.add(iconClass);
    }
    const use = item.querySelector("svg use");
    if (use) use.setAttribute("href", href);
  }
  function refreshCollapseLabels(hr) {
    if (!singletonMenu || !hr) return;
    const collapse = hr.getAttribute("data-menu-collapse");
    if (collapse && collapse !== "disabled") {
      syncCollapseLabel(
        singletonMenu.querySelector('[data-role="collapse"]'),
        isFolded(hr),
        {
          collapse: ["Collapse", "collapse", "#hr-icon-collapse"],
          expand: ["Expand", "expand", "#hr-icon-expand"]
        }
      );
    }
    const collapseAll2 = hr.getAttribute("data-menu-collapse-all");
    if (collapseAll2 && collapseAll2 !== "disabled") {
      syncCollapseLabel(
        singletonMenu.querySelector('[data-role="collapse-all"]'),
        allSubstepsCollapsed(hr),
        {
          collapse: ["Collapse all", "collapse-all", "#hr-icon-collapse-all"],
          expand: ["Expand all", "expand-all", "#hr-icon-expand-all"]
        }
      );
    }
  }
  function allSubstepsCollapsed(hr) {
    const withinSubproof = hr.classList.contains("step");
    const qry = withinSubproof ? ":scope > .hr-content-zone > .subproof > .hr-content-zone > .step:has(.subproof)" : ":scope > .hr-content-zone > .step:has(.subproof)";
    const steps = hr.querySelectorAll(qry);
    if (steps.length === 0) return false;
    return Array.from(steps).every((s) => s.classList.contains("hr-collapsed"));
  }
  function hideMenu() {
    if (!singletonMenu) return;
    singletonMenu.hidden = true;
    singletonMenu.classList.remove("hr-menu-portaled");
    const popup = menuPopup();
    if (popup) {
      popup.style.position = "";
      popup.style.left = "";
      popup.style.top = "";
    }
    singletonMenu.querySelectorAll(".active").forEach((it) => it.classList.remove("active"));
    closeTree();
    clearTimeout(leaveTimer);
    awaitEnter = false;
    noRest = false;
    if (activeHr) {
      activeHr.classList.remove("hr-menu-open");
    }
    const home = document.querySelector(".manuscriptwrapper");
    if (home && singletonMenu.parentElement !== home) home.appendChild(singletonMenu);
    activeHr = null;
  }
  function toggleMenuFor(hr) {
    if (!hr || !hr.classList || !hr.classList.contains("hr")) return;
    if (activeHr === hr) {
      hideMenu();
    } else {
      singletonMenu = document.getElementById("hr-menu-singleton");
      showMenuFor(hr);
    }
  }
  function closeMenu() {
    if (treeOpen) {
      closeTree();
      noRest = true;
      return;
    }
    if (activeHr) hideMenu();
  }
  function menuOpenOn(hr) {
    return !!hr && activeHr === hr;
  }
  function isFolded(hr) {
    const authors = authorBlockOf(hr);
    if (authors) return !isOpen(authors);
    return hr.classList.contains("hr-collapsed");
  }
  function setAuthorsState(hr, open) {
    const authors = authorBlockOf(hr);
    if (!authors) return false;
    setOpen(authors, open);
    notifyHandrailToggle(hr, !open);
    syncCollapseButton(hr);
    return true;
  }
  function toggleHandrail(target) {
    const hr = target.closest ? target.closest(".hr") : target;
    if (isFolded(hr)) {
      openHandrail(hr);
    } else {
      closeHandrail(hr);
    }
    ;
  }
  function setFoldIcon(hr, folded) {
    const icon = hr.querySelector(":scope > .hr-collapse-zone .icon.expand, :scope > .hr-collapse-zone .icon.collapse");
    if (!icon) return;
    icon.classList.toggle("collapse", folded);
    icon.classList.toggle("expand", !folded);
    const use = icon.querySelector("use");
    if (use) use.setAttribute("href", folded ? "#hr-icon-collapse" : "#hr-icon-expand");
  }
  function openHandrail(hr) {
    if (setAuthorsState(hr, true)) return;
    hr.classList.remove("hr-collapsed");
    const rest = getRest(hr);
    rest.forEach((el) => {
      el.classList.remove("hide");
    });
    notifyHandrailToggle(hr, false);
    syncCollapseButton(hr);
    setFoldIcon(hr, false);
  }
  function closeHandrail(hr) {
    if (setAuthorsState(hr, false)) return;
    hr.classList.add("hr-collapsed");
    const rest = getRest(hr);
    rest.forEach((el) => {
      el.classList.add("hide");
    });
    notifyHandrailToggle(hr, true);
    syncCollapseButton(hr);
    setFoldIcon(hr, true);
  }
  function syncCollapseButton(hr) {
    const btn = hr.querySelector(":scope > .hr-collapse-zone > .hr-collapse");
    if (!btn || btn.tagName !== "BUTTON") return;
    const collapsed = isFolded(hr);
    const name = (hr.getAttribute("data-menu-label") || "").trim() || "this block";
    btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
    const fold = hr.querySelector(
      ":scope > .hr-content-zone[data-fold-label], :scope > .hr-content-zone > .hr-label[data-fold-label]"
    );
    const hidden = collapsed && fold ? ", " + fold.getAttribute("data-fold-label") : "";
    btn.setAttribute("aria-label", (collapsed ? "Show " : "Hide ") + name + hidden);
    const zone = hr.querySelector(":scope > .hr-content-zone");
    if (zone) {
      if (!zone.id) {
        const nid = hr.getAttribute("data-nodeid");
        zone.id = "hr-content-" + (nid != null ? nid : Math.random().toString(36).slice(2));
      }
      btn.setAttribute("aria-controls", zone.id);
    }
  }
  function initCollapseButtons(root2) {
    (root2 || document).querySelectorAll(".hr > .hr-collapse-zone > .hr-collapse").forEach((btn) => {
      const hr = btn.closest(".hr");
      if (hr) syncCollapseButton(hr);
    });
  }
  var COLLAPSE_KEY = "rsm-collapse:" + location.pathname;
  var suppressPersist = false;
  function loadCollapseState() {
    try {
      return JSON.parse(localStorage.getItem(COLLAPSE_KEY)) || {};
    } catch {
      return {};
    }
  }
  function canFold(hr) {
    return hr.getAttribute("data-menu-collapse") === "true" || !!hr.querySelector(":scope > .hr-collapse-zone .hr-collapse");
  }
  function sameHash(hash) {
    return [...document.querySelectorAll(`[data-hash="${hash}"]`)].filter((el) => !el.closest(".rail-pinned, .tooltipster-base"));
  }
  function hashKey(el) {
    const i = sameHash(el.dataset.hash).indexOf(el);
    return "h:" + el.dataset.hash + (i > 0 ? "#" + (i + 1) : "");
  }
  function blockKey(el) {
    if (el.closest(".rail-pinned")) return null;
    if (el.dataset.hash) return hashKey(el);
    if (el.dataset.block) return "b:" + el.dataset.block;
    const owner = el.classList.contains("heading") ? el.parentElement : el;
    return owner && owner.id ? "l:" + owner.id : null;
  }
  function blockByKey(key) {
    if (typeof key !== "string") return null;
    const rest = key.slice(2);
    if (key.startsWith("h:")) {
      const [hash, n] = rest.split("#");
      if (!/^[0-9a-f]+$/.test(hash)) return null;
      return sameHash(hash)[(Number(n) || 1) - 1] || null;
    }
    if (key.startsWith("b:")) {
      return document.querySelector(`.manuscript [data-block="${CSS.escape(rest)}"]`);
    }
    if (key.startsWith("l:")) {
      const el = document.getElementById(rest);
      return el && !el.dataset.hash ? el : null;
    }
    return null;
  }
  function collapseKey(hr) {
    return canFold(hr) ? blockKey(hr) : null;
  }
  function persistCollapse(hr, collapsed) {
    const key = collapseKey(hr);
    if (key == null) return;
    try {
      const state = loadCollapseState();
      state[key] = collapsed;
      localStorage.setItem(COLLAPSE_KEY, JSON.stringify(state));
    } catch {
    }
  }
  function notifyHandrailToggle(hr, collapsed) {
    if (!suppressPersist) persistCollapse(hr, collapsed);
    document.dispatchEvent(
      new CustomEvent("rsm:handrail-toggle", { detail: { hr, collapsed } })
    );
  }
  function collapseInitial(root2) {
    suppressPersist = true;
    (root2 || document).querySelectorAll(".hr[data-start-collapsed]").forEach((hr) => closeHandrail(hr));
    suppressPersist = false;
  }
  function restoreCollapse(root2) {
    const state = loadCollapseState();
    suppressPersist = true;
    for (const hr of (root2 || document).querySelectorAll(".hr")) {
      if (hr.closest(".rsm-source")) continue;
      const key = collapseKey(hr);
      if (key == null || !(key in state)) continue;
      const wantCollapsed = state[key];
      const isCollapsed = isFolded(hr);
      if (wantCollapsed && !isCollapsed) closeHandrail(hr);
      else if (!wantCollapsed && isCollapsed) openHandrail(hr);
    }
    suppressPersist = false;
  }
  function withoutPersist(fn) {
    const prev = suppressPersist;
    suppressPersist = true;
    try {
      fn();
    } finally {
      suppressPersist = prev;
    }
  }
  function expandAncestorsTo(el) {
    if (!el) return false;
    const toOpen = [];
    for (let node = el; node && node !== document.documentElement; node = node.parentElement) {
      if (node.classList && node.classList.contains("hr") && node.classList.contains("hr-collapsed")) {
        toOpen.push(node);
      }
    }
    if (toOpen.length === 0) return false;
    toOpen.reverse();
    withoutPersist(() => toOpen.forEach((hr) => openHandrail(hr)));
    return true;
  }
  function getRest(hr) {
    let rest;
    if (hr.classList.contains("hr-labeled")) {
      rest = hr.querySelectorAll(":scope > .hr-content-zone > :not(.hr-label)");
    } else if (hr.classList.contains("step")) {
      rest = hr.querySelectorAll(":scope > .hr-content-zone > :not(.statement)");
    } else {
      rest = Array.from(hr.parentElement.children).filter((el) => {
        return el !== hr;
      });
    }
    ;
    return rest;
  }
  function collapseAll(target, withinSubproof = true) {
    const qry = withinSubproof ? ":scope > .hr-content-zone > .subproof > .hr-content-zone > .step:has(.subproof)" : ":scope > .hr-content-zone > .step:has(.subproof)";
    const hr = target.closest ? target.closest(".hr") : target;
    const steps = Array.from(hr.querySelectorAll(qry));
    if (!steps.length) return;
    const allCollapsed = steps.every((s) => s.classList.contains("hr-collapsed"));
    steps.forEach((s) => allCollapsed ? openHandrail(s) : closeHandrail(s));
    refreshCollapseLabels(hr);
  }
  async function copyLink(hr) {
    let url;
    try {
      if (window.self !== window.parent) {
        url = window.parent.location.href.split("#")[0];
      } else {
        url = document.location.href.split("#")[0];
      }
    } catch (error) {
      url = document.location.href.split("#")[0];
    }
    let needs_anchor = true;
    let anchor = "";
    let link = "";
    if (!hr.classList.contains("heading")) {
      anchor = hr.id;
    } else {
      const section = hr.closest("section");
      if (!section.classList.contains("level-1")) {
        anchor = section.id;
      } else {
        needs_anchor = false;
      }
    }
    if (needs_anchor && !anchor) {
      launchToast("Could not copy link.", "error");
      return;
    }
    link = `${url}#${anchor}`;
    try {
      window.focus();
      await navigator.clipboard.writeText(link);
      launchToast("Link copied to clipboard.", "success");
    } catch (error) {
      launchToast("Could not copy link.", "error");
    }
  }
  function makeToast(text, style) {
    const toast = document.createElement("div");
    toast.className = `toast ${style}`;
    const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    icon.setAttribute("class", `icon ${style}`);
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", `#hr-icon-${style}`);
    icon.appendChild(use);
    toast.appendChild(icon);
    const msg = document.createElement("span");
    msg.className = "msg";
    msg.innerText = text;
    toast.appendChild(msg);
    const spacer = document.createElement("span");
    spacer.className = "spacer";
    toast.appendChild(spacer);
    const close = document.createElement("span");
    close.className = "icon close";
    close.innerHTML = `
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#3C4952" xmlns="http://www.w3.org/2000/svg">
          <path d="M13 1L1 13M1 1L13 13" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        `;
    close.addEventListener("click", (ev) => toast.remove());
    toast.appendChild(close);
    const bg = document.createElement("div");
    bg.className = "bg";
    toast.appendChild(bg);
    return toast;
  }
  function launchToast(text, style = "information") {
    const toast = makeToast(text, style);
    document.querySelector(".manuscriptwrapper").appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 5e3);
  }
  function hrHasSource(hr) {
    return !!(hr.getAttribute("data-source-start") && hr.getAttribute("data-source-end") && document.querySelector(".rsm-source"));
  }
  function showSource(hr) {
    if (!hrHasSource(hr)) {
      launchToast("No source available for this element.", "error");
      return;
    }
    const start = hr.getAttribute("data-source-start");
    const end = hr.getAttribute("data-source-end");
    const sourceDiv = document.querySelector(".rsm-source");
    const source = sourceDiv.textContent.slice(parseInt(start), parseInt(end));
    const modal = document.createElement("div");
    modal.className = "rsm-source-modal";
    modal.innerHTML = `
    <div class="rsm-source-modal-content">
      <div class="rsm-source-modal-actions">
        <button class="rsm-source-modal-icon-button copy-source" title="Copy">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>
            <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>
          </svg>
        </button>
        <button class="rsm-source-modal-icon-button close-modal" title="Close">
          <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6 6 18"/>
            <path d="m6 6 12 12"/>
          </svg>
        </button>
      </div>
      <div class="rsm-source-modal-body">
        <pre>${source.replace(/</g, "&lt;").replace(/>/g, "&gt;")}</pre>
      </div>
    </div>
  `;
    carryPaperLook(modal);
    document.body.appendChild(modal);
    const closeBtn = modal.querySelector(".close-modal");
    const copyBtn = modal.querySelector(".copy-source");
    const closeModal = () => {
      modal.remove();
    };
    closeBtn.addEventListener("click", closeModal);
    modal.addEventListener("click", (ev) => {
      if (ev.target === modal) {
        closeModal();
      }
    });
    const escHandler = (ev) => {
      if (ev.key === "Escape") {
        closeModal();
        document.removeEventListener("keydown", escHandler);
      }
    };
    document.addEventListener("keydown", escHandler);
    copyBtn.addEventListener("click", async () => {
      try {
        window.focus();
        await navigator.clipboard.writeText(source);
        launchToast("Source copied to clipboard.", "success");
      } catch (error) {
        launchToast("Could not copy source.", "error");
      }
    });
  }
  function toggleTocView(hr, menuItem) {
    const toc = hr.closest(".toc");
    if (!toc) return;
    const isTree = !toc.classList.contains("tree");
    setTocView(toc, isTree);
    if (menuItem) {
      const textEl = menuItem.querySelector(".hr-menu-item-text");
      if (textEl) textEl.textContent = isTree ? "View as list" : "View as tree";
    }
  }
  function toggleStaticView(hr, menuItem) {
    const figure = hr.closest("figure") || hr.closest("figcaption")?.parentElement;
    if (!figure) return;
    const fallback = figure.querySelector(".static-fallback");
    if (!fallback) return;
    const isShowingStatic = figure.classList.toggle("showing-static");
    const container = fallback.parentElement;
    for (const child of container.children) {
      if (child === fallback) continue;
      child.hidden = isShowingStatic;
    }
    fallback.hidden = !isShowingStatic;
    const textEl = menuItem.querySelector(".hr-menu-item-text");
    if (textEl) textEl.textContent = isShowingStatic ? "Interactive" : "Static";
    const useEl = menuItem.querySelector("svg use");
    if (useEl) useEl.setAttribute("href", isShowingStatic ? "#hr-icon-play" : "#hr-icon-image");
  }

  // rsm/static/keyboard.js
  var wired = /* @__PURE__ */ new WeakSet();
  var MATH_SCROLL_STEP = 40;
  function setup9(root2) {
    if (wired.has(root2)) return;
    wired.add(root2);
    function ignore(event) {
      if (event.metaKey || event.ctrlKey || event.altKey) return true;
      const t = event.target;
      if (!t) return false;
      if (t.isContentEditable) return true;
      return t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT";
    }
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (["j", "k"].includes(event.key)) {
        event.preventDefault();
        event.stopPropagation();
        focusPrevOrNext(event.key == "j" ? "next" : "prev", root2);
      }
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (["h", "l"].includes(event.key)) {
        event.preventDefault();
        event.stopPropagation();
        focusUpOrDown(event.key == "l" ? "down" : "up", root2);
      }
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (event.key == "H") {
        event.stopPropagation();
        focusTop(root2);
      }
      ;
    });
    root2.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeMenu();
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (event.key == ".") {
        event.stopPropagation();
        toggleMenuFor(document.activeElement);
      }
      ;
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (event.key == ",") {
        event.stopPropagation();
        toggleCollapse(document.activeElement);
      }
      ;
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (event.key == ";") {
        event.stopPropagation();
        toggleCollapseAll(document.activeElement);
      }
      ;
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (event.key == "z") {
        event.stopPropagation();
        scrollToMiddle(document.activeElement);
      }
      ;
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (!["ArrowUp", "ArrowDown"].includes(event.key)) return;
      if (!menuOpenOn(document.activeElement)) return;
      event.preventDefault();
      event.stopPropagation();
      menuUpOrDown(document.activeElement, event.key == "ArrowUp" ? "up" : "down");
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      const block = document.activeElement;
      if (!block || !block.classList.contains("mathblock")) return;
      const zone = block.querySelector(":scope > .hr-content-zone");
      if (!zone || !zoneOverflows(zone)) return;
      event.preventDefault();
      event.stopPropagation();
      zone.scrollBy({ left: event.key == "ArrowRight" ? MATH_SCROLL_STEP : -MATH_SCROLL_STEP });
    });
    root2.addEventListener("keyup", (event) => {
      if (ignore(event)) return;
      if (event.keyCode !== 13) return;
      if (!menuOpenOn(document.activeElement)) return;
      event.preventDefault();
      event.stopPropagation();
      executeActiveMenuItem(document.activeElement);
    });
    root2.addEventListener("keydown", (event) => {
      if (ignore(event)) return;
      if (event.key == "i") {
        event.stopPropagation();
        toggleTooltip(document.activeElement);
      }
    });
  }
  function focusTop(root2) {
    location.hash = "top";
    const top = (root2.querySelector(".manuscriptwrapper") || root2).querySelector(".hr[id]");
    if (top) {
      if (!top.hasAttribute("tabindex")) top.setAttribute("tabindex", "-1");
      top.focus({ preventScroll: true });
    }
  }
  function toggleTooltip(el) {
    if (!el.classList.contains("tooltipstered")) return;
    if ($(el).tooltipster("status").open) {
      $(el).tooltipster("close");
    } else {
      $(el).tooltipster("open");
    }
  }
  function openMenuEl() {
    return document.querySelector("#hr-menu-singleton .hr-menu");
  }
  function executeActiveMenuItem(el) {
    const menu = openMenuEl();
    if (!menu) return;
    const active = menu.querySelector(".active:not(.disabled)");
    if (active) activateFromKeys(active);
  }
  function menuUpOrDown(el, direction) {
    const menu = openMenuEl();
    if (!menu) return;
    const items2 = Array.from(menu.querySelectorAll(":scope > .hr-menu-item")).filter((it) => it.offsetParent !== null && !it.classList.contains("disabled"));
    const head = menu.querySelector(":scope > .hr-menu-label.hr-menu-trigger");
    const current = menu.querySelector(".active");
    const rows = treeIsOpen() && !items2.includes(current) ? Array.from(menu.querySelectorAll(":scope > .hr-menu-tree > .hr-menu-tree-row:not(.disabled)")) : [];
    const stops = [...head ? [head] : [], ...rows, ...items2];
    if (!stops.length) return;
    let index = current ? stops.indexOf(current) : -1;
    if (index === -1) {
      index = direction === "down" ? 0 : stops.length - 1;
    } else {
      index = direction === "down" ? (index + 1) % stops.length : (index - 1 + stops.length) % stops.length;
    }
    if (current) current.classList.remove("active");
    stops[index].classList.add("active");
    if (items2.includes(stops[index])) closeTree();
  }
  function focusUpOrDown(direction, root2) {
    const focusableElements = getFocusableElements(root2);
    let current = document.activeElement;
    let index = focusableElements.indexOf(current);
    if (index == -1) {
      maybeScrollToMiddle(focusableElements[0], direction);
      return;
    }
    if (current.classList.contains("heading")) {
      const currentSection = current.parentElement;
      const siblingSections = Array.from(currentSection.parentElement.querySelectorAll("& > section"));
      index = siblingSections.indexOf(currentSection);
      if (index == -1) {
        console.log("something went wrong");
        return;
      }
      let targetSection;
      if (direction == "down" && index < siblingSections.length - 1) {
        targetSection = siblingSections[index + 1];
      } else if (direction == "up" && index > 0) {
        targetSection = siblingSections[index - 1];
      }
      const target2 = targetSection?.querySelector(".heading");
      if (target2) {
        target2.focus();
        maybeScrollToMiddle(target2, direction);
      }
      return;
    }
    ;
    index = focusableElements.indexOf(current);
    let target;
    if (index !== -1) {
      if (direction == "up") {
        for (const el of focusableElements.slice(0, index).reverse()) {
          if (el.parentElement == current.parentElement) {
            target = el;
            break;
          }
        }
      } else if (direction == "down") {
        for (const el of focusableElements.slice(index + 1)) {
          if (el.parentElement == current.parentElement) {
            target = el;
            break;
          }
        }
      } else {
        console.log(`unknown direction ${direction}`);
      }
    }
    if (target) {
      target.focus();
      maybeScrollToMiddle(target, direction);
    }
  }
  function focusPrevOrNext(direction, root2) {
    const focusableElements = getFocusableElements(root2);
    let index = focusableElements.indexOf(document.activeElement);
    if (index !== -1) {
      if (direction == "next") {
        do {
          index = (index + 1) % focusableElements.length;
        } while (!isFocusable(focusableElements[index]));
      } else if (direction == "prev") {
        do {
          index = (index - 1 + focusableElements.length) % focusableElements.length;
        } while (!isFocusable(focusableElements[index]));
      } else {
        console.log(`unknown direction ${direction}`);
      }
    } else {
      index = 0;
    }
    focusableElements[index].focus();
    maybeScrollToMiddle(focusableElements[index], direction == "next" ? "down" : "up");
  }
  function getFocusableElements(root2) {
    return Array.from(
      root2.querySelectorAll(`
      a[href]:not([tabindex="-1"]),
      button:not([disabled]):not([tabindex="-1"]):not(.hr-collapse),
      textarea:not([disabled]):not([tabindex="-1"]),
      input:not([disabled]):not([tabindex="-1"]),
      select:not([disabled]):not([tabindex="-1"]),
      [tabindex]:not([tabindex="-1"])
    `)
    );
  }
  function toggleCollapse(el) {
    if (!el.classList.contains("hr")) return;
    const chevron = el.querySelector(":scope > .hr-collapse-zone > .hr-collapse");
    const collapse = el.getAttribute("data-menu-collapse");
    if (!chevron && (!collapse || collapse === "disabled")) return;
    toggleHandrail(el);
  }
  function toggleCollapseAll(el) {
    if (!el.classList.contains("hr")) return;
    const collapseAll_ = el.getAttribute("data-menu-collapse-all");
    if (!collapseAll_ || collapseAll_ === "disabled") return;
    collapseAll(el, el.classList.contains("step"));
  }
  function isFocusable(el) {
    if (el.classList.contains("hr-collapsed") && !el.classList.contains("hide")) return true;
    if (el.closest(".hr-collapsed") || el.closest(".hide")) return false;
    return true;
  }
  function scrollToMiddle(element) {
    const rect = element.getBoundingClientRect();
    const elementCenterY = rect.top + rect.height / 2;
    const viewportCenterY = window.innerHeight / 2;
    const offset = elementCenterY - viewportCenterY;
    window.scrollBy({
      top: offset,
      behavior: "smooth"
    });
  }
  function maybeScrollToMiddle(element, direction) {
    const rect = element.getBoundingClientRect();
    const elementTop = rect.top;
    const elementHeight = rect.height;
    const elementCenterY = elementTop + elementHeight / 2;
    const viewportHeight = window.innerHeight;
    const viewportCenterY = viewportHeight / 2;
    const offset = elementCenterY - viewportCenterY;
    const farEnoughFromCenter = Math.abs(offset) > 48;
    let scrollAmount;
    if (elementHeight > viewportHeight) {
      scrollAmount = -elementTop;
    } else {
      if (elementTop + offset < 0) scrollAmount = -elementTop;
      else if (farEnoughFromCenter) scrollAmount = offset;
      else return;
    }
    if (direction == "down" && scrollAmount < 0) return;
    if (direction == "up" && scrollAmount > 0) return;
    window.scrollBy({
      top: scrollAmount,
      behavior: "smooth"
    });
  }

  // rsm/static/sidebar.js
  var VIEWS = {
    contents: ["document", "doc-map"],
    notation: ["document", "notation"],
    steps: ["proof", "proof-map"],
    state: ["proof", "state"],
    document: ["document", null],
    proof: ["proof", null],
    pinned: ["pinned", null],
    reading: ["reading", null]
  };
  var observers = [];
  function resetStrip() {
    if (!observers.length) return;
    for (const o of observers) o.disconnect();
    observers = [];
    drop("sidebar:");
    document.documentElement.classList.remove(
      "has-rail",
      "rail-open",
      "rail-strip-unfolded",
      "rail-phone",
      "rail-ready"
    );
  }
  function setupStrip(strip, rail, api) {
    const html = document.documentElement;
    html.classList.add("has-rail");
    let view = null;
    let open = false;
    const buttons = () => [...strip.querySelectorAll(".rail-strip-btn[data-view]")];
    const unfoldBtn = rail.querySelector(".rail-head-views");
    const foldBtn = strip.querySelector(".rail-strip-fold");
    let phone = isPhone(strip);
    const mode = () => phone ? "grouped" : "split";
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
    function translate(id) {
      if (!id) return id;
      if (phone) {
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
    const title = rail.querySelector(".rail-title");
    function paintHead() {
      const scope = api.currentScope();
      const sub = subviewNow(scope);
      const row2 = rail.querySelector(".rail-subtabs-" + scope);
      let name = "";
      const btn = buttons().find((b) => b.dataset.view === view && visible(b));
      if (btn) name = btn.getAttribute("aria-label") || "";
      if (sub && phone && !row2) {
        const split = buttons().find(
          (b) => b.dataset.mode === "split" && VIEWS[b.dataset.view][1] === sub
        );
        if (split) name = split.getAttribute("aria-label") || name;
      }
      if (title) title.textContent = name;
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
    function anchorTop() {
      const els = document.querySelectorAll(
        ".manuscript .hr, .manuscript h2, .manuscript figure"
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
    const sheet = new ResizeObserver(() => {
      html.style.setProperty("--rail-sheet-h", rail.offsetHeight + "px");
    });
    sheet.observe(rail);
    observers.push(sheet);
    function unfold(on) {
      html.classList.toggle("rail-strip-unfolded", on);
      if (unfoldBtn) unfoldBtn.setAttribute("aria-expanded", String(on));
    }
    function setOpen2(on, { persist = true } = {}) {
      const anchor = !phone && on !== open ? anchorTop() : null;
      if (!on) unfold(false);
      open = on;
      html.classList.toggle("rail-open", on);
      rail.classList.toggle("open", on);
      paintStrip();
      holdAnchor(anchor);
      if (persist && !phone) api.saveLayout({ view });
    }
    function select(id) {
      const [scope, sub] = VIEWS[id];
      api.selectScope(scope);
      if (sub) api.selectSubview(sub);
      view = id;
      paintHead();
      paintStrip();
    }
    function openView(id, { toggle: toggle3 = true, persist = true } = {}) {
      id = translate(id);
      if (!VIEWS[id] || !has(id)) return;
      if (toggle3 && open && id === view) {
        setOpen2(false);
        return;
      }
      select(id);
      setOpen2(true, { persist });
      if (phone) rail.scrollTop = 0;
    }
    strip.addEventListener("click", (ev) => {
      const b = ev.target.closest(".rail-strip-btn");
      if (b && b.classList.contains("rail-share-view")) {
        const inStrip = strip.contains(document.activeElement);
        unfold(false);
        if (open && !phone && unfoldBtn && inStrip) unfoldBtn.focus();
        return;
      }
      if (!b || !b.dataset.view) return;
      unfold(false);
      openView(b.dataset.view);
      if (open && !phone && unfoldBtn && strip.contains(document.activeElement)) {
        unfoldBtn.focus();
      }
    });
    listen(document, "click", "sidebar:fold", (ev) => {
      if (!html.classList.contains("rail-strip-unfolded")) return;
      if (strip.contains(ev.target) || unfoldBtn && unfoldBtn.contains(ev.target)) return;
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
    function closePanel() {
      const inside = rail.contains(document.activeElement);
      setOpen2(false);
      if (inside) strip.querySelector(`.rail-strip-btn[data-view="${view}"]`)?.focus();
    }
    listen(document, "keydown", "sidebar:escape", (ev) => {
      if (ev.key !== "Escape" || !open || ev.defaultPrevented) return;
      if (document.querySelector(".hr-menu-open, .proof-rail.focusing")) return;
      closePanel();
    });
    rail.querySelector(".rail-head-close")?.addEventListener("click", closePanel);
    rail.addEventListener("rail:subview", () => {
      paintHead();
      paintStrip();
    });
    listen(document, "rail:show", "sidebar:show", (ev) => {
      const d = ev.detail || {};
      const sub = VIEWS[d.view] && VIEWS[d.view][1];
      const id = translate(d.view);
      if (!VIEWS[id] || !has(id)) return;
      if (sub) api.selectSubview(sub);
      if (d.open) openView(id, { toggle: false });
      else select(id);
    });
    listen(document, "rail:unpin", "sidebar:unpin", (ev) => {
      if (open && !(ev.detail && ev.detail.remaining > 0)) setOpen2(false, { persist: false });
    });
    listen(document, "rail:pin", "sidebar:pin", (ev) => {
      const persist = !(ev.detail && ev.detail.transient);
      requestAnimationFrame(() => openView("pinned", { toggle: false, persist }));
    });
    function arrange(now) {
      phone = now;
      html.classList.toggle("rail-phone", phone);
      view = translate(view);
      if (phone && open) setOpen2(false, { persist: false });
      paintHead();
      paintStrip();
    }
    observers.push(watchPhone(strip, arrange));
    const saved = api.savedLayout() || {};
    html.classList.toggle("rail-phone", phone);
    const first = buttons().find(visible);
    const restore = saved.view && VIEWS[translate(saved.view)] && has(translate(saved.view)) ? translate(saved.view) : first && first.dataset.view;
    if (restore) select(restore);
    paintHead();
    paintStrip();
    requestAnimationFrame(
      () => requestAnimationFrame(() => html.classList.add("rail-ready"))
    );
    return { open: (id) => openView(id, { toggle: false }), close: () => setOpen2(false) };
  }

  // rsm/static/reading.js
  var READING_KEY = "rsm-reading";
  function readReadingPrefs() {
    try {
      return JSON.parse(localStorage.getItem(READING_KEY) || "{}") || {};
    } catch (e) {
      return {};
    }
  }
  function applyReading(control, value) {
    const el = document.documentElement;
    if (control === "theme") {
      el.classList.toggle("dark-theme", value === "dark");
      el.classList.toggle("light-theme", value === "light");
    } else el.setAttribute("data-reading-" + control, value);
  }
  function syncReadingRow(row2, value) {
    for (const o of row2.querySelectorAll(".reading-opt")) {
      const on = o.dataset.value === value;
      o.classList.toggle("active", on);
      o.setAttribute("aria-pressed", String(on));
    }
  }
  function wireReadingPanel(panel) {
    panel.addEventListener("click", (ev) => {
      const btn = ev.target.closest(".reading-opt");
      if (!btn) return;
      const control = btn.closest(".reading-row").dataset.control;
      for (const row2 of document.querySelectorAll(`.reading-row[data-control="${control}"]`)) {
        syncReadingRow(row2, btn.dataset.value);
      }
      applyReading(control, btn.dataset.value);
      const prefs2 = readReadingPrefs();
      prefs2[control] = btn.dataset.value;
      try {
        localStorage.setItem(READING_KEY, JSON.stringify(prefs2));
      } catch (e) {
      }
    });
    const prefs = readReadingPrefs();
    if (!prefs.theme) {
      let legacy = null;
      try {
        legacy = localStorage.getItem("rsm-theme");
      } catch (e) {
      }
      if (legacy === "light" || legacy === "dark") prefs.theme = legacy;
    }
    for (const row2 of panel.querySelectorAll(".reading-row")) {
      const value = prefs[row2.dataset.control];
      if (!value || !row2.querySelector(`.reading-opt[data-value="${value}"]`)) continue;
      applyReading(row2.dataset.control, value);
      syncReadingRow(row2, value);
    }
    if (!prefs.typeface) {
      const main2 = document.querySelector("main.manuscriptwrapper");
      const book = document.documentElement.getAttribute("data-theme") === "book";
      const serif = book || main2 && main2.getAttribute("data-typography") === "serif";
      const row2 = panel.querySelector('.reading-row[data-control="typeface"]');
      if (row2) syncReadingRow(row2, serif ? "serif" : "sans");
    }
  }

  // rsm/static/prooftree.js
  function setup10(root2 = document) {
    drop("prooftree:");
    resetStrip();
    const rail = root2.querySelector(".proof-rail");
    if (!rail) return;
    const lsKey = "rsm-sidebar:" + location.pathname;
    rail.querySelectorAll(".toc-tree").forEach((graph) => {
      if (!graph.dataset.wired) {
        graph.dataset.wired = "1";
        wireTree(graph);
      }
    });
    const items2 = /* @__PURE__ */ new Map();
    for (const item of rail.querySelectorAll(".rail-proof .proof-rail-item")) {
      items2.set(item.dataset.proof, item);
    }
    const stateData = /* @__PURE__ */ new Map();
    for (const [key, item] of items2) {
      const sd = item.querySelector(".rail-state-data");
      if (sd) {
        try {
          stateData.set(key, JSON.parse(sd.textContent));
        } catch (e) {
        }
      }
    }
    let proofView = rail.classList.contains("proof-view-state") ? "state" : "map";
    let current;
    let currentNode = null;
    const active = { idx: -1 };
    rail.classList.add("active");
    const SCOPES = ["document", "proof", "pinned", "reading"];
    function currentScope() {
      return SCOPES.find((s) => rail.classList.contains("scope-" + s)) || "document";
    }
    function selectScope(scope) {
      for (const s of SCOPES) rail.classList.toggle("scope-" + s, s === scope);
      if (scope === "proof") requestAnimationFrame(followProofOnScreen);
    }
    function selectSubview(view) {
      const inDoc = view === "doc-map" || view === "notation";
      const prefix = inDoc ? "doc-view-" : "proof-view-";
      const suffix = view.replace(/^(doc|proof)-/, "");
      for (const c of [...rail.classList]) {
        if (c.startsWith(prefix)) rail.classList.remove(c);
      }
      rail.classList.add(prefix + suffix);
      const row2 = rail.querySelector(
        inDoc ? ".rail-subtabs-document" : ".rail-subtabs-proof"
      );
      if (row2) {
        for (const t of row2.querySelectorAll(".rail-tab")) {
          const on = t.dataset.view === view;
          t.classList.toggle("active", on);
          t.setAttribute("aria-selected", String(on));
          t.tabIndex = on ? 0 : -1;
        }
      }
      if (!inDoc) {
        proofView = view === "state" ? "state" : "map";
        renderState();
      }
    }
    function saveLayout(extra) {
      let saved = {};
      try {
        saved = JSON.parse(localStorage.getItem(lsKey) || "{}") || {};
      } catch (e) {
        saved = {};
      }
      const layout = Object.assign(
        saved,
        {
          docView: rail.classList.contains("doc-view-notation") ? "notation" : "doc-map",
          proofView: rail.classList.contains("proof-view-state") ? "state" : "proof-map"
        },
        docMap ? { contentsView: contentsView() } : {},
        extra || {}
      );
      try {
        localStorage.setItem(lsKey, JSON.stringify(layout));
      } catch (e) {
      }
    }
    const docMap = rail.querySelector(".rail-doc-map");
    const contentsButtons = rail.querySelectorAll(".rail-toc-switch .toc-switch-btn");
    function contentsView() {
      if (docMap.classList.contains("map")) return "map";
      return docMap.classList.contains("tree") ? "tree" : "list";
    }
    function setContentsView(view) {
      if (!docMap) return;
      docMap.classList.toggle("tree", view === "tree");
      docMap.classList.toggle("map", view === "map");
      for (const btn of contentsButtons) {
        btn.setAttribute("aria-pressed", String(btn.dataset.tocView === view));
      }
    }
    for (const btn of contentsButtons) {
      btn.addEventListener("click", () => {
        setContentsView(btn.dataset.tocView);
        saveLayout();
      });
    }
    for (const row2 of rail.querySelectorAll(".rail-subtabs")) {
      row2.addEventListener("click", (ev) => {
        const t = ev.target.closest(".rail-tab");
        if (!t) return;
        selectSubview(t.dataset.view);
        saveLayout();
        rail.dispatchEvent(new CustomEvent("rail:subview", { bubbles: true }));
      });
      row2.addEventListener("keydown", (ev) => {
        if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
        const tabs = [...row2.querySelectorAll(".rail-tab")];
        const i = tabs.indexOf(document.activeElement);
        if (i < 0) return;
        ev.preventDefault();
        const next = tabs[(i + (ev.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
        next.click();
        next.focus();
      });
    }
    const pinnedBody = rail.querySelector(".rail-pinned-body");
    listen(document, "rail:pin", "prooftree:pin", (ev) => {
      const node = ev.detail && ev.detail.node;
      if (!pinnedBody || !node) return;
      pinnedBody.prepend(node);
      if (node.classList.contains("hr-collapsed")) openHandrail(node);
      initCollapseButtons(node);
      typesetMath(node);
      rail.classList.add("has-pin");
    });
    listen(document, "rail:unpin", "prooftree:unpin", (ev) => {
      if (!pinnedBody) return;
      for (const copy of pinnedBody.querySelectorAll(":scope > [data-pin-target]")) {
        if (copy.dataset.pinTarget === ev.detail.target) copy.remove();
      }
      rail.classList.toggle("has-pin", ev.detail.remaining > 0);
    });
    const readingPanel = rail.querySelector(".rail-reading");
    if (readingPanel) wireReadingPanel(readingPanel);
    try {
      const saved = JSON.parse(localStorage.getItem(lsKey) || "null");
      if (saved) {
        if (saved.docView && rail.querySelector(".rail-doc-map") && rail.querySelector(".rail-notation")) {
          selectSubview(saved.docView === "notation" ? "notation" : "doc-map");
        }
        if (saved.proofView) selectSubview(saved.proofView === "state" ? "state" : "proof-map");
        if (["list", "tree", "map"].includes(saved.contentsView)) setContentsView(saved.contentsView);
      }
    } catch (e) {
    }
    const strip = root2.querySelector(".rail-strip");
    let stripApi = null;
    if (strip) {
      stripApi = setupStrip(strip, rail, {
        selectScope,
        selectSubview,
        currentScope,
        saveLayout,
        savedLayout: () => {
          try {
            return JSON.parse(localStorage.getItem(lsKey) || "null");
          } catch (e) {
            return null;
          }
        }
      });
    }
    rail.addEventListener("click", (ev) => {
      if (ev.defaultPrevented) return;
      if (stripApi && ev.target.closest(".rsm-map-row") && isPhone(rail)) stripApi.close();
    });
    const proofs = [...root2.querySelectorAll(".proof[data-nodeid]")];
    function proofElFor(key) {
      return key ? root2.querySelector(`.proof[data-nodeid="${key}"]`) : null;
    }
    function updateCollapsedClass() {
      const el = proofElFor(current);
      rail.classList.toggle(
        "proof-collapsed",
        !!(el && el.classList.contains("hr-collapsed"))
      );
    }
    function show(key) {
      if (!items2.has(key)) key = null;
      if (key === current) return;
      current = key;
      active.idx = -1;
      for (const [k, item] of items2) item.classList.toggle("shown", k === key);
      rail.classList.toggle("no-proof", key === null);
      updateCollapsedClass();
      updateState();
    }
    show(null);
    function followProofOnScreen() {
      if (current) return;
      const shown = proofs.filter((p) => items2.has(p.getAttribute("data-nodeid")));
      const onScreen = shown.find((p) => {
        const r = p.getBoundingClientRect();
        return r.bottom > 0 && r.top < window.innerHeight && r.height > 0;
      });
      const pick2 = onScreen || (shown.length === 1 ? shown[0] : null);
      if (pick2) show(pick2.getAttribute("data-nodeid"));
    }
    function stepsOf2(proofEl) {
      return [...proofEl.querySelectorAll(".step")].filter((s) => !s.closest(".calc"));
    }
    function selectFrom(target, clearOutside) {
      if (!target || !target.closest) return;
      if (target.closest(".proof-rail") || target.closest(".rail-strip") || target.closest("#hr-menu-singleton")) return;
      let el = target.closest(".proof[data-nodeid]");
      while (el && !items2.has(el.getAttribute("data-nodeid"))) {
        const p = el.parentElement;
        el = p ? p.closest(".proof[data-nodeid]") : null;
      }
      if (!el) {
        if (clearOutside) show(null);
        return;
      }
      show(el.getAttribute("data-nodeid"));
      const stepEl = target.closest(".step");
      if (stepEl && !stepEl.closest(".calc") && el.contains(stepEl)) {
        const idx = stepEl.dataset.stateIdx != null ? Number(stepEl.dataset.stateIdx) : stepsOf2(el).indexOf(stepEl);
        if (idx >= 0) updateState(idx);
      }
    }
    if (proofs.length) {
      listen(root2, "click", "prooftree:select", (ev) => selectFrom(ev.target, false));
      listen(root2, "focusin", "prooftree:follow", (ev) => selectFrom(ev.target, true));
    }
    listen(document, "rsm:handrail-toggle", "prooftree:toggle", (ev) => {
      const hr = ev.detail && ev.detail.hr;
      if (hr && hr.matches && hr.matches(".proof[data-nodeid]")) {
        updateCollapsedClass();
        updateState();
      }
    });
    rail.addEventListener("click", (ev) => {
      const link = ev.target.closest(".rail-proof-link");
      if (!link || ev.defaultPrevented) return;
      const el = proofElFor(link.dataset.proof);
      if (!el) return;
      ev.preventDefault();
      if (el.classList.contains("hr-collapsed")) openHandrail(el);
      show(link.dataset.proof);
      if (el.id) location.hash = el.id;
      else el.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    rail.addEventListener("click", (ev) => {
      const btn = ev.target.closest(".rail-expand-proof");
      if (!btn) return;
      const el = proofElFor(btn.dataset.proof);
      if (!el) return;
      openHandrail(el);
      if (el.id) location.hash = el.id;
      else el.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    function setCurrentNode(node) {
      if (node === currentNode) return;
      if (currentNode) currentNode.classList.remove("current-step");
      currentNode = node;
      if (node) node.classList.add("current-step");
    }
    function setActiveIdx(idx) {
      if (idx === active.idx) return;
      active.idx = idx;
      renderState();
    }
    function updateState(idx) {
      if (rail.classList.contains("focusing")) {
        setCurrentNode(null);
        return;
      }
      if (!current) idx = -1;
      else if (idx == null || idx < 0) idx = active.idx >= 0 ? active.idx : 0;
      setActiveIdx(idx);
      const item = current ? items2.get(current) : null;
      const node = item && idx >= 0 ? item.querySelector(`.toc-node[data-idx="${idx}"]`) : null;
      setCurrentNode(node);
      const dag = item ? item.querySelector(".toc-tree") : null;
      if (dag) pinTreeCurrent(dag, idx >= 0 ? String(idx) : null);
    }
    function cloneClean(el) {
      const c = cloneWithoutRawHtml(el);
      c.removeAttribute("id");
      c.removeAttribute("data-nodeid");
      c.querySelectorAll("[id],[data-nodeid]").forEach((n) => {
        n.removeAttribute("id");
        n.removeAttribute("data-nodeid");
      });
      c.classList.remove("tooltipstered");
      c.querySelectorAll(".tooltipstered").forEach(
        (n) => n.classList.remove("tooltipstered")
      );
      c.querySelectorAll(".aside").forEach((n) => n.remove());
      c.querySelectorAll(
        ".hr-collapse-zone,.hr-menu-zone,.hr-border-zone,.hr-spacer-zone,.hr-info-zone"
      ).forEach((n) => n.remove());
      c.querySelectorAll(".hr").forEach(
        (n) => n.classList.remove("hr", "hr-offset", "hr-labeled", "hr-hidden")
      );
      c.setAttribute("data-hl-copy", "");
      return c;
    }
    const collapseState = {};
    function jumpTo2(el) {
      if (el.id) location.hash = el.id;
      else el.scrollIntoView({ block: "center", behavior: "smooth" });
    }
    function whereLink(text, el) {
      const a = document.createElement("a");
      a.textContent = text;
      a.href = el.id ? "#" + el.id : "#";
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        jumpTo2(el);
      });
      return a;
    }
    function renderWhere() {
      const where = rail.querySelector(".rail-proof-where");
      if (!where) return;
      where.textContent = "";
      const item = current ? items2.get(current) : null;
      const proofEl = proofElFor(current);
      if (!item || !proofEl || active.idx < 0) return;
      const stepEl = proofEl.querySelector(`.step[data-state-idx="${active.idx}"]`) || stepsOf2(proofEl)[active.idx];
      const name = item.querySelector(".rail-collapsed-title");
      const num = stepEl && (stepEl.dataset.menuLabel || "").match(/\u27e8[^\u27e9]*\u27e9/);
      if (!name || !num) return;
      if (item.hasAttribute("data-unnamed")) {
        where.append("Proof, step ", whereLink(num[0], stepEl));
        return;
      }
      where.append(
        "Proof of ",
        whereLink(name.textContent, proofEl),
        ", step ",
        whereLink(num[0], stepEl)
      );
    }
    function renderState() {
      renderWhere();
      if (proofView !== "state") return;
      const item = current ? items2.get(current) : null;
      if (!item) return;
      const panel = item.querySelector(".rail-state");
      if (!panel) return;
      panel.setAttribute("aria-live", "polite");
      const data = stateData.get(item.dataset.proof);
      if (!data || active.idx < 0 || active.idx >= data.length) {
        panel.innerHTML = '<div class="rail-state-empty">Click a proof to see its live hypotheses and current goal.</div>';
        return;
      }
      const st = data[active.idx];
      const proofKey = item.dataset.proof;
      panel.innerHTML = "";
      function makeBlock(role2, label2, defaultCollapsed) {
        const key = proofKey + ":" + role2;
        const collapsed = key in collapseState ? collapseState[key] : defaultCollapsed;
        const block = document.createElement("div");
        block.className = "rail-state-block rail-" + role2 + (collapsed ? " collapsed" : "");
        block.setAttribute("role", "group");
        block.setAttribute("aria-label", label2);
        const head = document.createElement("button");
        head.type = "button";
        head.className = "rail-state-head";
        head.setAttribute("aria-expanded", String(!collapsed));
        head.innerHTML = '<span class="rail-state-label">' + label2 + '</span><span class="rail-state-caret" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6l6 -6"/></svg></span>';
        const body = document.createElement("div");
        body.className = "rail-state-body";
        head.addEventListener("click", () => {
          const nowCollapsed = !block.classList.contains("collapsed");
          block.classList.toggle("collapsed", nowCollapsed);
          head.setAttribute("aria-expanded", String(!nowCollapsed));
          collapseState[key] = nowCollapsed;
        });
        block.appendChild(head);
        block.appendChild(body);
        return { block, body };
      }
      function numCell(num, kind) {
        const s = document.createElement("span");
        s.className = "rail-state-num";
        s.setAttribute("aria-hidden", "true");
        if (num) {
          if (kind === "section") {
            s.classList.add("rail-state-num-section");
            s.textContent = "\xA7" + num;
          } else {
            s.textContent = "\u27E8" + num + "\u27E9";
          }
        }
        return s;
      }
      function scrollToNode(targetId) {
        const t = root2.querySelector('[data-nodeid="' + targetId + '"]');
        if (t && t.id) location.hash = t.id;
        else if (t) t.scrollIntoView({ block: "center", behavior: "smooth" });
      }
      function makeJumpable(li, targetId, tip) {
        if (targetId == null) return;
        li.classList.add("rail-jump-row");
        li.addEventListener("click", (ev) => {
          if (ev.target.closest("a")) return;
          if (ev.target.closest("mark.rsm-hl, .mathblock[data-hl-id]")) return;
          if (!document.getSelection().isCollapsed) return;
          scrollToNode(targetId);
        });
        const host = li.querySelector(".keyword") || (li.querySelector("a") ? null : li);
        if (!host) return;
        host.classList.add("rail-jump-control");
        host.setAttribute("role", "button");
        host.setAttribute("tabindex", "0");
        host.setAttribute("aria-label", tip || "jump to source");
        if (tip) host.setAttribute("data-tip", tip);
        host.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            scrollToNode(targetId);
          }
        });
      }
      const goalB = makeBlock("goal", "Prove", false);
      const g = st.goal;
      const goalEl = g && g.id != null ? root2.querySelector('[data-nodeid="' + g.id + '"]') : null;
      if (goalEl && g.thm) {
        const summary = document.createElement("div");
        summary.className = "rail-goal-summary rail-jump-row";
        summary.appendChild(numCell(g.num, g.marker));
        const preview = document.createElement("div");
        preview.className = "rail-goal-preview";
        const text = document.createElement("div");
        text.className = "rail-goal-text clamped";
        const cz = goalEl.querySelector(":scope > .hr-content-zone") || goalEl;
        const clone = cloneClean(cz);
        if (goalEl.hasAttribute("data-source-start")) {
          clone.setAttribute("data-source-start", goalEl.getAttribute("data-source-start"));
        }
        clone.querySelectorAll(".hr-label, .construct.let, .construct.assume").forEach((n) => n.remove());
        text.appendChild(clone);
        preview.appendChild(text);
        const toggle3 = document.createElement("button");
        toggle3.type = "button";
        toggle3.className = "rail-goal-toggle";
        toggle3.textContent = "show more";
        toggle3.addEventListener("click", () => {
          const clamped = text.classList.toggle("clamped");
          toggle3.textContent = clamped ? "show more" : "show less";
        });
        preview.appendChild(toggle3);
        summary.appendChild(preview);
        goalB.body.appendChild(summary);
      } else if (goalEl) {
        const gbody = document.createElement("div");
        gbody.className = "rail-goal-body";
        gbody.appendChild(numCell(g.num, g.marker));
        gbody.appendChild(cloneClean(goalEl));
        makeJumpable(gbody, g.id, g.num ? "Go to step " + g.num : "Go to the goal");
        goalB.body.appendChild(gbody);
      } else {
        const plain = document.createElement("span");
        plain.className = "rail-goal-plain";
        plain.textContent = "the main result";
        goalB.body.appendChild(plain);
      }
      panel.appendChild(goalB.block);
      const hyps = (st.hyps || []).map((h) => ({
        el: root2.querySelector('[data-nodeid="' + h.id + '"]'),
        num: h.num,
        id: h.id,
        marker: h.marker
      })).filter((h) => h.el);
      const hypB = makeBlock("hyps", "Assume", false);
      const ul = document.createElement("ul");
      if (hyps.length) {
        for (const h of hyps) {
          const li = document.createElement("li");
          li.appendChild(numCell(h.num, h.marker));
          li.appendChild(cloneClean(h.el));
          const where = h.marker === "section" ? "section " : "step ";
          makeJumpable(li, h.id, h.num ? "Introduced in " + where + h.num : "Jump to source");
          ul.appendChild(li);
        }
      } else {
        const li = document.createElement("li");
        li.className = "rail-hyp-empty";
        li.textContent = "no assumptions yet";
        ul.appendChild(li);
      }
      hypB.body.appendChild(ul);
      panel.appendChild(hypB.block);
      const ctx = (st.context || []).map((c) => ({
        el: root2.querySelector('[data-nodeid="' + c.id + '"]'),
        id: c.id,
        num: c.num,
        marker: c.marker
      })).filter((c) => c.el);
      if (ctx.length) {
        const ctxB = makeBlock("context", "In scope", ctx.length > 4);
        const cul = document.createElement("ul");
        for (const c of ctx) {
          const li = document.createElement("li");
          li.appendChild(numCell(c.num, c.marker));
          li.appendChild(cloneClean(c.el));
          makeJumpable(
            li,
            c.id,
            c.num ? "Introduced in section " + c.num : "Jump to where this is introduced"
          );
          cul.appendChild(li);
        }
        ctxB.body.appendChild(cul);
        panel.appendChild(ctxB.block);
      }
      typesetMath(panel).then(() => reRenderAll(panel));
      createTooltips();
    }
  }

  // rsm/static/focusmode.js
  var endPrevious2 = null;
  var focusEnabled = () => document.documentElement.getAttribute("data-focus-mode") === "on";
  function setup11(root2 = document) {
    if (endPrevious2) endPrevious2();
    endPrevious2 = null;
    drop("focusmode:");
    const rail = root2.querySelector(".proof-rail");
    if (!rail) return;
    endPrevious2 = teardown;
    let active = null;
    function coneOf(graph, startIdx) {
      const prereq = /* @__PURE__ */ new Map();
      for (const e of graph.querySelectorAll(".toc-edge")) {
        if (e.classList.contains("fwd")) continue;
        const f = e.dataset.from;
        if (!prereq.has(f)) prereq.set(f, []);
        prereq.get(f).push(e.dataset.to);
      }
      const seen = /* @__PURE__ */ new Set([String(startIdx)]);
      const stack = [String(startIdx)];
      while (stack.length) {
        for (const to of prereq.get(stack.pop()) || []) {
          if (!seen.has(to)) {
            seen.add(to);
            stack.push(to);
          }
        }
      }
      return seen;
    }
    const stepsOf2 = (proofEl) => [...proofEl.querySelectorAll(".step")];
    function dimRail(graph, cone) {
      for (const n of graph.querySelectorAll(".toc-node")) {
        const lit2 = cone.has(n.dataset.idx);
        n.classList.toggle("focus-lit", lit2);
        n.classList.toggle("focus-faded", !lit2);
      }
      for (const e of graph.querySelectorAll(".toc-edge")) {
        const lit2 = !e.classList.contains("fwd") && cone.has(e.dataset.from) && cone.has(e.dataset.to);
        e.classList.toggle("focus-lit", lit2);
        e.classList.toggle("focus-faded", !lit2);
      }
    }
    const undimRail = (graph) => graph.querySelectorAll(".focus-faded, .focus-lit").forEach((x) => x.classList.remove("focus-faded", "focus-lit"));
    function stepNumber2(st) {
      const el = st && st.querySelector(":scope > .hr-info-zone .step-number");
      return el ? el.textContent.trim() : "";
    }
    let liveRegion2 = null;
    function announce3(msg) {
      if (!liveRegion2) {
        liveRegion2 = document.createElement("div");
        liveRegion2.className = "focus-sr-status";
        liveRegion2.setAttribute("role", "status");
        liveRegion2.setAttribute("aria-live", "polite");
        document.body.appendChild(liveRegion2);
      }
      liveRegion2.textContent = "";
      requestAnimationFrame(() => {
        liveRegion2.textContent = msg;
      });
    }
    function showProofMap() {
      document.dispatchEvent(
        new CustomEvent("rail:show", { detail: { view: "steps", open: true } })
      );
    }
    function onKeydown2(ev) {
      if (ev.key === "Escape") exitFocus();
    }
    let exitBar = null;
    function setExitBar(sel) {
      const num = stepNumber2(sel);
      if (!exitBar) {
        exitBar = document.createElement("div");
        exitBar.className = "proof-focus-exit";
        exitBar.setAttribute("role", "button");
        exitBar.tabIndex = 0;
        exitBar.addEventListener("click", exitFocus);
        exitBar.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            exitFocus();
          }
        });
      }
      exitBar.innerHTML = `<span class="proof-focus-back">\u21A9</span><span>${num ? `Step ${num}` : "Focused"} \xB7 <span class="proof-focus-show-all">Show full proof</span></span>`;
      rail.insertBefore(exitBar, rail.firstChild);
      rail.classList.add("focusing");
    }
    function teardown() {
      if (!active) return;
      document.removeEventListener("keydown", onKeydown2);
      rail.classList.remove("focusing");
      if (exitBar) exitBar.remove();
      withoutPersist(() => {
        active.steps.forEach(
          (st, i) => active.wasCollapsed[i] ? closeHandrail(st) : openHandrail(st)
        );
      });
      undimRail(active.graph);
      active.proofEl.classList.remove("proof-focused");
      active = null;
    }
    function exitFocus() {
      if (!active) return;
      teardown();
      announce3("Full proof restored.");
    }
    function enterFocus(railItem, proofEl, startIdx) {
      const graph = railItem.querySelector(".toc-tree");
      if (!graph) return;
      teardown();
      showProofMap();
      const idx = Number(startIdx);
      const cone = coneOf(graph, idx);
      const steps = stepsOf2(proofEl);
      const wasCollapsed = steps.map((st) => st.classList.contains("hr-collapsed"));
      withoutPersist(() => {
        steps.forEach(
          (st, i) => cone.has(String(i)) ? openHandrail(st) : closeHandrail(st)
        );
      });
      dimRail(graph, cone);
      proofEl.classList.add("proof-focused");
      const sel = steps[idx];
      active = { proofEl, graph, startIdx: String(idx), steps, wasCollapsed };
      setExitBar(sel);
      document.addEventListener("keydown", onKeydown2);
      const deps = steps.filter((_, i) => cone.has(String(i))).length - 1;
      const num = stepNumber2(sel);
      announce3(
        `Focused step ${num || idx + 1}: showing the ${Math.max(deps, 0)} steps it depends on; press Escape to show the full proof.`
      );
      document.dispatchEvent(new CustomEvent("rsm:focus-enter"));
      if (sel) {
        const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        sel.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
      }
    }
    listen(root2, "focus:step", "focusmode:step", (ev) => {
      if (!focusEnabled()) return;
      const step = ev.target.closest && ev.target.closest(".step");
      if (!step) return;
      const proofEl = step.closest(".proof[data-nodeid]");
      if (!proofEl) return;
      const railItem = rail.querySelector(
        `.proof-rail-item[data-proof="${proofEl.dataset.nodeid}"]`
      );
      if (!railItem) return;
      const startIdx = stepsOf2(proofEl).indexOf(step);
      if (startIdx < 0) return;
      enterFocus(railItem, proofEl, startIdx);
    });
    rail.addEventListener("click", (ev) => {
      if (!focusEnabled() || ev.defaultPrevented) return;
      const node = ev.target.closest(".toc-node");
      if (!node) return;
      const railItem = node.closest(".proof-rail-item");
      if (!railItem || railItem.dataset.proof === "toc") return;
      ev.preventDefault();
      if (node.classList.contains("level-0")) return;
      const proofEl = root2.querySelector(`.proof[data-nodeid="${railItem.dataset.proof}"]`);
      if (!proofEl) return;
      enterFocus(railItem, proofEl, node.dataset.idx);
    });
  }

  // rsm/static/reorder.js
  function isDagStep2(stepEl) {
    return !stepEl.closest(".calc");
  }
  function extractModel(railItem) {
    const graph = railItem.querySelector(".toc-tree");
    if (!graph) return null;
    const boxes = [...graph.querySelectorAll("a.toc-node")];
    let proofEl = null;
    for (const n2 of boxes) {
      const href = n2.getAttribute("href") || "";
      if (href.length > 1) {
        const el = document.getElementById(href.slice(1));
        if (el && el.classList.contains("step")) {
          proofEl = el.closest(".proof");
          break;
        }
      }
    }
    if (!proofEl) return null;
    const bodySteps = [...proofEl.querySelectorAll(".step")].filter(isDagStep2);
    const n = bodySteps.length;
    if (!n) return null;
    const boxByIdx = /* @__PURE__ */ new Map();
    for (const node of boxes) boxByIdx.set(Number(node.getAttribute("data-idx")), node);
    const byId = /* @__PURE__ */ new Map();
    const idToId = /* @__PURE__ */ new Map();
    bodySteps.forEach((el, i) => {
      const id = el.dataset.nodeid || "idx-" + i;
      byId.set(id, { id, idx: i, bodyEl: el, boxEl: boxByIdx.get(i) || null, parent: null });
      idToId.set(i, id);
    });
    const deps = [];
    for (const edge of graph.querySelectorAll("path.toc-edge.dep")) {
      const s = Number(edge.getAttribute("data-from"));
      const d = Number(edge.getAttribute("data-to"));
      if (s < n && d < n) deps.push({ src: idToId.get(s), dst: idToId.get(d) });
    }
    for (const step of byId.values()) {
      let anc = step.bodyEl.parentElement;
      while (anc && anc !== proofEl) {
        if (anc.classList.contains("step") && anc.dataset.nodeid && byId.has(anc.dataset.nodeid)) {
          step.parent = anc.dataset.nodeid;
          break;
        }
        anc = anc.parentElement;
      }
    }
    const children = /* @__PURE__ */ new Map();
    for (const step of byId.values()) {
      const key = step.parent || "";
      if (!children.has(key)) children.set(key, []);
      children.get(key).push(step.id);
    }
    for (const arr of children.values()) arr.sort((a, b) => byId.get(a).idx - byId.get(b).idx);
    return { byId, deps, children, graph, proofEl };
  }
  function flatten(children) {
    const out = [];
    const walk2 = (key) => {
      for (const id of children.get(key) || []) {
        out.push(id);
        walk2(id);
      }
    };
    walk2("");
    return out;
  }
  function isValidOrder(model, flat) {
    const pos = new Map(flat.map((id, i) => [id, i]));
    return model.deps.every((e) => pos.get(e.dst) < pos.get(e.src));
  }
  function legalPositions(model, id) {
    const step = model.byId.get(id);
    if (!step) return [];
    const key = step.parent || "";
    const without = (model.children.get(key) || []).filter((x) => x !== id);
    const legal = [];
    for (let p = 0; p <= without.length; p++) {
      const trial = new Map(model.children);
      trial.set(key, [...without.slice(0, p), id, ...without.slice(p)]);
      if (isValidOrder(model, flatten(trial))) legal.push(p);
    }
    return legal;
  }
  function moveTo(model, id, pos) {
    const step = model.byId.get(id);
    const key = step.parent || "";
    const without = (model.children.get(key) || []).filter((x) => x !== id);
    const next = new Map(model.children);
    next.set(key, [...without.slice(0, pos), id, ...without.slice(pos)]);
    return next;
  }
  function applyToBody(model, newChildren) {
    for (const [key, ids] of newChildren) {
      const current = model.children.get(key) || [];
      if (ids.length === current.length && ids.every((id, i) => id === current[i])) continue;
      const els = ids.map((id) => model.byId.get(id).bodyEl);
      if (els.length < 2) continue;
      const container = els[0].parentElement;
      const domOrder = [...els].sort(
        (a, b) => a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1
      );
      const after2 = domOrder[domOrder.length - 1].nextSibling;
      for (const el of els) container.insertBefore(el, after2);
    }
    model.children = newChildren;
  }
  var GRIP = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path stroke="none" d="M0 0h24v24H0z" fill="none"/><path d="M9 5m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M9 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M9 19m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M15 5m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M15 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M15 19m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/></svg>';
  var reorderState = /* @__PURE__ */ new WeakMap();
  var liveRegion = null;
  function announce2(msg) {
    if (!liveRegion) {
      liveRegion = document.createElement("div");
      liveRegion.className = "reorder-sr-status";
      liveRegion.setAttribute("role", "status");
      liveRegion.setAttribute("aria-live", "polite");
      document.body.appendChild(liveRegion);
    }
    liveRegion.textContent = "";
    requestAnimationFrame(() => {
      liveRegion.textContent = msg;
    });
  }
  function setup12(root2 = document) {
    listen(root2, "reorder:toggle", "reorder:toggle", (ev) => {
      const proof = ev.target.closest && ev.target.closest(".proof.hr");
      if (!proof) return;
      if (ev.detail && ev.detail.active) activate(proof);
      else deactivate(proof);
    });
    listen(root2, "keydown", "reorder:escape", (ev) => {
      if (ev.key !== "Escape") return;
      for (const proof of document.querySelectorAll(".proof.reorder-active")) {
        proof.classList.remove("reorder-active");
        deactivate(proof);
      }
    });
  }
  function railItemFor(proof) {
    const id = proof.dataset.nodeid;
    return id ? document.querySelector(`.proof-rail-item[data-proof="${id}"]`) : null;
  }
  function activate(proof) {
    if (reorderState.has(proof)) return;
    const railItem = railItemFor(proof);
    const model = railItem && extractModel(railItem);
    if (!model || model.byId.size < 2) {
      proof.classList.remove("reorder-active");
      return;
    }
    const handles = [];
    for (const step of model.byId.values()) {
      step.bodyEl.dataset.stateIdx = String(step.idx);
      const handle = document.createElement("button");
      handle.type = "button";
      handle.className = "reorder-handle";
      const label2 = step.bodyEl.dataset.menuLabel || "this step";
      handle.setAttribute("aria-label", `Reorder ${label2}`);
      handle.innerHTML = GRIP;
      step.bodyEl.appendChild(handle);
      wireHandle(handle, step.id, proof, model);
      handles.push(handle);
    }
    document.dispatchEvent(new CustomEvent("rail:show", { detail: { view: "steps" } }));
    reorderState.set(proof, { model, handles });
    announce2(`Reorder mode on, ${model.byId.size} steps. Drag a step's handle to reorder it.`);
  }
  function flipMove(model, applyFn) {
    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      applyFn();
      return;
    }
    const els = [...model.byId.values()].map((s) => s.bodyEl);
    const before2 = new Map(els.map((el) => [el, el.getBoundingClientRect().top]));
    applyFn();
    for (const el of els) {
      const dy = before2.get(el) - el.getBoundingClientRect().top;
      if (!dy) continue;
      el.style.transition = "transform 0s";
      el.style.transform = `translateY(${dy}px)`;
      requestAnimationFrame(() => {
        el.style.transition = "transform 220ms cubic-bezier(.2,.7,.3,1)";
        el.style.transform = "";
      });
      el.addEventListener(
        "transitionend",
        () => {
          el.style.transition = "";
          el.style.transform = "";
        },
        { once: true }
      );
    }
  }
  function deactivate(proof) {
    const st = reorderState.get(proof);
    if (!st) return;
    for (const h of st.handles) h.remove();
    reorderState.delete(proof);
    announce2("Reorder mode off.");
  }
  function siblingEls(model, id) {
    const step = model.byId.get(id);
    const key = step.parent || "";
    return (model.children.get(key) || []).filter((x) => x !== id).map((x) => model.byId.get(x).bodyEl);
  }
  function slotUnderPointer(els, y) {
    let slot = 0;
    for (const el of els) {
      const r = el.getBoundingClientRect();
      if (r.top + r.height / 2 < y) slot++;
    }
    return slot;
  }
  function stepNum(model, id) {
    const el = model.byId.get(id).bodyEl.querySelector(":scope > .hr-info-zone .step-number");
    return el ? el.textContent.replace(/[^0-9.]/g, "") : "";
  }
  function subtreeIds(model, id) {
    const out = /* @__PURE__ */ new Set([id]);
    const walk2 = (k) => {
      for (const c of model.children.get(k) || []) {
        out.add(c);
        walk2(c);
      }
    };
    walk2(id);
    return out;
  }
  function blockingEdge(model, id, slot) {
    const step = model.byId.get(id);
    const key = step.parent || "";
    const without = (model.children.get(key) || []).filter((x) => x !== id);
    const trial = new Map(model.children);
    trial.set(key, [...without.slice(0, slot), id, ...without.slice(slot)]);
    const flat = flatten(trial);
    const pos = new Map(flat.map((x, i) => [x, i]));
    const moved = subtreeIds(model, id);
    let best = null;
    for (const e of model.deps) {
      if (pos.get(e.dst) < pos.get(e.src)) continue;
      if (!moved.has(e.src) && !moved.has(e.dst)) continue;
      const gap = Math.abs(pos.get(e.src) - pos.get(e.dst));
      if (!best || gap < best.gap) best = { e, gap };
    }
    return best ? best.e : null;
  }
  function reasonText(model, edge) {
    const src = stepNum(model, edge.src);
    const dst = stepNum(model, edge.dst);
    if (!src || !dst) return "That move breaks a dependency.";
    return `Step ${src} uses Step ${dst}`;
  }
  function wireHandle(handle, id, proof, model) {
    handle.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const step = model.byId.get(id);
      const key = step.parent || "";
      const legal = new Set(legalPositions(model, id));
      const others = siblingEls(model, id);
      const container = step.bodyEl.parentElement;
      const start = (model.children.get(key) || []).indexOf(id);
      const prevPin = model.graph ? model.graph.__pinnedIdx : null;
      let target = start;
      const indicator = document.createElement("div");
      indicator.className = "reorder-indicator";
      const reason = document.createElement("div");
      reason.className = "reorder-reason";
      indicator.appendChild(reason);
      let lastReason = "";
      proof.classList.add("reorder-dragging");
      step.bodyEl.classList.add("reorder-dragged");
      if (model.graph) pinTreeCurrent(model.graph, String(step.idx));
      const place4 = (slot) => {
        if (slot < others.length) container.insertBefore(indicator, others[slot]);
        else container.appendChild(indicator);
      };
      const onMove = (e) => {
        const slot = slotUnderPointer(others, e.clientY);
        place4(slot);
        if (legal.has(slot)) {
          target = slot;
          indicator.classList.remove("illegal");
          reason.textContent = "";
          lastReason = "";
        } else {
          target = start;
          indicator.classList.add("illegal");
          const edge = blockingEdge(model, id, slot);
          const text = edge ? reasonText(model, edge) : "";
          reason.textContent = text;
          lastReason = text;
        }
      };
      const onUp = () => {
        document.removeEventListener("pointermove", onMove);
        document.removeEventListener("pointerup", onUp);
        const rejected = !!lastReason;
        indicator.remove();
        proof.classList.remove("reorder-dragging");
        step.bodyEl.classList.remove("reorder-dragged");
        if (model.graph) pinTreeCurrent(model.graph, prevPin);
        if (target !== start && legal.has(target)) {
          flipMove(model, () => applyToBody(model, moveTo(model, id, target)));
          const sib = model.children.get(key) || [];
          const label2 = step.bodyEl.dataset.menuLabel || "Step";
          announce2(`${label2} moved to position ${sib.indexOf(id) + 1} of ${sib.length}.`);
        } else if (rejected) {
          announce2(`Move blocked: ${lastReason}.`);
        }
      };
      document.addEventListener("pointermove", onMove);
      document.addEventListener("pointerup", onUp);
    });
  }

  // rsm/static/shareview.js
  var SCHEMA = 1;
  function encodeToken(state) {
    const json = JSON.stringify(state);
    const utf8 = new TextEncoder().encode(json);
    let bin = "";
    for (const b of utf8) bin += String.fromCharCode(b);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function decodeToken(token) {
    let s = token.replace(/-/g, "+").replace(/_/g, "/");
    while (s.length % 4) s += "=";
    const bin = atob(s);
    const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
    return JSON.parse(new TextDecoder().decode(bytes));
  }
  var isDagStep3 = (el) => !el.closest(".calc");
  function isShown(el) {
    if (!el.getClientRects().length) return false;
    const up = el.parentElement;
    return !(up && up.closest(".hide, .hr-collapsed"));
  }
  function currentAnchor() {
    let best = null;
    let bestDist = Infinity;
    const vh = window.innerHeight;
    for (const hr of document.querySelectorAll(".manuscript .hr[id]")) {
      if (hr.closest(".rsm-source") || !isShown(hr)) continue;
      const r = hr.getBoundingClientRect();
      if (r.bottom <= 0 || r.top >= vh) continue;
      const key = blockKey(hr);
      if (!key) continue;
      const dist = Math.abs(r.top);
      if (dist < bestDist - 2) {
        best = { key, top: Math.round(r.top) };
        bestDist = dist;
      }
    }
    return best;
  }
  function captureState() {
    const state = { v: SCHEMA };
    const folds = {};
    for (const hr of document.querySelectorAll(".hr")) {
      if (hr.closest(".rsm-source")) continue;
      const key = collapseKey(hr);
      if (!key) continue;
      const def = hr.hasAttribute("data-start-collapsed");
      const cur = hr.classList.contains("hr-collapsed");
      if (cur !== def) folds[key] = cur;
    }
    if (Object.keys(folds).length) state.folds = folds;
    const order = {};
    for (const proof of document.querySelectorAll(".proof[data-nodeid]")) {
      const proofKey = blockKey(proof);
      if (!proofKey) continue;
      const steps = [...proof.querySelectorAll(".step")].filter(isDagStep3);
      if (steps.length < 2) continue;
      if (!steps.some((s) => s.dataset.stateIdx != null)) continue;
      const cur = steps.map((s) => blockKey(s) || "");
      const sorted = [...steps].sort((a, b) => Number(a.dataset.stateIdx) - Number(b.dataset.stateIdx)).map((s) => blockKey(s) || "");
      if (cur.join(",") !== sorted.join(",")) order[proofKey] = cur;
    }
    if (Object.keys(order).length) state.order = order;
    const notation = {};
    try {
      for (const e of listNotation()) {
        if (e.current !== e.default) notation[e.macro] = e.current;
      }
    } catch {
    }
    if (Object.keys(notation).length) state.notation = notation;
    const pins = currentPins().filter((t) => t.startsWith("#")).map((t) => document.getElementById(decodeURIComponent(t.slice(1)))).map((el) => el && blockKey(el)).filter(Boolean);
    if (pins.length) state.pins = pins;
    const anchor = currentAnchor();
    if (anchor) {
      state.anchor = anchor.key;
      state.anchorTop = anchor.top;
    }
    return state;
  }
  function restoreNotation(state) {
    if (!state.notation) return;
    try {
      const macros = getNotationMacros();
      for (const [m, latex] of Object.entries(state.notation)) macros[m] = latex;
    } catch {
    }
  }
  function restoreFolds(state) {
    withoutPersist(() => {
      for (const hr of document.querySelectorAll(".hr")) {
        if (hr.closest(".rsm-source")) continue;
        const key = collapseKey(hr);
        if (!key) continue;
        const target = state.folds && key in state.folds ? state.folds[key] : hr.hasAttribute("data-start-collapsed");
        const cur = hr.classList.contains("hr-collapsed");
        if (target && !cur) closeHandrail(hr);
        else if (!target && cur) openHandrail(hr);
      }
    });
  }
  function restoreOrder(state) {
    if (!state.order) return;
    for (const [proofKey, keys] of Object.entries(state.order)) {
      try {
        const proof = blockByKey(proofKey);
        if (!proof || !Array.isArray(keys)) continue;
        const railItem = document.querySelector(
          `.proof-rail-item[data-proof="${proof.dataset.nodeid}"]`
        );
        if (!railItem) continue;
        const model = extractModel(railItem);
        if (!model) continue;
        const ord = keys.map((k) => blockByKey(k)?.dataset.nodeid);
        const rank = new Map(ord.map((id, i) => [id, i]));
        const at = (id) => rank.has(id) ? rank.get(id) : 1e9;
        const newChildren = new Map(model.children);
        for (const [k, ids] of model.children) {
          newChildren.set(k, [...ids].sort((a, b) => at(a) - at(b)));
        }
        if (!isValidOrder(model, flatten(newChildren))) continue;
        for (const s of model.byId.values()) s.bodyEl.dataset.stateIdx = String(s.idx);
        applyToBody(model, newChildren);
      } catch {
      }
    }
  }
  function restorePins(state) {
    if (!Array.isArray(state.pins)) return;
    for (const key of [...state.pins].reverse()) {
      const el = blockByKey(key);
      if (!el || !el.id) continue;
      try {
        pinTarget("#" + el.id, el, { transient: true });
      } catch {
      }
    }
  }
  function placeAnchor(state) {
    const el = blockByKey(state.anchor);
    if (!el) return;
    const want = Number(state.anchorTop) || 0;
    const d = el.getBoundingClientRect().top - want;
    if (Math.abs(d) > 0.5) window.scrollTo({ top: window.scrollY + d, behavior: "instant" });
  }
  var pendingAnchor = null;
  function placeSharedAnchor() {
    const state = pendingAnchor;
    if (!state || !blockByKey(state.anchor)) return false;
    placeAnchor(state);
    return true;
  }
  function applyState(state) {
    if (!state || state.v !== SCHEMA) {
      launchToast("This shared view was made for a different version.", "error");
      return false;
    }
    restoreFolds(state);
    restoreOrder(state);
    restorePins(state);
    pendingAnchor = state;
    return true;
  }
  function showResetPill() {
    if (document.querySelector(".rsm-shared-pill")) return;
    const pill = document.createElement("div");
    pill.className = "rsm-shared-pill is-visible";
    pill.setAttribute("role", "status");
    pill.setAttribute("aria-live", "polite");
    pill.innerHTML = '<span class="rsm-shared-pill-label">Shared view</span><button type="button" class="rsm-shared-pill-reset">Reset to original</button><button type="button" class="rsm-shared-pill-x" aria-label="Dismiss">\xD7</button>';
    pill.querySelector(".rsm-shared-pill-reset").addEventListener("click", () => {
      window.location.reload();
    });
    pill.querySelector(".rsm-shared-pill-x").addEventListener("click", () => {
      pill.remove();
    });
    carryPaperLook(pill);
    document.body.appendChild(pill);
  }
  function stripViewParam() {
    try {
      const u = new URL(window.location.href);
      if (!u.searchParams.has("view")) return;
      u.searchParams.delete("view");
      window.history.replaceState(null, "", u.pathname + u.search + u.hash);
    } catch {
    }
  }
  function shareUrlForCurrentView() {
    let base;
    try {
      base = window.self !== window.parent ? window.parent.location.href : window.location.href;
    } catch {
      base = window.location.href;
    }
    const u = new URL(base);
    u.hash = "";
    u.searchParams.set("view", encodeToken(captureState()));
    return u.toString();
  }
  async function copyView() {
    try {
      window.focus();
      await navigator.clipboard.writeText(shareUrlForCurrentView());
      launchToast("View link copied: it opens the manuscript arranged the way you have it.", "success");
    } catch {
      launchToast("Could not copy the view link.", "error");
    }
  }
  var shared = null;
  function preload() {
    let token = null;
    try {
      token = new URLSearchParams(window.location.search).get("view");
    } catch {
      token = null;
    }
    if (!token) return;
    let state = null;
    try {
      state = decodeToken(token);
    } catch {
      state = null;
    }
    shared = { state };
    if (state && state.v === SCHEMA) restoreNotation(state);
  }
  function setup13(root2 = document) {
    if (!window.__shareviewWired) {
      window.__shareviewWired = true;
      document.addEventListener("click", (ev) => {
        const btn = ev.target.closest && ev.target.closest(".rail-share-view");
        if (btn) {
          ev.preventDefault();
          copyView();
        }
      });
    }
    if (!shared) return;
    const { state } = shared;
    shared = null;
    let ok = false;
    try {
      ok = state ? applyState(state) : false;
    } catch {
      ok = false;
    }
    stripViewParam();
    if (ok) showResetPill();
  }

  // rsm/static/uitip.js
  var SCOPE = [
    ".rail-strip [data-tip]",
    ".proof-rail [data-tip]",
    ".tooltipster-content .ref-pin[data-tip]",
    ".author-contact[data-tip]"
  ].join(", ");
  var SHOWN_MS = 3e3;
  var wired2 = false;
  function setup14() {
    if (wired2) return;
    if (!document.querySelector(".rail-strip, .proof-rail, .author-contact[data-tip]")) return;
    wired2 = true;
    const tip = document.createElement("div");
    tip.className = "ui-tip";
    tip.id = "rsm-ui-tip";
    tip.setAttribute("role", "tooltip");
    tip.hidden = true;
    carryPaperLook(tip);
    document.body.appendChild(tip);
    let timer = null;
    let owner = null;
    let byFinger = false;
    let holdTimer = null;
    let shownTimer = null;
    let pressed = null;
    function place4(el) {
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
      place4(el);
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
    const eligible = (el) => el && !(el.closest(".rail-strip, .rail-toc-switch") && el.getAttribute("aria-pressed") === "true");
    document.addEventListener("mouseover", (ev) => {
      if (isTouch()) return;
      const el = ev.target.closest && ev.target.closest(SCOPE);
      if (el && eligible(el)) {
        show(el, false);
      } else if (owner) {
        if (!owner.contains(ev.target)) hide();
      } else {
        clearTimeout(timer);
      }
    });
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
    document.addEventListener("pointerdown", (ev) => {
      clearTimeout(holdTimer);
      pressed = null;
      if (!isTouch()) return;
      const el = ev.target.closest && ev.target.closest(SCOPE);
      if (!el || !eligible(el)) return;
      if (ev.pointerType === "touch") pressed = el;
      holdTimer = setTimeout(() => {
        spendPress();
        showByFinger(el);
      }, LONG_PRESS_MS);
    });
    for (const type of ["pointerup", "pointercancel"]) {
      window.addEventListener(type, () => {
        clearTimeout(holdTimer);
        pressed = null;
        if (byFinger) hideSoon();
      }, true);
    }
    document.addEventListener("contextmenu", (ev) => {
      if (pressed && pressed.matches("a[href]") && pressed.contains(ev.target)) ev.preventDefault();
    });
    document.addEventListener("click", (ev) => {
      if (!isTouch() || lastInputWasKey()) return;
      const el = ev.target.closest && ev.target.closest(SCOPE);
      if (!el || !eligible(el) || el.getAttribute("aria-disabled") !== "true") return;
      showByFinger(el);
      hideSoon();
    });
    closesOnTapOutside(() => byFinger ? hide : null);
  }

  // rsm/static/minimap.js
  var REDUCED_MOTION = "(prefers-reduced-motion: reduce)";
  var HOVER_PX = 12;
  var TOUCH_HOVER_PX = 24;
  var NEAR_PX = 8;
  var DRAG_PX = 3;
  var FADE_MS = 1200;
  var NAME_MS = 3e3;
  var DEBOUNCE_MS = 100;
  var READING_KEY2 = "rsm-reading";
  var mm = null;
  var switchObserver = null;
  var place3 = null;
  function setup15(root2 = document, { scroller = null } = {}) {
    if (root2 !== document && !scroller) return;
    const main2 = root2.querySelector("main.manuscriptwrapper");
    if (!main2) return;
    setupMap(main2, scroller);
    if (main2.getAttribute("data-minimap") === "false") return;
    if (mm && (mm.main !== main2 || mm.scroller !== scroller)) unmount();
    place3 = { main: main2, scroller };
    watchReaderSwitch();
    if (!readerTurnedOff()) mount();
  }
  function readerTurnedOff() {
    const attr = document.documentElement.getAttribute("data-reading-minimap");
    if (attr) return attr === "off";
    try {
      const prefs = JSON.parse(localStorage.getItem(READING_KEY2) || "{}") || {};
      return prefs.minimap === "off";
    } catch (e) {
      return false;
    }
  }
  function watchReaderSwitch() {
    if (switchObserver) return;
    switchObserver = new MutationObserver(() => {
      if (readerTurnedOff()) unmount();
      else mount();
    });
    switchObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-reading-minimap"]
    });
  }
  function headingOf(section) {
    return section.querySelector(":scope > .heading.hr .hr-content-zone :is(h1,h2,h3,h4,h5,h6)") || section.querySelector(":scope > :is(h1,h2,h3,h4,h5,h6)") || section.querySelector(":scope > .heading :is(h1,h2,h3,h4,h5,h6)");
  }
  function headingText(section) {
    const h = headingOf(section);
    return h ? h.textContent.replace(/\s+/g, " ").trim() : "";
  }
  var FIGURE_KINDS = { video: "Video", figure: "Figure" };
  function figureKind(fig) {
    return Object.keys(FIGURE_KINDS).find((c) => fig.classList.contains(c));
  }
  function figureLabel(fig) {
    const label2 = fig.querySelector(":scope > figcaption .label");
    const text = label2 ? label2.textContent.replace(/\s+/g, " ").trim().replace(/\.$/, "") : "";
    if (text) return text;
    const word = FIGURE_KINDS[figureKind(fig)];
    const number = fig.getAttribute("data-number");
    return number ? word + " " + number : word;
  }
  function inChrome(el) {
    return !!el.closest(".proof-rail, .rail-strip, .rsm-minimap, .tooltipster-base");
  }
  function outsideTheMap(main2, el) {
    return main2.contains(el) && !el.closest(".rsm-map");
  }
  function laidOut(el) {
    return el.getClientRects().length > 0;
  }
  function viewOf(scroller) {
    if (!scroller) {
      const html = document.documentElement;
      return {
        events: window,
        classed: html,
        scrollTop: () => window.scrollY,
        clientHeight: () => window.innerHeight,
        scrollHeight: () => html.scrollHeight || 1,
        offset: (el) => el.getBoundingClientRect().top + window.scrollY,
        scrollTo: (opts) => window.scrollTo(opts)
      };
    }
    return {
      events: scroller,
      classed: scroller,
      scrollTop: () => scroller.scrollTop,
      clientHeight: () => scroller.clientHeight,
      scrollHeight: () => scroller.scrollHeight || 1,
      offset: (el) => el.getBoundingClientRect().top - scroller.getBoundingClientRect().top - scroller.clientTop + scroller.scrollTop,
      scrollTo: (opts) => scroller.scrollTo(opts)
    };
  }
  function fractionOf(view) {
    const sh = view.scrollHeight();
    return (el) => Math.max(0, Math.min(1, view.offset(el) / sh));
  }
  function collectDots(main2, view) {
    const fraction = fractionOf(view);
    const out = [];
    for (const el of main2.querySelectorAll("[data-minimap-mark]")) {
      if (inChrome(el) || !laidOut(el)) continue;
      out.push({ mark: el.getAttribute("data-minimap-mark"), pos: fraction(el) });
    }
    return out;
  }
  function collectMarks(main2, view) {
    const fraction = fractionOf(view);
    const out = [];
    const sections = [...main2.querySelectorAll("section")].filter(
      (s) => !inChrome(s) && laidOut(s)
    );
    const levelOf = (s) => {
      const c = [...s.classList].find((x) => /^level-\d+$/.test(x));
      return c ? parseInt(c.slice(6), 10) : 2;
    };
    const real = sections.filter((s) => levelOf(s) > 1);
    const top = real.length ? Math.min(...real.map(levelOf)) : 2;
    for (const s of real) {
      out.push({
        el: s,
        type: "section",
        top: levelOf(s) === top,
        label: headingText(s) || "Section",
        pos: fraction(s)
      });
    }
    for (const fig of main2.querySelectorAll("figure[data-nodeid]")) {
      if (!figureKind(fig) || inChrome(fig) || fig.parentElement.closest("figure")) continue;
      if (!laidOut(fig)) continue;
      out.push({ el: fig, type: "figure", label: figureLabel(fig), pos: fraction(fig) });
    }
    out.sort((a, b) => a.pos - b.pos);
    return out;
  }
  function mount() {
    if (mm || !place3 || !place3.main.isConnected) return;
    const { main: main2, scroller } = place3;
    try {
      mm = build(main2, scroller);
    } catch (err) {
      console.error("Mounting the minimap FAILED!", err);
      main2.querySelectorAll(".rsm-minimap").forEach((n) => n.remove());
      mm = null;
      viewOf(scroller).classed.classList.remove("rsm-minimap-on");
    }
  }
  function unmount() {
    if (!mm) return;
    mm.teardown();
    mm = null;
  }
  function build(main2, scroller) {
    const view = viewOf(scroller);
    const motionMql = window.matchMedia(REDUCED_MOTION);
    const nav = document.createElement("nav");
    nav.className = "rsm-minimap";
    nav.setAttribute("aria-label", "Document map");
    nav.innerHTML = '<div class="rsm-minimap-track" aria-hidden="true"><div class="rsm-minimap-box"></div><div class="rsm-minimap-marks"></div><div class="rsm-minimap-dots"></div><div class="rsm-minimap-tip"><span class="rsm-minimap-tip-text"></span></div></div><ul class="rsm-minimap-links"></ul>';
    const track2 = nav.querySelector(".rsm-minimap-track");
    const box = nav.querySelector(".rsm-minimap-box");
    const marksEl = nav.querySelector(".rsm-minimap-marks");
    const dotsEl = nav.querySelector(".rsm-minimap-dots");
    const tip = nav.querySelector(".rsm-minimap-tip");
    const tipText = nav.querySelector(".rsm-minimap-tip-text");
    const list2 = nav.querySelector(".rsm-minimap-links");
    const railStrip = main2.querySelector(":scope > .rail-strip");
    if (railStrip) railStrip.after(nav);
    else main2.prepend(nav);
    let phone = isPhone(nav);
    const phoneWatch = watchPhone(nav, (now) => {
      phone = now;
      armed = -1;
      compute();
    });
    let marks = [];
    let hovered = -1;
    let focused = -1;
    let current = 0;
    let lastJumped = null;
    let drag = null;
    let sleepTimer = null;
    let tipTimer = null;
    let armed = -1;
    let computeTimer = null;
    let frame2 = 0;
    const trackRect = () => track2.getBoundingClientRect();
    const behavior = () => motionMql.matches ? "auto" : "smooth";
    function render(next) {
      const same = next.length === marks.length && next.every((m, i) => m.el === marks[i].el);
      if (same) {
        next.forEach((m, i) => {
          marks[i].pos = m.pos;
          marks[i].label = m.label;
          marks[i].node.style.top = m.pos * 100 + "%";
          if (marks[i].link.textContent !== m.label) marks[i].link.textContent = m.label;
        });
        return;
      }
      const focusedEl = focused >= 0 && marks[focused] ? marks[focused].el : null;
      const currentEl = marks[current] ? marks[current].el : null;
      marksEl.textContent = "";
      list2.textContent = "";
      next.forEach((m, i) => {
        const node = document.createElement("div");
        node.className = "rsm-minimap-mark " + (m.type === "section" ? "mm-section" : "mm-figure") + (m.top ? " mm-top" : "");
        node.style.top = m.pos * 100 + "%";
        marksEl.appendChild(node);
        const li = document.createElement("li");
        const link = document.createElement("a");
        if (m.el.id) link.href = "#" + m.el.id;
        else link.setAttribute("role", "link");
        link.textContent = m.label;
        link.dataset.idx = String(i);
        link.tabIndex = -1;
        li.appendChild(link);
        list2.appendChild(li);
        m.node = node;
        m.link = link;
      });
      marks = next;
      hovered = -1;
      let ci = currentEl ? marks.findIndex((m) => m.el === currentEl) : -1;
      current = ci >= 0 ? ci : 0;
      if (marks[current]) marks[current].link.tabIndex = 0;
      focused = -1;
      if (focusedEl) {
        const fi = marks.findIndex((m) => m.el === focusedEl);
        if (fi >= 0) focusMark(fi);
      }
      paintHover();
    }
    function renderDots(dots) {
      dotsEl.textContent = "";
      for (const d of dots) {
        const node = document.createElement("div");
        node.className = "rsm-minimap-mark mm-dot";
        node.dataset.mark = d.mark;
        node.style.top = d.pos * 100 + "%";
        dotsEl.appendChild(node);
      }
    }
    function compute() {
      const all = collectMarks(main2, view);
      render(phone ? all.filter((m) => m.type === "section" && m.top) : all);
      renderDots(collectDots(main2, view));
      updateViewport();
    }
    function scheduleCompute() {
      clearTimeout(computeTimer);
      computeTimer = setTimeout(compute, DEBOUNCE_MS);
    }
    function updateViewport() {
      frame2 = 0;
      const sh = view.scrollHeight();
      box.style.top = view.scrollTop() / sh * 100 + "%";
      box.style.height = Math.min(1, view.clientHeight() / sh) * 100 + "%";
    }
    function onScroll() {
      if (!frame2) frame2 = requestAnimationFrame(updateViewport);
      if (phone) wake();
    }
    function wake() {
      nav.classList.add("is-awake");
      clearTimeout(sleepTimer);
      sleepTimer = setTimeout(() => {
        sleepTimer = null;
        sleep();
      }, FADE_MS);
    }
    function sleep() {
      if (drag || phone && armed >= 0) return;
      nav.classList.remove("is-awake");
      setHovered(-1);
    }
    function holdName(i) {
      armed = i;
      setHovered(i);
      clearTimeout(tipTimer);
      if (i < 0) return;
      tipTimer = setTimeout(releaseName, NAME_MS);
    }
    function releaseName() {
      clearTimeout(tipTimer);
      armed = -1;
      setHovered(-1);
      if (!sleepTimer) sleep();
    }
    function nearest(y, radius) {
      const h = trackRect().height;
      let best = -1;
      let bestDist = Infinity;
      marks.forEach((m, i) => {
        const d = Math.abs(m.pos * h - y);
        if (d < radius && d < bestDist) {
          best = i;
          bestDist = d;
        }
      });
      return best;
    }
    function showTip(i) {
      if (i < 0 || !marks[i]) {
        tip.classList.remove("is-visible");
        return;
      }
      tipText.textContent = marks[i].label;
      tip.style.top = marks[i].pos * 100 + "%";
      tip.classList.add("is-visible");
    }
    function paintHover() {
      const active = hovered >= 0 ? hovered : focused;
      nav.classList.toggle("has-hovered", active >= 0);
      const h = trackRect().height;
      marks.forEach((m, i) => {
        m.node.classList.toggle("is-hovered", i === active);
        m.node.classList.toggle("is-focused", i === focused);
        const near = active >= 0 && i !== active && Math.abs(m.pos - marks[active].pos) * h < NEAR_PX;
        m.node.classList.toggle("is-near", near);
      });
      showTip(active);
    }
    function setHovered(i) {
      if (i === hovered) return;
      hovered = i;
      paintHover();
    }
    function scrollToY(y, how) {
      const h = trackRect().height || 1;
      const f = Math.max(0, Math.min(1, y / h));
      view.scrollTo({ top: f * view.scrollHeight() - view.clientHeight() / 2, behavior: how });
    }
    function jumpTo2(i) {
      const m = marks[i];
      if (!m) return;
      view.scrollTo({ top: view.offset(m.el) - view.clientHeight() / 2, behavior: behavior() });
      lastJumped = m.el;
    }
    function fingerLike(ev) {
      return ev.pointerType !== "mouse" || isTouch();
    }
    function localY(ev) {
      return ev.clientY - trackRect().top;
    }
    function passing(y) {
      const h = trackRect().height;
      let best = -1;
      marks.forEach((m, i) => {
        if (m.pos * h <= y) best = i;
      });
      return best;
    }
    function onPointerDown(ev) {
      if (ev.button !== 0) return;
      ev.preventDefault();
      try {
        nav.setPointerCapture(ev.pointerId);
      } catch (e) {
      }
      const y = localY(ev);
      const touch = fingerLike(ev);
      const onName = phone && touch && armed >= 0 && !!ev.target.closest(".rsm-minimap-tip");
      drag = { startY: y, moved: false, touch, onName };
      nav.classList.add("is-touching");
      if (phone) wake();
      if (onName) return;
      if (phone && touch) {
        clearTimeout(tipTimer);
        setHovered(nearest(y, Infinity));
      } else if (touch) setHovered(nearest(y, TOUCH_HOVER_PX));
    }
    function onPointerMove(ev) {
      const y = localY(ev);
      if (drag) {
        if (drag.onName) return;
        if (!drag.moved && Math.abs(y - drag.startY) > DRAG_PX) {
          drag.moved = true;
          nav.classList.add("is-dragging");
          setHovered(-1);
        }
        if (drag.moved) {
          scrollToY(y, "instant");
          if (phone && drag.touch) setHovered(passing(y));
        }
        return;
      }
      setHovered(nearest(y, fingerLike(ev) ? TOUCH_HOVER_PX : HOVER_PX));
    }
    function endDrag() {
      drag = null;
      nav.classList.remove("is-touching", "is-dragging");
      if (phone) wake();
    }
    function onPointerUp(ev) {
      if (!drag) return;
      const d = drag;
      const y = localY(ev);
      if (d.onName) {
        const i = armed;
        releaseName();
        jumpTo2(i);
        endDrag();
        return;
      }
      if (phone && d.touch) {
        endDrag();
        if (d.moved) {
          holdName(passing(y));
          return;
        }
        const i = nearest(y, Infinity);
        if (i < 0) scrollToY(y, "instant");
        else if (i === armed) {
          releaseName();
          jumpTo2(i);
        } else holdName(i);
        return;
      }
      if (!d.moved) {
        const i = nearest(y, d.touch ? TOUCH_HOVER_PX : HOVER_PX);
        if (d.touch && i >= 0 && i !== armed) {
          armed = i;
          setHovered(i);
          endDrag();
          clearTimeout(tipTimer);
          tipTimer = setTimeout(() => {
            setHovered(-1);
            armed = -1;
          }, 3e3);
          return;
        }
        armed = -1;
        if (i >= 0) jumpTo2(i);
        else scrollToY(y, "instant");
      } else {
        armed = -1;
      }
      endDrag();
      if (d.touch) {
        clearTimeout(tipTimer);
        tipTimer = setTimeout(() => setHovered(-1), 900);
      }
    }
    function onPointerCancel() {
      if (!drag) return;
      const d = drag;
      endDrag();
      if (phone && d.touch) holdName(armed);
    }
    function onPointerLeave() {
      if (!drag && armed < 0) setHovered(-1);
    }
    function focusMark(i) {
      if (!marks[i]) return;
      if (marks[current]) marks[current].link.tabIndex = -1;
      current = i;
      marks[i].link.tabIndex = 0;
      marks[i].link.focus({ preventScroll: true });
    }
    function onFocusIn(ev) {
      const link = ev.target.closest && ev.target.closest(".rsm-minimap-links a");
      if (!link) return;
      focused = parseInt(link.dataset.idx, 10);
      if (marks[current] && current !== focused) marks[current].link.tabIndex = -1;
      current = focused;
      link.tabIndex = 0;
      paintHover();
    }
    function onFocusOut(ev) {
      if (ev.relatedTarget && nav.contains(ev.relatedTarget)) return;
      focused = -1;
      paintHover();
    }
    function onKeyDown2(ev) {
      if (focused < 0) return;
      const last = marks.length - 1;
      let handled = true;
      switch (ev.key) {
        case "ArrowDown":
        case "ArrowRight":
          focusMark(Math.min(last, focused + 1));
          break;
        case "ArrowUp":
        case "ArrowLeft":
          focusMark(Math.max(0, focused - 1));
          break;
        case "Home":
          focusMark(0);
          break;
        case "End":
          focusMark(last);
          break;
        case " ":
        case "Enter":
          jumpTo2(focused);
          break;
        case "Escape": {
          const target = lastJumped;
          if (target) {
            if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
            target.focus({ preventScroll: true });
          } else document.activeElement.blur();
          break;
        }
        default:
          handled = false;
      }
      if (handled) {
        ev.preventDefault();
        ev.stopPropagation();
      }
    }
    function onLinkClick(ev) {
      const link = ev.target.closest && ev.target.closest(".rsm-minimap-links a");
      if (!link) return;
      ev.preventDefault();
      jumpTo2(parseInt(link.dataset.idx, 10));
    }
    nav.addEventListener("pointerdown", onPointerDown);
    nav.addEventListener("pointermove", onPointerMove);
    nav.addEventListener("pointerup", onPointerUp);
    nav.addEventListener("pointercancel", onPointerCancel);
    nav.addEventListener("pointerleave", onPointerLeave);
    nav.addEventListener("keydown", onKeyDown2);
    nav.addEventListener("focusin", onFocusIn);
    nav.addEventListener("focusout", onFocusOut);
    list2.addEventListener("click", onLinkClick);
    view.events.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", scheduleCompute);
    window.addEventListener("load", scheduleCompute);
    document.addEventListener("rsm:handrail-toggle", scheduleCompute);
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(scheduleCompute) : null;
    if (ro) {
      ro.observe(main2);
      if (!scroller) ro.observe(document.body);
    }
    const mo = new MutationObserver((records) => {
      if (records.some((r) => outsideTheMap(main2, r.target) && !nav.contains(r.target))) {
        scheduleCompute();
      }
    });
    mo.observe(main2, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ["data-minimap-mark"]
    });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => mm && scheduleCompute());
    compute();
    view.classed.classList.add("rsm-minimap-on");
    window.dispatchEvent(new Event("resize"));
    function teardown() {
      clearTimeout(sleepTimer);
      clearTimeout(tipTimer);
      clearTimeout(computeTimer);
      if (frame2) cancelAnimationFrame(frame2);
      view.events.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", scheduleCompute);
      window.removeEventListener("load", scheduleCompute);
      document.removeEventListener("rsm:handrail-toggle", scheduleCompute);
      if (ro) ro.disconnect();
      mo.disconnect();
      phoneWatch.disconnect();
      nav.remove();
      view.classed.classList.remove("rsm-minimap-on");
      window.dispatchEvent(new Event("resize"));
    }
    return { nav, main: main2, scroller, teardown, compute };
  }
  var MAP_FULL = 0.75;
  var MAP_NEARLY_EMPTY = 0.5;
  var map = null;
  function setupMap(main2, scroller) {
    const host = main2.querySelector(".rail-doc-map > .rsm-map");
    if (map && (map.host !== host || map.scroller !== scroller)) {
      map.teardown();
      map = null;
    }
    if (!host || map) return;
    try {
      map = buildMap(host, main2, scroller);
    } catch (err) {
      console.error("Building the map FAILED!", err);
      map = null;
    }
  }
  function rowName(m) {
    const name = document.createElement("span");
    name.className = "rsm-map-name";
    const heading = m.type === "section" ? headingOf(m.el) : null;
    const number = heading && heading.querySelector(":scope > .secnum");
    const title = heading && heading.querySelector(":scope > .sectitle");
    if (title) {
      const words = title.cloneNode(true);
      for (const el of words.querySelectorAll("[id]")) el.removeAttribute("id");
      if (number) {
        const box = document.createElement("span");
        box.className = "toc-num";
        box.textContent = number.textContent;
        const punct = document.createElement("span");
        punct.className = "toc-punct";
        punct.textContent = ". ";
        name.append(box, punct);
      }
      name.append(...words.childNodes);
    } else name.textContent = m.label;
    return name;
  }
  function setShare(step, share) {
    step.style.setProperty("--map-share", share.toFixed(6));
  }
  function mapStep(kind) {
    const step = document.createElement("div");
    step.className = "rsm-map-step " + kind;
    return step;
  }
  function fillColumns(heights, tops, room) {
    const cols = [];
    let cur = [];
    let used = 0;
    heights.forEach((h, i) => {
      if (cur.length && (used + h > room || tops[i] && used > MAP_FULL * room)) {
        cols.push(cur);
        cur = [];
        used = 0;
      }
      cur.push(i);
      used += h;
    });
    if (cur.length) cols.push(cur);
    const sum = (list2) => list2.reduce((acc, i) => acc + heights[i], 0);
    if (cols.length >= 2) {
      const a = cols[cols.length - 2];
      const b = cols[cols.length - 1];
      if (sum(b) < MAP_NEARLY_EMPTY * sum(a)) {
        const both = a.concat(b);
        const total = sum(both);
        let best = a.length;
        let bestDiff = Infinity;
        let run = 0;
        for (let k = 1; k < both.length; k++) {
          run += heights[both[k - 1]];
          if (run > room || total - run > room) continue;
          const diff = Math.abs(2 * run - total);
          if (diff < bestDiff) {
            bestDiff = diff;
            best = k;
          }
        }
        cols.splice(-2, 2, both.slice(0, best), both.slice(best));
      }
    }
    return cols;
  }
  function buildMap(host, main2, scroller) {
    const view = viewOf(scroller);
    const motionMql = window.matchMedia(REDUCED_MOTION);
    host.innerHTML = '<div class="rsm-map-cols"></div><div class="rsm-map-pager is-single"></div>';
    const colsEl = host.querySelector(".rsm-map-cols");
    const pager = host.querySelector(".rsm-map-pager");
    const viewStart = mapStep("rsm-map-view-start");
    const viewEnd = mapStep("rsm-map-view-end");
    let rows = [];
    let dots = [];
    let cols = [];
    let perView = 1;
    let shown = false;
    let page = 0;
    let current = 0;
    let timer = 0;
    let frame2 = 0;
    let pageFrame = 0;
    let followPlace = true;
    const behavior = () => motionMql.matches ? "auto" : "smooth";
    function makeRow(m) {
      const link = document.createElement("a");
      link.className = "rsm-map-row reference " + (m.type === "section" ? "mm-section" : "mm-figure") + (m.top ? " mm-top" : "");
      if (m.el.id) link.href = "#" + m.el.id;
      else link.setAttribute("role", "link");
      link.tabIndex = -1;
      const name = rowName(m);
      link.appendChild(name);
      const step = mapStep("rsm-map-row-step");
      step.appendChild(link);
      return Object.assign({}, m, { link, name, step });
    }
    function makeDot(d) {
      const step = mapStep("rsm-map-dot-step");
      const dot = document.createElement("span");
      dot.className = "rsm-map-dot";
      dot.dataset.mark = d.mark;
      dot.setAttribute("aria-hidden", "true");
      step.appendChild(dot);
      return { pos: d.pos, step };
    }
    function collect() {
      const next = collectMarks(main2, view);
      const same = next.length === rows.length && next.every((m, i) => m.el === rows[i].el);
      if (same) {
        next.forEach((m, i) => {
          rows[i].pos = m.pos;
          const name = rowName(m);
          if (name.innerHTML === rows[i].name.innerHTML) return;
          rows[i].name.replaceWith(name);
          rows[i].name = name;
        });
      } else {
        const currentEl = rows[current] ? rows[current].el : null;
        rows = next.map(makeRow);
        const ci = currentEl ? rows.findIndex((r) => r.el === currentEl) : -1;
        current = ci >= 0 ? ci : 0;
      }
      rows.forEach((r, i) => {
        r.link.tabIndex = i === current ? 0 : -1;
      });
      dots = collectDots(main2, view).map(makeDot);
    }
    function layout() {
      clearTimeout(timer);
      if (!laidOut(host)) {
        shown = false;
        return;
      }
      if (!shown) followPlace = true;
      shown = true;
      const focused = rows.find((r) => r.link === document.activeElement);
      collect();
      colsEl.textContent = "";
      const probe = document.createElement("div");
      probe.className = "rsm-map-col";
      for (const r of rows) probe.appendChild(r.step);
      colsEl.appendChild(probe);
      const per = parseInt(getComputedStyle(colsEl).getPropertyValue("--rsm-map-per-view"), 10);
      perView = per > 0 ? per : 1;
      const room = probe.getBoundingClientRect().height;
      const heights = rows.map(
        (r) => r.link.getBoundingClientRect().height + parseFloat(getComputedStyle(r.link).marginTop)
      );
      probe.remove();
      const groups = rows.length ? fillColumns(heights, rows.map((r) => !!r.top), room) : [];
      cols = groups.map((idx, c) => ({
        el: document.createElement("div"),
        rows: idx.map((i) => rows[i]),
        p0: c === 0 ? 0 : rows[idx[0]].pos,
        p1: c + 1 < groups.length ? rows[groups[c + 1][0]].pos : 1,
        tail: mapStep("rsm-map-tail"),
        items: []
      }));
      dots.forEach((d) => {
        const col = cols.find((c, k) => d.pos < c.p1 || k === cols.length - 1);
        if (col) col.items.push(d);
      });
      for (const col of cols) {
        col.el.className = "rsm-map-col";
        col.items = col.items.concat(col.rows).sort((a, b) => a.pos - b.pos);
        for (const it of col.items) col.el.appendChild(it.step);
        col.el.appendChild(col.tail);
        colsEl.appendChild(col.el);
      }
      createTooltips();
      buildPager();
      placeView();
      if (focused) focused.link.focus({ preventScroll: true });
      if (followPlace) {
        const held = cols.findIndex((c) => c.el.contains(viewStart));
        showPage(Math.floor(Math.max(0, held) / perView), "instant");
      } else showPage(Math.min(page, pageCount() - 1), "instant");
    }
    function scheduleLayout() {
      clearTimeout(timer);
      timer = setTimeout(layout, DEBOUNCE_MS);
    }
    function placeView() {
      frame2 = 0;
      if (!cols.length) return;
      const sh = view.scrollHeight();
      const top = Math.min(1, view.scrollTop() / sh);
      const bottom = Math.min(1, (view.scrollTop() + view.clientHeight()) / sh);
      viewStart.remove();
      viewEnd.remove();
      const last = cols.length - 1;
      const inView = [];
      let inside = false;
      cols.forEach((col, c) => {
        const items2 = col.items.slice();
        const put = (pos, step) => {
          if (pos < col.p0 || pos >= col.p1 && c !== last) return;
          let at = items2.findIndex((it) => it.pos >= pos);
          if (at < 0) at = items2.length;
          items2.splice(at, 0, { pos, step });
        };
        put(top, viewStart);
        put(bottom, viewEnd);
        items2.push({ pos: col.p1, step: col.tail });
        const span = col.p1 - col.p0;
        let prev = col.p0;
        for (let k = items2.length - 1; k >= 0; k--) {
          const step = items2[k].step;
          if (step === viewStart || step === viewEnd) col.el.insertBefore(step, items2[k + 1].step);
        }
        for (const it of items2) {
          setShare(it.step, span > 0 ? Math.max(0, it.pos - prev) / span : 0);
          prev = Math.max(prev, it.pos);
          if (it.step === viewStart) inside = true;
          else if (inside) inView.push(it.step);
          if (it.step === viewEnd) inside = false;
        }
      });
      for (const el of colsEl.querySelectorAll(".rsm-map-step.in-view")) {
        el.classList.remove("in-view", "view-first", "view-last");
      }
      inView.forEach((el) => el.classList.add("in-view"));
      if (inView.length) {
        inView[0].classList.add("view-first");
        inView[inView.length - 1].classList.add("view-last");
      }
    }
    function onScroll() {
      if (shown && !frame2) frame2 = requestAnimationFrame(placeView);
    }
    function pageCount() {
      return Math.max(1, Math.ceil(cols.length / perView));
    }
    function buildPager() {
      pager.textContent = "";
      const n = pageCount();
      pager.classList.toggle("is-single", n < 2);
      for (let k = 0; k < n; k++) {
        const b = document.createElement("button");
        b.type = "button";
        b.tabIndex = -1;
        const first = k * perView + 1;
        const end = Math.min(cols.length, first + perView - 1);
        b.setAttribute("aria-label", first === end ? "Column " + first : "Columns " + first + " to " + end);
        b.addEventListener("click", () => {
          followPlace = false;
          showPage(k, behavior());
        });
        pager.appendChild(b);
      }
      paintPager();
    }
    function paintPager() {
      [...pager.children].forEach((b, k) => b.setAttribute("aria-pressed", String(k === page)));
    }
    function showPage(k, how) {
      if (!cols.length) return;
      page = Math.max(0, Math.min(pageCount() - 1, k));
      paintPager();
      const target = cols[page * perView].el;
      colsEl.scrollTo({ left: target.offsetLeft - cols[0].el.offsetLeft, behavior: how });
    }
    function pageNow() {
      pageFrame = 0;
      if (cols.length <= perView) return;
      const atEnd = colsEl.scrollLeft >= colsEl.scrollWidth - colsEl.clientWidth - 1;
      let next = pageCount() - 1;
      if (!atEnd) {
        const width = cols[perView].el.offsetLeft - cols[0].el.offsetLeft || 1;
        next = Math.round(colsEl.scrollLeft / width);
      }
      if (next !== page) {
        page = next;
        paintPager();
      }
    }
    function onColsScroll() {
      if (!pageFrame) pageFrame = requestAnimationFrame(pageNow);
    }
    function colOf(i) {
      return cols.findIndex((c) => c.rows.includes(rows[i]));
    }
    function focusRow(i) {
      if (!rows[i]) return;
      if (rows[current]) rows[current].link.tabIndex = -1;
      current = i;
      rows[i].link.tabIndex = 0;
      rows[i].link.focus({ preventScroll: true });
      const p = Math.floor(colOf(i) / perView);
      if (p !== page) showPage(p, behavior());
    }
    function jump(r) {
      if (r) view.scrollTo({ top: view.offset(r.el), behavior: behavior() });
    }
    function onKeyDown2(ev) {
      const link = ev.target.closest && ev.target.closest(".rsm-map-row");
      if (!link) return;
      const i = rows.findIndex((r) => r.link === link);
      let handled = true;
      switch (ev.key) {
        case "ArrowDown":
          focusRow(Math.min(rows.length - 1, i + 1));
          break;
        case "ArrowUp":
          focusRow(Math.max(0, i - 1));
          break;
        case "ArrowRight":
        case "ArrowLeft": {
          const p = page + (ev.key === "ArrowRight" ? 1 : -1);
          if (p < 0 || p >= pageCount()) break;
          showPage(p, behavior());
          const col = cols[p * perView];
          if (col && col.rows.length) focusRow(rows.indexOf(col.rows[0]));
          break;
        }
        case "Enter":
          if (link.hasAttribute("href")) handled = false;
          else jump(rows[i]);
          break;
        default:
          handled = false;
      }
      if (handled) {
        ev.preventDefault();
        ev.stopPropagation();
      }
    }
    function onClick3(ev) {
      const link = ev.target.closest && ev.target.closest(".rsm-map-row");
      if (!link || link.hasAttribute("href")) return;
      ev.preventDefault();
      jump(rows.find((r) => r.link === link));
    }
    function onFocusIn(ev) {
      const link = ev.target.closest && ev.target.closest(".rsm-map-row");
      if (!link) return;
      const i = rows.findIndex((r) => r.link === link);
      if (i < 0 || i === current) return;
      if (rows[current]) rows[current].link.tabIndex = -1;
      current = i;
      link.tabIndex = 0;
    }
    const stopFollowing = () => {
      followPlace = false;
    };
    colsEl.addEventListener("wheel", stopFollowing, { passive: true });
    colsEl.addEventListener("pointerdown", stopFollowing);
    host.addEventListener("keydown", stopFollowing);
    host.addEventListener("keydown", onKeyDown2);
    host.addEventListener("click", onClick3);
    host.addEventListener("focusin", onFocusIn);
    colsEl.addEventListener("scroll", onColsScroll, { passive: true });
    view.events.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("load", scheduleLayout);
    document.addEventListener("rsm:handrail-toggle", scheduleLayout);
    const hostRo = new ResizeObserver(() => {
      if (!laidOut(host)) shown = false;
      else if (!shown) layout();
      else scheduleLayout();
    });
    hostRo.observe(host);
    const paperRo = new ResizeObserver(() => {
      if (shown) scheduleLayout();
    });
    paperRo.observe(main2);
    if (!scroller) paperRo.observe(document.body);
    const mo = new MutationObserver((records) => {
      if (shown && records.some((r) => outsideTheMap(main2, r.target) && !inChrome(r.target))) {
        scheduleLayout();
      }
    });
    mo.observe(main2, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ["data-minimap-mark"]
    });
    const onFonts = () => {
      if (shown) scheduleLayout();
    };
    if (document.fonts) document.fonts.addEventListener("loadingdone", onFonts);
    function teardown() {
      clearTimeout(timer);
      if (frame2) cancelAnimationFrame(frame2);
      if (pageFrame) cancelAnimationFrame(pageFrame);
      view.events.removeEventListener("scroll", onScroll);
      window.removeEventListener("load", scheduleLayout);
      document.removeEventListener("rsm:handrail-toggle", scheduleLayout);
      hostRo.disconnect();
      paperRo.disconnect();
      mo.disconnect();
      if (document.fonts) document.fonts.removeEventListener("loadingdone", onFonts);
      host.textContent = "";
    }
    return { host, scroller, teardown };
  }

  // rsm/static/contents.js
  var REDUCED_MOTION2 = "(prefers-reduced-motion: reduce)";
  var stop = null;
  function setup16(root2 = document, { scroller = null } = {}) {
    if (stop) stop();
    stop = null;
    const panel = root2.querySelector("main.manuscriptwrapper .rail-doc-map");
    if (panel) stop = watch2(panel, scroller);
  }
  var laidOut2 = (el) => el.getClientRects().length > 0;
  function watch2(panel, scroller) {
    const main2 = panel.closest("main.manuscriptwrapper");
    const sections = [...main2.querySelectorAll(".manuscript section:not(.level-1)")];
    const list2 = panel.querySelector("ul.contents");
    const graph = panel.querySelector(".toc-tree");
    const rows = [...list2.querySelectorAll("a")];
    const boxes = graph ? [...graph.querySelectorAll("a.toc-node")] : [];
    const motion = window.matchMedia(REDUCED_MOTION2);
    const ends = new AbortController();
    const on = (type, handler) => window.addEventListener(type, handler, {
      capture: true,
      passive: true,
      signal: ends.signal
    });
    function onScreen() {
      const page = scroller ? scroller.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
      const shown2 = sections.filter(laidOut2);
      const tops = shown2.map((s) => s.getBoundingClientRect().top);
      return shown2.filter((s, k) => tops[k] < page.bottom - 1 && !(tops[k + 1] <= page.top + 1)).map((s) => "#" + s.id);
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
    let held = false;
    for (const type of ["wheel", "pointerdown", "keydown"]) {
      on(type, (ev) => {
        held = panel.contains(ev.target);
      });
    }
    function follow2(behavior) {
      const box = rows.filter((a) => a.classList.contains("in-view"));
      if (held || !box.length || !laidOut2(list2)) return;
      const room = panel.getBoundingClientRect();
      const top = box[0].getBoundingClientRect().top;
      const bottom = box[box.length - 1].getBoundingClientRect().bottom;
      if (top >= room.top && bottom <= room.bottom) return;
      const by = bottom - top > room.height ? top - room.top : (top + bottom - room.top - room.bottom) / 2;
      panel.scrollBy({ top: by, behavior });
    }
    let frame2 = 0;
    function update2() {
      if (frame2) return;
      frame2 = requestAnimationFrame(() => {
        frame2 = 0;
        if (laidOut2(panel) && mark()) follow2(motion.matches ? "instant" : "smooth");
      });
    }
    on("scroll", (ev) => {
      if (ev.target !== panel) update2();
    });
    let shown = false;
    const views = new ResizeObserver(() => {
      const now = laidOut2(list2);
      if (laidOut2(panel)) mark();
      if (now && !shown) {
        held = false;
        follow2("instant");
      }
      shown = now;
    });
    views.observe(list2);
    if (graph) views.observe(graph);
    const paper = new ResizeObserver(update2);
    paper.observe(main2);
    function reveal(link) {
      const room = panel.getBoundingClientRect();
      const r = link.getBoundingClientRect();
      panel.scrollBy({
        top: Math.max(0, r.bottom - room.bottom) + Math.min(0, r.top - room.top),
        left: Math.max(0, r.right - room.right) + Math.min(0, r.left - room.left),
        behavior: "instant"
      });
    }
    function walk2(links) {
      const setStop = (link) => links.forEach((a) => {
        a.tabIndex = a === link ? 0 : -1;
      });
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
    walk2(rows);
    walk2(boxes);
    return () => {
      ends.abort();
      views.disconnect();
      paper.disconnect();
      if (frame2) cancelAnimationFrame(frame2);
    };
  }

  // rsm/static/copy.js
  var bound2 = false;
  function setup17() {
    if (bound2) return;
    bound2 = true;
    document.addEventListener("copy", onCopy);
  }
  var CHROME2 = [
    ".hr-collapse-zone",
    ".hr-menu-zone",
    ".hr-border-zone",
    ".hr-spacer-zone",
    ".hr-info-zone",
    ".math-preamble",
    ".stepnum-runin",
    "button",
    "svg",
    "script",
    "style",
    "template",
    "mjx-assistive-mml",
    ".rsm-minimap",
    ".rail-strip",
    ".tooltip-pin",
    ".ref-pin",
    "[aria-hidden='true']"
  ].join(",");
  var BLOCK_DISPLAYS = /* @__PURE__ */ new Set([
    "block",
    "flex",
    "grid",
    "list-item",
    "table",
    "table-row",
    "flow-root"
  ]);
  function inTextField(node) {
    const el = node.nodeType === 1 ? node : node.parentElement;
    return !!(el && el.closest("input, textarea, [contenteditable]:not([contenteditable='false'])"));
  }
  function onCopy(ev) {
    const sel = document.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return;
    const active = document.activeElement;
    if (active && active.matches && active.matches("input, textarea")) return;
    const range = sel.getRangeAt(0);
    if (inTextField(range.commonAncestorContainer)) return;
    let text;
    try {
      text = textOf2(range);
    } catch (err) {
      console.error("Copying as plain text FAILED!", err);
      return;
    }
    if (!text || !ev.clipboardData) return;
    ev.clipboardData.setData("text/plain", text);
    ev.preventDefault();
  }
  function textOf2(range) {
    const out = [];
    const root2 = range.commonAncestorContainer;
    const start = root2.nodeType === 1 ? root2 : root2.parentElement;
    const mathAround = start && start.closest("span.math, div.mathblock");
    if (mathAround) {
      emitMath(mathAround, out);
      return finish(out);
    }
    walk(root2, range, out);
    return finish(out);
  }
  function walk(node, range, out) {
    if (node.nodeType === 3) {
      if (!range.intersectsNode(node)) return;
      let s = node.textContent;
      if (node === range.endContainer) s = s.slice(0, range.endOffset);
      if (node === range.startContainer) s = s.slice(range.startOffset);
      if (s) out.push({ text: s, pre: preformatted(node.parentElement) });
      return;
    }
    if (node.nodeType !== 1) return;
    const el = node;
    if (!range.intersectsNode(el)) return;
    if (el.matches(CHROME2)) return;
    if (getComputedStyle(el).display === "none") return;
    if (el.matches("span.math, div.mathblock")) {
      emitMath(el, out);
      return;
    }
    const block = isBlock3(el);
    if (block) out.push({ brk: true });
    const cell = getComputedStyle(el).display === "table-cell";
    for (const child of el.childNodes) walk(child, range, out);
    if (cell) out.push({ text: "	", pre: true });
    if (block) out.push({ brk: true });
  }
  function isBlock3(el) {
    return BLOCK_DISPLAYS.has(getComputedStyle(el).display);
  }
  function preformatted(el) {
    if (!el) return false;
    const ws = getComputedStyle(el).whiteSpace;
    return ws === "pre" || ws === "pre-wrap" || ws === "break-spaces";
  }
  function emitMath(el, out) {
    const latex = expandNotation(latexOf(el));
    if (el.matches("div.mathblock")) {
      out.push({ brk: true });
      out.push({ text: "$$" + latex + "$$", pre: true });
      out.push({ brk: true });
    } else {
      out.push({ text: "$" + latex + "$", pre: true });
    }
  }
  function latexOf(el) {
    if (el.dataset.latex !== void 0) return el.dataset.latex.trim();
    return el.textContent.trim().replace(/^\\\(|\\\)$/g, "").replace(/^\$\$|\$\$$/g, "").trim();
  }
  function finish(parts) {
    const paras = [];
    let cur = "";
    for (const p of parts) {
      if (p.brk) {
        if (cur.trim()) paras.push(cur);
        cur = "";
      } else if (p.pre) {
        cur += p.text;
      } else {
        cur += p.text.replace(/\s+/g, " ");
      }
    }
    if (cur.trim()) paras.push(cur);
    return paras.map((s) => s.replace(/^[ \t\n]+|[ \t\n]+$/g, "")).filter(Boolean).join("\n\n");
  }
  function expandNotation(latex) {
    const macros = getNotationMacros();
    const names = Object.keys(macros).sort((a, b) => b.length - a.length);
    if (!names.length) return latex;
    for (let pass = 0; pass < 10; pass++) {
      let changed = false;
      for (const name of names) {
        const value = macros[name];
        const n = arity(value);
        let i = 0;
        let res = "";
        while (i < latex.length) {
          const at = latex.indexOf(name, i);
          if (at < 0) break;
          const after2 = latex[at + name.length];
          if (after2 && /[a-zA-Z]/.test(after2)) {
            res += latex.slice(i, at + name.length);
            i = at + name.length;
            continue;
          }
          let j = at + name.length;
          const args = [];
          for (let k = 0; k < n; k++) {
            const a = readArg(latex, j);
            if (!a) break;
            args.push(a.arg);
            j = a.end;
          }
          let body = value;
          args.forEach((a, k) => {
            body = body.split("#" + (k + 1)).join(a);
          });
          const single = /^(\\[a-zA-Z]+|\\.|.)$/.test(body);
          res += latex.slice(i, at) + (single ? body : "{" + body + "}");
          i = j;
          changed = true;
        }
        latex = res + latex.slice(i);
      }
      if (!changed) break;
    }
    return latex;
  }
  function arity(value) {
    const m = value.match(/#[1-9]/g);
    return m ? Math.max(...m.map((s) => +s[1])) : 0;
  }
  function readArg(s, i) {
    while (s[i] === " ") i++;
    if (s[i] === "{") {
      let depth = 0;
      for (let j = i; j < s.length; j++) {
        if (s[j] === "{") depth++;
        else if (s[j] === "}" && --depth === 0) return { arg: s.slice(i + 1, j), end: j + 1 };
      }
      return null;
    }
    if (s[i] === "\\") {
      const m = s.slice(i).match(/^\\[a-zA-Z]+|^\\./);
      return m ? { arg: m[0], end: i + m[0].length } : null;
    }
    return i < s.length ? { arg: s[i], end: i + 1 } : null;
  }

  // rsm/static/captions.js
  var CAPTIONS = ".manuscript :is(figure, .table-wrapper) > figcaption.hr";
  var listening3 = false;
  function setup18(root2 = document) {
    for (const cap of root2.querySelectorAll(CAPTIONS)) {
      cap.classList.add("rsm-cap-linked");
      addMarginItem(cap.parentElement, cap);
    }
    if (listening3) return;
    listening3 = true;
    document.addEventListener("rsm:margin-layout", alignRails);
  }
  function alignRails() {
    for (const cap of document.querySelectorAll("figcaption.rsm-cap-linked")) {
      const block = cap.parentElement.getBoundingClientRect();
      const box = cap.getBoundingClientRect();
      if (!box.height && !box.width) continue;
      cap.style.setProperty("--cap-rail-x", block.left - box.left + "px");
      cap.style.setProperty("--cap-rail-y", block.top - box.top + "px");
      cap.style.setProperty("--cap-rail-h", block.height + "px");
    }
  }

  // rsm/static/onload.js
  window.rsm = Object.assign(window.rsm || {}, {
    renderMath,
    typesetMath,
    // Resolves once all math, including math typeset after the page, is done.
    mathIdle,
    notation: { get: getMacro }
  });
  var calls = Promise.resolve();
  function onload(root2 = null, options = {}) {
    const run = calls.then(() => load2(root2 || document, options));
    calls = run.catch(() => {
    });
    return run.then((first) => first ? revealWhenSettled() : void 0);
  }
  var pageReady = false;
  async function load2(root2, { keys = true, scroller = null, highlights: given } = {}) {
    const first = !pageReady;
    pageReady = true;
    refreshPaperLook();
    try {
      if (first) {
        try {
          preload();
        } catch (err) {
          console.error("Reading the shared view FAILED!", err);
        }
        try {
          redrawMathWhenFontsArrive();
        } catch (err) {
          console.error("Watching for the fonts FAILED!", err);
        }
      }
      if (document.querySelector("span.math, div.mathblock, pre.pseudocode")) {
        try {
          await loadMathJax();
        } catch (err) {
          console.error("Loading MathJax FAILED!", err);
        }
      }
      try {
        await loadPseudocode();
      } catch (err) {
        console.error("Loading pseudocode FAILED!", err);
      }
      try {
        setup7(root2);
      } catch (err) {
        console.error("Setting up authors.js FAILED!", err);
      }
      try {
        setup17();
      } catch (err) {
        console.error("Loading copy.js FAILED!", err);
      }
      try {
        setup8();
        initCollapseButtons(root2);
        collapseInitial(root2);
        restoreCollapse(root2);
      } catch (err) {
        console.error("Loading handrails.js FAILED!", err);
      }
      try {
        setup(root2);
      } catch (err) {
        console.error("Loading tocarcs.js FAILED!", err);
      }
      try {
        setup10(root2);
      } catch (err) {
        console.error("Loading prooftree.js FAILED!", err);
      }
      try {
        setup11(root2);
      } catch (err) {
        console.error("Loading focusmode.js FAILED!", err);
      }
      try {
        setup12(root2);
      } catch (err) {
        console.error("Loading reorder.js FAILED!", err);
      }
      try {
        setup2(root2);
      } catch (err) {
        console.error("Loading deplens.js FAILED!", err);
      }
      try {
        setup3();
      } catch (err) {
        console.error("Loading margin.js FAILED!", err);
      }
      try {
        if (keys) {
          setup9(root2);
        }
      } catch (err) {
        console.error("Loading keyboard.js FAILED!", err);
      }
      if (first) {
        try {
          setupBackPill();
          window.addEventListener("hashchange", () => {
            const id = decodeURIComponent(window.location.hash.slice(1));
            if (!id || id === "top") {
              hideBackPill();
              return;
            }
            const el = revealHashTarget(id);
            if (!el) {
              hideBackPill();
              return;
            }
            showBackPill();
          });
        } catch (err) {
          console.error("Setting up hash-focus FAILED!", err);
        }
      }
      window.__rsmInitialized = true;
      await onrender(root2);
      if (first) {
        try {
          revealHashTarget(decodeURIComponent(window.location.hash.slice(1)));
        } catch (err) {
          console.error("Initial hash reveal FAILED!", err);
        }
      }
      try {
        mountNotationPanel(root2);
        setupSymbolEntry();
        createTooltips();
      } catch (err) {
        console.error("Loading notation panel FAILED!", err);
      }
      if (first) {
        try {
          announceChangedNotation();
        } catch (err) {
          console.error("Announcing changed notation FAILED!", err);
        }
      }
      try {
        setup14();
      } catch (err) {
        console.error("Loading interface tooltips FAILED!", err);
      }
      try {
        setup13(root2);
      } catch (err) {
        console.error("Loading shareview.js FAILED!", err);
      }
      if (first) window.__rsmPlace = placeReaderEarly;
      try {
        setup6(root2, { highlights: given });
      } catch (err) {
        console.error("Loading highlights.js FAILED!", err);
      }
      try {
        setup15(root2, { scroller });
      } catch (err) {
        console.error("Loading minimap.js FAILED!", err);
      }
      try {
        setup16(root2, { scroller });
      } catch (err) {
        console.error("Loading contents.js FAILED!", err);
      }
    } catch (err) {
      console.error("An error occurred during initialization:", err);
    }
    return first;
  }
  var QUIET_MS = 500;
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
  function placeReader() {
    try {
      if (placeSharedAnchor()) return null;
      const id = decodeURIComponent(window.location.hash.slice(1));
      const target = id && id !== "top" ? document.getElementById(id) : null;
      if (target) target.scrollIntoView({ block: "start", behavior: "instant" });
      return target;
    } catch (err) {
      console.error("Placing the reader FAILED!", err);
      return null;
    }
  }
  var READER_INPUT = ["wheel", "touchstart", "pointerdown", "keydown"];
  var readerActed = false;
  var noteReaderInput = () => {
    readerActed = true;
  };
  function placeReaderEarly() {
    placeReader();
    for (const type of READER_INPUT) {
      window.addEventListener(type, noteReaderInput, { capture: true, passive: true });
    }
  }
  async function revealWhenSettled() {
    try {
      await mathIdle();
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
    if (window.__rsmReveal) window.__rsmReveal();
    else window.__rsmShown = true;
    if (target) target.focus({ preventScroll: true });
  }
  var renderInProgress = false;
  async function onrender(root2 = null) {
    if (renderInProgress) {
      return;
    }
    renderInProgress = true;
    if (!root2) root2 = document;
    try {
      try {
        await typesetMath(root2);
      } catch (err) {
        console.error("Math typeset FAILED!", err);
      }
      try {
        const elements = root2.querySelectorAll("pre.pseudocode:not(.rendered)");
        if (elements.length && window.pseudocode) {
          await loadMathJax();
          elements.forEach((el) => {
            const host = el.closest("[data-caption-name]");
            pseudocode.renderElement(el, {
              lineNumber: true,
              noEnd: true
            });
            el.classList.add("rendered");
            const keyword = host && host.querySelector(
              ".ps-algorithm.with-caption > .ps-line:first-child > .ps-keyword"
            );
            if (keyword) keyword.textContent = host.dataset.captionName + " ";
          });
          refreshMathStyles();
        }
      } catch (err) {
        console.error("Pseudocode render FAILED!", err);
      }
      try {
        setup5(root2).catch((err) => console.error("Setting up mathscroll.js FAILED!", err));
      } catch (err) {
        console.error("Setting up mathscroll.js FAILED!", err);
      }
      try {
        setup18(root2);
      } catch (err) {
        console.error("Placing captions FAILED!", err);
      }
      try {
        setup4(root2);
      } catch (err) {
        console.error("Setting up asides FAILED!", err);
      }
      try {
        createTooltips();
      } catch (err) {
        console.error("Loading tooltips FAILED!", err);
      }
    } catch (err) {
      console.error("An error occurred during render:", err);
    } finally {
      renderInProgress = false;
    }
  }
  function revealHashTarget(id) {
    if (!id || id === "top") return null;
    const el = document.getElementById(id);
    if (!el) return null;
    if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1");
    const opened = expandAncestorsTo(el);
    const switched = selectTabsTo(el);
    el.focus({ preventScroll: true });
    highlightTarget(el);
    if (opened || switched) el.scrollIntoView({ block: "center" });
    return el;
  }
  function selectTabsTo(el) {
    const panel = el.closest(".tabs > .tab");
    const radio = panel && document.getElementById(panel.dataset.tab);
    if (!radio || radio.checked) return false;
    radio.checked = true;
    return true;
  }
  var BACK_PILL_HIDE_MS = 8e3;
  var __backPillScroll = null;
  var __backPillTimer = null;
  function setupBackPill() {
    if (document.querySelector(".rsm-back-pill")) return;
    const pill = document.createElement("button");
    pill.type = "button";
    pill.className = "rsm-back-pill";
    pill.setAttribute("aria-label", "Back to where you were");
    pill.innerHTML = '<span class="rsm-back-pill-arrow" aria-hidden="true">\u2190</span> Back';
    pill.addEventListener("click", () => window.history.back());
    pill.addEventListener("pointerenter", clearBackPillTimer);
    pill.addEventListener("focusin", clearBackPillTimer);
    pill.addEventListener("pointerleave", () => startBackPillTimer(pill));
    pill.addEventListener("focusout", () => startBackPillTimer(pill));
    carryPaperLook(pill);
    document.body.appendChild(pill);
  }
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
  return __toCommonJS(onload_exports);
})();
