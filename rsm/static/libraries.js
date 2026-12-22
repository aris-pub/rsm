// libraries.js
//
// Load external libraries dynamically
//

import { notationMacros } from './notation.js';

// The math libraries are pinned and shipped in static/ next to this file, so a
// new upstream release cannot change a published page. The pinned CDN copy is
// only a fallback for hosts that serve this file without the vendored ones.
// The full MathJax component has every TeX extension built in, so no formula
// makes it fetch one. Its fonts sit at MathJax's own relative path beside it,
// so the vendored copy and the CDN copy each find their own fonts.
const MATHJAX_FILE = 'mathjax-3.2.2/tex-chtml-full.js';
const MATHJAX_CDN = 'https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml-full.js';
const PSEUDOCODE_FILE = 'pseudocode-2.4.1.min.js';
const PSEUDOCODE_CDN = 'https://cdn.jsdelivr.net/npm/pseudocode@2.4.1/build/pseudocode.min.js';

// In the esbuild IIFE bundle import.meta is empty and new URL() throws. The
// standalone build inlines the libraries, so that path never needs a URL.
function besideThisFile(name) {
  try {
    return new URL(`./${name}`, import.meta.url).href;
  } catch {
    return null;
  }
}

// Append a classic <script> for each URL in turn until one loads.
function loadScript(urls, parent, attrs = {}) {
  const candidates = urls.filter(Boolean);
  return new Promise((res, rej) => {
    const tryNext = (i) => {
      if (i >= candidates.length) {
        rej(new Error(`could not load ${urls.join(' or ')}`));
        return;
      }
      const script = document.createElement('script');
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

// The html extension gives \class, \cssId, \style and \href. Interactive
// figures and the notation marks need \class. The other three can inject
// links or arbitrary styling, so they are removed, as Temml left them
// untrusted. They then render as undefined commands.
const UNTRUSTED_HTML_MACROS = ['href', 'style', 'cssId'];

// mathscroll.js measures display math again after every render, because a
// render can change how wide an equation is. Math copied into a pin or a
// tooltip is not rendered again, so typesetMath reports those too.
function mathRendered(root) {
  document.dispatchEvent(new CustomEvent('rsm:math-rendered', { detail: { root } }));
}

// A standalone page holds only the MathJax parts in tex-chtml-full.js and
// loads nothing else. These menu items load other parts (the accessibility
// explorer, collapsible math, the SVG renderer) or fetch speech rules from a
// CDN, so a standalone page removes them. Each one sets the menu variable
// named next to it, and that variable's setter is emptied too, so a script
// that sets the variable cannot start the load either.
const STANDALONE_MENU_REMOVED = [
  [['Accessibility', 'Activate'], 'explorer'],
  [['Accessibility', 'Collapsible'], 'collapsible'],
  [['Accessibility', 'Speech', 'A11yLanguage'], 'locale'],
  [['Settings', 'Renderer', 'SVG'], 'renderer'],
];

// MathJax turns these Accessibility items on only through Activate or
// Collapsible Math, so without those two they would always be greyed out.
const STANDALONE_MENU_GREYED = [
  'Speech', 'Highlight', 'Magnification', 'Semantic Info', 'AutoCollapse',
];

// MathJax applies the menu settings saved in localStorage when it starts,
// before the items above are removed. file:// pages share one localStorage,
// so a page built before these items were removed could have saved them.
const MATHJAX_MENU_STORAGE = 'MathJax-Menu-Settings';

function dropSavedStandaloneMenuSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(MATHJAX_MENU_STORAGE) || 'null');
    if (!saved) return;
    for (const [, variable] of STANDALONE_MENU_REMOVED) delete saved[variable];
    if (Object.keys(saved).length) {
      localStorage.setItem(MATHJAX_MENU_STORAGE, JSON.stringify(saved));
    } else {
      localStorage.removeItem(MATHJAX_MENU_STORAGE);
    }
  } catch {
    // No localStorage (or a value that is not JSON): nothing saved to apply.
  }
}

function trimStandaloneMenu(MJ) {
  const menu = MJ.startup.document?.menu?.menu;
  if (!menu) return;
  for (const [path, variable] of STANDALONE_MENU_REMOVED) {
    menu.findID(...path)?.hide();
    const v = menu.pool.lookup(variable);
    if (v) v.setter = () => {};
  }
  const a11y = menu.findID('Accessibility');
  if (!a11y?.submenu) return;
  for (const id of STANDALONE_MENU_GREYED) menu.findID('Accessibility', id)?.hide();
  // The separator lines grouped the removed items, and nothing is left to group.
  const items = a11y.submenu.items;
  for (const item of items) if (item.type === 'rule') item.hide();
  if (items.every((item) => item.isHidden())) a11y.hide();
}

function mathJaxConfig(resolve, reject) {
  return {
    startup: {
      typeset: false,
      ready() {
        const MJ = window.MathJax;
        const html = MJ._?.input?.tex?.MapHandler?.MapHandler?.getMap('html_macros');
        for (const name of UNTRUSTED_HTML_MACROS) html?.remove(name);
        MJ.startup.defaultReady();
        if (typeof window.__rsmMathJax === 'function') trimStandaloneMenu(MJ);
        MJ.startup.promise.then(resolve, reject);
      },
    },
    tex: {
      inlineMath: [['\\(', '\\)']],
      displayMath: [['$$', '$$']],
      processEscapes: false,
      processEnvironments: false,
    },
    // MathJax scales math so its x-height matches the text's (its default),
    // chosen over a fixed size so math reads at the text's size.
    chtml: {
      matchFontHeight: true,
    },
    options: {
      // Runs after MathJax has put its output in the page, on every render,
      // including the re-renders that the MathJax menu starts itself.
      renderActions: {
        rsmRendered: [1000, () => { queueMicrotask(() => mathRendered(document)); }, () => {}, false],
      },
      menuOptions: {
        settings: {
          inTabOrder: false,
        },
      },
    },
  };
}

let mathJaxPromise = null;

// Load MathJax once. The standalone build inlines it as window.__rsmMathJax,
// a function, so it runs only after the config below is in place.
export function loadMathJax() {
  if (mathJaxPromise) return mathJaxPromise;
  mathJaxPromise = new Promise((resolve, reject) => {
    if (window.MathJax?.startup?.promise) {
      window.MathJax.startup.promise.then(resolve, reject);
      return;
    }
    window.MathJax = mathJaxConfig(resolve, reject);
    if (typeof window.__rsmMathJax === 'function') {
      dropSavedStandaloneMenuSettings();
      window.__rsmMathJax();
      return;
    }
    loadScript(
      [besideThisFile(MATHJAX_FILE), MATHJAX_CDN], document.head, { id: 'MathJax-script' }
    ).catch(reject);
  });
  return mathJaxPromise;
}

// MathJax must not run two typeset calls at once, so every render goes
// through this queue.
let mathQueue = Promise.resolve();
function enqueue(task) {
  const run = mathQueue.then(task);
  mathQueue = run.catch(() => {});
  return run;
}

// Renders asked for but not finished. A render joins the queue only once
// MathJax has loaded, so the queue alone can miss one that was just asked for.
let mathPending = 0;
function track(promise) {
  mathPending++;
  return promise.finally(() => { mathPending--; });
}

// Resolves once no math render is pending, including renders asked for while
// waiting (a pinned excerpt or an opened aside typesets after the page does).
export async function mathIdle() {
  for (;;) {
    const q = mathQueue;
    await q;
    await new Promise((r) => setTimeout(r, 0));
    if (q === mathQueue && mathPending === 0) return;
  }
}

// A folder build loads its Google Fonts without making the page wait for them
// (rsm-duk2), and builder.py marks their links with data-rsm-fonts. MathJax
// makes each formula as tall as the x-height of the text font that the page
// has when it draws the formula. So MathJax waits for the fonts before it
// draws, but only until 3 seconds after the page started to load, when the
// pre-paint script in builder.py shows the page anyway. Math drawn before the
// fonts arrive is drawn to the x-height of the fallback font and keeps that
// size, so it is drawn again once they have arrived. A page with no such links
// (a standalone page) never waits.
const FONT_WAIT_MS = 3000;
let fontsArrived = !document.querySelector('link[data-rsm-fonts]');
let fontsPromise = null;
let earlyMath = false;

function noteEarlyMath() {
  if (!fontsArrived) earlyMath = true;
}

// Resolves once the link's stylesheet is in the page, or its load has failed.
// The link's onload attribute turns the preload into a stylesheet, which then
// loads again from the cache. Never resolves while Google does not answer.
function stylesheetSettled(link) {
  return new Promise((resolve) => {
    const check = () => {
      if (link.dataset.rsmFonts === 'failed' || (link.rel === 'stylesheet' && link.sheet)) {
        link.removeEventListener('load', check);
        link.removeEventListener('error', check);
        resolve();
      }
    };
    link.addEventListener('load', check);
    link.addEventListener('error', check);
    check();
  });
}

// The element in the text that is nearest the top of the window, below it, and
// its distance from the top of the window.
function readerPlace() {
  if (window.scrollY <= 0) return null;
  const blocks = document.querySelectorAll(
    '.manuscript :is(p, h1, h2, h3, h4, h5, h6, li, .mathblock, figure, table)'
  );
  for (const el of blocks) {
    const box = el.getBoundingClientRect();
    if (box.top >= 0 && box.height > 0) return { el, top: box.top };
  }
  return null;
}

// Draw again, at the size that the real text font gives, all math drawn
// before the fonts arrived. MathJax measures and draws again the math that it
// has drawn. Pins and tooltips hold copies of drawn math, which MathJax does
// not know about. Each copy is replaced by a copy of the new drawing of the
// formula that it was copied from, as a pin or tooltip made now would hold. The
// math gets new elements, so the reader is kept at the same place, and focus on
// a formula moves to its new element.
function redrawEarlyMath() {
  return track(enqueue(async () => {
    const MJ = window.MathJax;
    const doc = MJ?.startup?.document;
    if (!doc) return;
    const place = readerPlace();
    const focused = document.activeElement?.closest?.('mjx-container')
      ? document.activeElement.closest('span.math, div.mathblock')
      : null;
    const drawn = new Set();
    const byDrawing = new Map();
    for (const item of doc.math) {
      drawn.add(item.typesetRoot);
      if (!byDrawing.has(item.typesetRoot.innerHTML)) {
        byDrawing.set(item.typesetRoot.innerHTML, item);
      }
    }
    const copies = [];
    for (const root of [document, ...closedTooltipContent()]) {
      for (const container of root.querySelectorAll('mjx-container')) {
        const item = drawn.has(container) ? null : byDrawing.get(container.innerHTML);
        if (item) copies.push([container, item]);
      }
    }
    doc.rerender(MJ._.core.MathItem.STATE.METRICS);
    for (const [container, item] of copies) {
      container.replaceWith(item.typesetRoot.cloneNode(true));
    }
    mathRendered(document);
    if (place && place.el.isConnected) {
      window.scrollBy(0, place.el.getBoundingClientRect().top - place.top);
    }
    if (focused && !focused.contains(document.activeElement)) {
      focused.querySelector('mjx-container')?.focus({ preventScroll: true });
    }
  }).catch((err) => {
    console.error('Redrawing math for the arrived fonts FAILED!', err);
  }));
}

// tooltipster keeps the content of a closed tooltip out of the document, so
// document.querySelectorAll does not find the math copied into it.
function closedTooltipContent() {
  const tooltipster = window.jQuery?.tooltipster;
  if (!tooltipster) return [];
  return tooltipster.instances().flatMap((instance) => {
    const content = instance.content();
    if (!content?.jquery) return [];
    return content.toArray().filter((el) => el instanceof Element && !el.isConnected);
  });
}

// Resolves once every font stylesheet is in the page or has failed, and the
// fonts that the page uses have loaded. Never resolves while Google does not
// answer.
function fontsSettle() {
  if (fontsPromise) return fontsPromise;
  const links = [...document.querySelectorAll('link[data-rsm-fonts]')];
  fontsPromise = Promise.all(links.map(stylesheetSettled))
    // The fonts start to load when a layout first needs them.
    .then(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))))
    .then(() => document.fonts?.ready)
    .then(() => {
      fontsArrived = true;
      // When every font stylesheet failed, the fallback fonts stay.
      return links.some((link) => link.dataset.rsmFonts !== 'failed');
    });
  return fontsPromise;
}

