// reading.js
//
// The Reading panel's tiles: typeface, size, line height, width, theme and
// map. A tile sets an html data-reading-* attribute, or the theme class, which
// braiid.css reads, and saves the choice in localStorage under rsm-reading.
// prepaint.js applies the saved choices before the first paint. The sidebar
// wires its panel with wireReadingPanel, and a page that shows the panel
// elsewhere, such as Studio's settings, does the same with rsm.reading_panel()
// markup.

const READING_KEY = "rsm-reading";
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
    // Light or Dark forces the color-scheme with one class. System clears
    // both, so the page follows the operating system again.
    el.classList.toggle("dark-theme", value === "dark");
    el.classList.toggle("light-theme", value === "light");
  } else el.setAttribute("data-reading-" + control, value);
}
function syncReadingRow(row, value) {
  for (const o of row.querySelectorAll(".reading-opt")) {
    const on = o.dataset.value === value;
    o.classList.toggle("active", on);
    o.setAttribute("aria-pressed", String(on));
  }
}

export function wireReadingPanel(panel) {
  panel.addEventListener("click", (ev) => {
    const btn = ev.target.closest(".reading-opt");
    if (!btn) return;
    const control = btn.closest(".reading-row").dataset.control;
    // A page can show more than one Reading panel (Studio shows its settings
    // drawer and the preview's own sidebar), so every one shows the choice.
    for (const row of document.querySelectorAll(`.reading-row[data-control="${control}"]`)) {
      syncReadingRow(row, btn.dataset.value);
    }
    applyReading(control, btn.dataset.value);
    const prefs = readReadingPrefs();
    prefs[control] = btn.dataset.value;
    try {
      localStorage.setItem(READING_KEY, JSON.stringify(prefs));
    } catch (e) {
      /* localStorage unavailable: the choice lasts until the page closes */
    }
  });
  // Apply saved prefs (prepaint.js has applied them already) and show the reader's
  // real choice. The theme also honours the older rsm-theme key, and with no
  // stored choice at all it is System.
  const prefs = readReadingPrefs();
  if (!prefs.theme) {
    let legacy = null;
    try {
      legacy = localStorage.getItem("rsm-theme");
    } catch (e) {
      /* ignore */
    }
    if (legacy === "light" || legacy === "dark") prefs.theme = legacy;
  }
  for (const row of panel.querySelectorAll(".reading-row")) {
    const value = prefs[row.dataset.control];
    if (!value || !row.querySelector(`.reading-opt[data-value="${value}"]`)) continue;
    applyReading(row.dataset.control, value);
    syncReadingRow(row, value);
  }
  // With no stored typeface choice the pressed tile shows the manuscript's own
  // face (main carries it as data-typography), and nothing is set on html, so
  // that a page that shows the paper inside its own page keeps its own face.
  // Book's text face is a serif whatever :typography: says.
  if (!prefs.typeface) {
    const main = document.querySelector("main.manuscriptwrapper");
    const book = document.documentElement.getAttribute("data-theme") === "book";
    const serif = book || (main && main.getAttribute("data-typography") === "serif");
    const row = panel.querySelector('.reading-row[data-control="typeface"]');
    if (row) syncReadingRow(row, serif ? "serif" : "sans");
  }
}
