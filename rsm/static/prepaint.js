// prepaint.js
//
// Sets the html classes and attributes that braiid.css keys the first layout
// on, before the first paint, so nothing moves when the reader scripts run. It
// is a classic script loaded in <head> without defer, since a module or a
// deferred script runs only after the page is parsed. With scripting off it
// never runs, and braiid.css keeps the layout that works without scripts.
//
// The builder says which parts apply to the page with data attributes on this
// script's tag. A page that shows RSM inside its own page, such as Studio,
// gets the same classes by loading this file with the same tag.
(function () {
  var script = document.currentScript;
  var on = function (name) { return !!script && script.hasAttribute('data-' + name); };
  var root = document.documentElement;

  // A touch device: no hover, coarse pointer. A page that shows RSM in a frame
  // can set the class itself, to show the touch look on any device.
  if (window.matchMedia('(hover: none) and (pointer: coarse)').matches)
    root.classList.add('touch');

  // braiid.css gives a page without the sidebar the margin column only while
  // this class is set, because margin.js places the items in it.
  root.classList.add('has-margin');

  // Reserves the sidebar's column, which sidebar.js would otherwise reserve
  // only after the first paint.
  if (on('rail')) root.classList.add('has-rail');

  // Hands asides to asides.js (closed on narrow screens, in the margin on wide
  // ones) from the first paint.
  if (on('asides')) root.classList.add('has-asides');

  // Shows the table of contents' list/graph buttons from the first paint.
  if (on('toc-switch')) root.classList.add('has-toc-switch');

  // The reader's saved choices from the sidebar's Reading tab. A control with
  // no stored value sets nothing, so the page keeps its built-in default.
  if (on('reading')) {
    var prefs = {};
    try { prefs = JSON.parse(localStorage.getItem('rsm-reading') || '{}') || {}; } catch (e) {}
    ['typeface', 'size', 'leading', 'measure'].forEach(function (c) {
      if (prefs[c]) root.setAttribute('data-reading-' + c, prefs[c]);
    });
    var theme = prefs.theme || localStorage.getItem('rsm-theme');
    // No stored choice: the page follows the OS through color-scheme.
    if (theme === 'dark') root.classList.add('dark-theme');
    else if (theme === 'light') root.classList.add('light-theme');
  }

  // Hides the page below its title, author block and abstract until onload.js
  // has laid it out and calls __rsmReveal (rsm-hc8). The timeout shows the page
  // if that never happens, after __rsmPlace, which onload.js defines, scrolls
  // to the link's target (rsm-y87).
  if (on('loading')) {
    root.classList.add('rsm-loading');
    window.__rsmReveal = function () {
      if (!root.classList.contains('rsm-loading')) return;
      root.classList.remove('rsm-loading');
      root.classList.add('rsm-revealing');
      setTimeout(function () {
        root.classList.remove('rsm-revealing');
        window.__rsmShown = true;
      }, 400);
    };
    setTimeout(function () {
      if (!root.classList.contains('rsm-loading')) return;
      if (window.__rsmPlace) window.__rsmPlace();
      window.__rsmReveal();
    }, 3000);
  }
})();