// Resolves once the fonts have arrived, or 3 seconds after the page started
// to load, whichever comes first.
function fontsOrLimit() {
  if (fontsArrived) return Promise.resolve();
  const left = FONT_WAIT_MS - performance.now();
  if (left <= 0) return Promise.resolve();
  return Promise.race([fontsSettle(), new Promise((r) => setTimeout(r, left))]);
}

// onload.js calls this before the first render. window.__rsmFontsArrived is
// set once the fonts have arrived and any early math is drawn again, so tests
// can wait for it.
export function redrawMathWhenFontsArrive() {
  fontsSettle()
    .then((anyArrived) => {
      if (earlyMath && anyArrived) {
        earlyMath = false;
        return redrawEarlyMath();
      }
      return null;
    })
    .finally(() => {
      window.__rsmFontsArrived = true;
    });
}

// MathJax keeps a \def from one formula for the next ones, so the notation is
// (re)defined once before a render, not passed per formula as Temml needed.
// One \def per macro, so a broken value cannot take the others down with it.
let definedNotation = null;
function defineNotation() {
  const entries = Object.entries(notationMacros());
  const key = JSON.stringify(entries);
  if (key === definedNotation) return;
  definedNotation = key;
  for (const [name, value] of entries) {
    const params = value.match(/#[1-9]/g);
    const n = params ? Math.max(...params.map((s) => Number(s[1]))) : 0;
    let args = '';
    for (let i = 1; i <= n; i++) args += `#${i}`;
    try {
      window.MathJax.tex2mml(`\\def${name}${args}{${value}}`);
    } catch (err) {
      console.error(`notation ${name}:`, err);
    }
  }
}

// Within one typeset call MathJax compiles all inline math before any display
// math, so a \newcommand in a display preamble would come too late for the
// inline math. Running every preamble first defines its macros for all math.
// A preamble that is not typeset yet has no data-latex, so its source is read
// from its text.
function definePreambles() {
  document.querySelectorAll('.math-preamble').forEach((el) => {
    let src = el.dataset.latex;
    if (src === undefined) {
      const text = el.textContent.trim();
      const inline = text.startsWith('\\(') && text.endsWith('\\)');
      const display = text.startsWith('$$') && text.endsWith('$$');
      if (!inline && !display) return;
      src = text.slice(2, -2);
    }
    try {
      window.MathJax.tex2mml(src);
    } catch (err) {
      console.error('math preamble:', err);
    }
  });
}

// The elements in root that match selector, and root itself if it matches: a
// pinned equation is a div.mathblock.
function within(root, selector) {
  const found = [...root.querySelectorAll(selector)];
  if (root instanceof Element && root.matches(selector)) found.unshift(root);
  return found;
}

// The elements in root that still hold raw \(...\) or $$...$$ source. Each
// keeps its source in data-latex, which notation re-renders and locate use.
// In handrails mode a display block's source sits in its .hr-content-zone.
// Math that uses notation arrives with data-latex already set: its text has
// the notation defaults written out for readers without JS, and data-latex
// keeps the macro calls, which a rebind needs.
function rawMath(root) {
  const targets = [];
  within(root, 'span.math').forEach((el) => {
    const src = el.textContent;
    if (!src.startsWith('\\(') || !src.endsWith('\\)')) return;
    if (el.dataset.latex === undefined) el.dataset.latex = src.slice(2, -2);
    else el.textContent = `\\(${el.dataset.latex}\\)`;
    targets.push(el);
  });
  within(root, 'div.mathblock').forEach((el) => {
    const zone = el.querySelector('.hr-content-zone') || el;
    const src = zone.textContent.trim();
    if (!src.startsWith('$$') || !src.endsWith('$$')) return;
    if (el.dataset.latex === undefined) el.dataset.latex = src.slice(2, -2).trim();
    else zone.textContent = `$$${el.dataset.latex}$$`;
    targets.push(zone);
  });
  return targets;
}

// Typeset the raw math in root. Returns a promise that resolves once the math
// is laid out, so anything that measures the page can wait for it.
// Idempotent: math already typeset no longer holds raw source and is skipped.
export function typesetMath(root = document) {
  const element = root === document ? document.body : root;

  // Studio's editor re-runs onrender on every keystroke, so a math-less
  // document must not load MathJax.
  if (!within(element, 'span.math, div.mathblock').length) return Promise.resolve();

  return track(loadMathJax()
    .then(fontsOrLimit)
    .then(() => enqueue(() => typesetRaw(element)))
    .then(() => {
      mathRendered(element);
    })
    .catch((err) => {
      console.error('MathJax typeset error:', err);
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

// Typeset every math element in root again from its data-latex, so a change
// to the notation reaches math that is already typeset.
export function retypesetMath(root = document) {
  if (!window.MathJax?.typesetPromise) return Promise.resolve();
  const element = root === document ? document.body : root;
  return enqueue(() => {
    const zones = [];
    root.querySelectorAll('span.math[data-latex]').forEach((el) => {
      zones.push([el, `\\(${el.dataset.latex}\\)`]);
    });
    root.querySelectorAll('div.mathblock[data-latex]').forEach((el) => {
      zones.push([el.querySelector('.hr-content-zone') || el, `$$${el.dataset.latex}$$`]);
    });
    window.MathJax.typesetClear(zones.map(([zone]) => zone));
    for (const [zone, src] of zones) zone.textContent = src;
    return typesetRaw(element);
  }).catch((err) => {
    console.error('MathJax re-typeset error:', err);
  });
}

// Render a LaTeX string into el, with the document's notation. For widgets and
// figures that build their own math: rsm.renderMath(latex, el, { display }).
export function renderMath(latex, el, { display = false } = {}) {
  return track(loadMathJax().then(fontsOrLimit).then(() => enqueue(async () => {
    window.MathJax.typesetClear([el]);
    el.textContent = display ? `$$${latex}$$` : `\\(${latex}\\)`;
    noteEarlyMath();
    defineNotation();
    definePreambles();
    await window.MathJax.typesetPromise([el]);
  })));
}

// Math that MathJax converted outside a typeset call (pseudocode.js uses
// MathJax.tex2chtml) has no CSS for its characters until the stylesheet is
// brought up to date.
export function refreshMathStyles() {
  const MJ = window.MathJax;
  if (!MJ?.startup?.output || !MJ.startup.document) return;
  const sheet = MJ.startup.output.styleSheet(MJ.startup.document);
  if (sheet && !sheet.isConnected) document.head.appendChild(sheet);
}

let pseudocodeLoaded = false;
let pseudocodeLoadPromise = null;

// Load pseudocode.js - idempotent, only loads once
// https://github.com/SaswatPadhi/pseudocode.js
export function loadPseudocode() {
  if (pseudocodeLoaded) {
    return Promise.resolve();
  }
  if (pseudocodeLoadPromise) {
    return pseudocodeLoadPromise;
  }

  // The standalone build inlines pseudocode.js, so it is already here.
  if (window.pseudocode) {
    pseudocodeLoaded = true;
    return Promise.resolve();
  }

  pseudocodeLoadPromise = loadScript(
    [besideThisFile(PSEUDOCODE_FILE), PSEUDOCODE_CDN],
    document.body,
    { type: 'text/javascript', id: 'pseudocode-script' },
  ).then(() => {
    pseudocodeLoaded = true;
  });

  return pseudocodeLoadPromise;
}
