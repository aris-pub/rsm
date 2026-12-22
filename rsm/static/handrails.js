// handrails.js
//
// Basic user interactions, mostly dealing with handrails and their menus.
//

import * as tocarcs from './tocarcs.js';
import { lensConeSizes } from './deplens.js';
import { pinTarget, unpinTarget, isPinned } from './tooltips.js';
import { isTouch, lastInputWasKey, wasLongPress, closesOnTapOutside } from './touch.js';
import { authorBlockOf, isOpen as authorsOpen, setOpen as setAuthorsOpen } from './authors.js';
import { carryPaperLook } from './paperlook.js';

// Blocks a reader can keep open in the sidebar's Pinned view.
const PINNABLE = [
  "paragraph", "mathblock", "theorem", "lemma", "corollary", "example",
  "exercise", "proposition", "problem", "porism", "remark", "definition", "proof",
];

// The block a handrail's Pin acts on: the block itself, or, for a figure or a
// table (whose handrail sits on its caption), the figure or table. Null when
// the menu does not offer Pin.
function pinnableOf(hr) {
  if (hr.id && PINNABLE.some((c) => hr.classList.contains(c))) return hr;
  // An :as-paragraph: figure behaves as a paragraph.
  if (hr.id && hr.matches(".figure.as-paragraph")) return hr;
  if (hr.matches("figcaption")) {
    return hr.closest("figure[id]") || hr.parentElement.querySelector(":scope > .table-scroll > table[id]");
  }
  return null;
}

// The href that a handrail's Pin or Unpin acts on, or null. A block pinned
// from a reference preview (a step, a bibliography entry) offers Unpin in its
// menu even when the menu does not offer Pin for it.
function pinHrefOf(hr) {
  const block = pinnableOf(hr);
  if (block) return "#" + block.id;
  const owner = hr.id ? hr : hr.parentElement;
  const href = owner && owner.id ? "#" + owner.id : null;
  return href && isPinned(href) ? href : null;
}

let singletonMenu = null;
let activeHr = null;

// The highlight of a touch page (isTouch). There a tap on a block highlights
// it, a second tap removes the highlight, and a tap on another block moves it.
// The highlight is the class "active" on one element at a time: braiid.css
// gives a block with the class the look that focus gives a block on a
// computer. On a touch page focus paints nothing, because a tap moves focus
// too and a second tap could not take it away again.
let lit = null;

function setLit(el) {
  if (lit === el) return;
  if (lit) lit.classList.remove("active");
  lit = el;
  if (lit) lit.classList.add("active");
}

// A tap on one of these acts on it only: it does not set, move or remove the
// highlight. A notation symbol is not listed: notation.js stops its click, so
// that click never gets here.
const TAP_TARGETS = [
  "a[href]", "button", "input", "select", "textarea", "label", "summary",
  "[role='button']", "[contenteditable]", "video", "audio", "iframe",
  ".rawhtml", ".aside", ".author-name", ".author-names sup",
].join(", ");

// The fold label of a folded block ("8 steps hidden"). CSS draws it in ::after,
// and on a touch page only that ::after takes taps in these elements
// (braiid.css), so a tap whose target is one of them is a tap on the label.
const FOLD_LABEL =
  ".hr-collapsed > .hr-content-zone[data-fold-label], " +
  ".hr-collapsed > .hr-content-zone > .hr-label[data-fold-label]";

// A block that can have the highlight: one with a handrail in the text. A
// pinned copy and the content of a tooltip are outside .manuscript.
function isBlock(el) {
  return el.matches('.manuscript .hr[tabindex="0"]');
}

// A figure or table that has a caption with a handrail. A tap on its body
// marks the figure or table itself, and braiid.css then shows the rail and
// dots of its caption.
function hasCaptionRail(el) {
  return el.matches(".manuscript figure, .manuscript .table-wrapper") &&
    !!el.querySelector(":scope > figcaption.hr");
}

// The block that a tap on el highlights: the innermost one around el.
function blockAt(el) {
  for (let n = el; n; n = n.parentElement) {
    if (isBlock(n) || hasCaptionRail(n)) return n;
  }
  return null;
}

// The dots that a press or a click is on. On a touch page dots take taps on an
// unseen area that is larger than their drawn box (braiid.css), and the area
// of one block's dots can lie over the drawn box of another block's dots. A
// tap on a drawn box is for those dots.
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

// Whether a press is outside the open menu and the dots that close it.
function outsideMenu(ev) {
  if (!ev.target.closest) return true;
  if (ev.target.closest("#hr-menu-singleton")) return false;
  const dots = dotsAt(ev);
  const hr = dots && dots.closest(".hr");
  return !(hr && dotsGroup(hr).includes(activeHr));
}

// Whether text was selected when the current press began.
let pressHadSelection = false;

// A tap on a touch page that is not on a menu or on dots.
function onTap(ev) {
  const target = ev.target;
  if (!target.closest) return;
  // Only a tap in the text column changes the highlight. A tap on the
  // sidebar, the minimap, a pinned copy, a tooltip or any other part of the
  // interface leaves it where it is.
  if (!target.closest(".manuscript")) return;
  // A long press selects text on a phone.
  if (wasLongPress(ev)) return;
  // A tap made while text is selected only clears the selection. The browser
  // may have cleared it before the click, so the press recorded it. A double
  // click selects a word between the press and the click.
  const selecting = pressHadSelection || !window.getSelection().isCollapsed;
  pressHadSelection = false;
  if (selecting) return;
  if (target.closest(TAP_TARGETS)) return;
  // A tap on a reader's highlight selects the highlight's words and gives
  // its block no band.
  if (target.closest("mark.rsm-hl, .mathblock[data-hl-id]")) return;
  if (target.matches(FOLD_LABEL)) {
    openHandrail(target.closest(".hr"));
    return;
  }
  const block = blockAt(target);
  setLit(block === lit ? null : block);
}

// The block where a jump lands gets the highlight. On a computer the focus
// that onload.js moves there paints it. A jump to a figure or table shows the
// rail of its caption, as focus inside it does on a computer.
export function highlightTarget(el) {
  if (!isTouch()) return;
  const block = el.matches("table") ? el.closest(".table-wrapper") : el;
  setLit(block && (isBlock(block) || hasCaptionRail(block)) ? block : null);
}


// Blocks that share one set of dots (rsm-xvv0). A block shares its dots with
// the block around it when nothing comes before it in that block's content: no
// text and no other element. Only the handrail zones of the blocks in between
// may come first. This follows from the page structure, so no dots are
// measured. The steps of a calc show no dots (braiid.css), so they and the
// blocks in them take no part.
function hasDots(el) {
  return el.classList.contains("hr") &&
    !el.matches(".calc .step, .calc .step *") &&
    !!el.querySelector(":scope > .hr-border-zone > .hr-border-dots");
}

// The block with dots that starts the content of hr, or null.
function firstBlockIn(hr) {
  let el = hr.querySelector(":scope > .hr-content-zone");
  while (el) {
    let next = null;
    for (const node of el.childNodes) {
      if (node.nodeType === Node.TEXT_NODE && node.textContent.trim()) return null;
      if (node.nodeType === Node.ELEMENT_NODE) { next = node; break; }
    }
    if (!next) return null;
    if (hasDots(next)) return next;
    el = next.classList.contains("hr") ? next.querySelector(":scope > .hr-content-zone") : next;
  }
  return null;
}

// The block around hr that has the same dots, or null.
function outerSharer(hr) {
  for (let el = hr.parentElement; el; el = el.parentElement) {
    if (el.classList.contains("hr") && hasDots(el)) return firstBlockIn(el) === hr ? el : null;
  }
  return null;
}

// The blocks that share hr's dots, outermost first. Blocks in a pinned copy
// are left as they are, since pinned copies are to have no menus (rsm-fbgw).
function dotsGroup(hr) {
  if (hr.closest(".rail-pinned") || !hasDots(hr)) return [hr];
  let top = hr;
  for (let up = outerSharer(top); up; up = outerSharer(top)) top = up;
  const group = [top];
  for (let b = firstBlockIn(top); b; b = firstBlockIn(b)) group.push(b);
  return group;
}

// The block around hr that the tree names: the nearest block with a menu
// heading, or the heading of the section around hr. The title (the heading of
// the whole document) is around everything, so the tree leaves it out.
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

// The tree of hr's menu: the blocks around the group, outermost first, then the
// group. `first` is the index of the first block of the group.
function treeOf(hr) {
  const group = dotsGroup(hr).filter((b) => b.getAttribute("data-menu-label"));
  if (!group.length) return { blocks: [], first: 0 };
  const around = [];
  for (let b = blockAround(group[0]); b; b = blockAround(b)) around.unshift(b);
  return { blocks: [...around, ...group], first: around.length };
}

// State of the heading's box. Times are from performance.now().
const TREE_DELAY = 300;
const DOUBLE_CLICK = 400;
let tree = { blocks: [], first: 0 };
let treeOpen = false;
let treeOpenedAt = -Infinity;
let pickedAt = -Infinity;
let restTimer = null;
let treeCloseTimer = null;
let leaveTimer = null;
// After the heading is clicked or Escape closes the box, the pointer may still
// rest on the heading, and that must not open the box again at once.
let noRest = false;
// After a pick with the mouse or a tap, the box under the pointer is gone, so
// the pointer is outside the menu without having left it. The menu stays open
// until the pointer has been in it again, or a press lands outside it.
let awaitEnter = false;
let byKeys = false;

// braiid.css hides the collapse chevron on a touch page (isTouch), so the menu
// carries collapse/expand instead.
let delegationAttached = false;

export function setup() {

  // Event delegation: attach once to document, works across Vue re-renders.
  if (delegationAttached) return;
  delegationAttached = true;

  // Dots click → show singleton menu
  document.addEventListener("click", function (ev) {
    const dots = dotsAt(ev);
    if (dots && dots.closest(".hr")) {
      // Shared dots open the menu of the outermost block, and close the menu
      // of any block that shares them.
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
        const row = ev.target.closest(".hr-menu-tree-row");
        if (row && !row.classList.contains("disabled") && !soonAfterPick()) {
          pick(tree.blocks[Number(row.dataset.index)], keys);
        }
        return;
      }
      if (soonAfterPick()) return;
    }

    // Menu item clicks (delegated on singleton)
    const menuItem = ev.target.closest("[data-role]");
    if (menuItem && menuItem.closest("#hr-menu-singleton")) {
      const role = menuItem.getAttribute("data-role");
      if (menuItem.classList.contains("disabled")) return;
      if (!activeHr) return;
      if (role === "link") copyLink(activeHr);
      else if (role === "code") showSource(activeHr);
      else if (role === "collapse") { toggleHandrail(activeHr); refreshCollapseLabels(activeHr); }
      else if (role === "collapse-all") {
        const withinSubproof = activeHr.classList.contains("step");
        collapseAll(activeHr, withinSubproof);
        refreshCollapseLabels(activeHr);
      }
      else if (role === "static-toggle") toggleStaticView(activeHr, menuItem);
      else if (role === "toc-view") toggleTocView(activeHr, menuItem);
      else if (role === "reorder") toggleReorder(activeHr);
      else if (role === "focus") triggerFocus(activeHr);
      else if (role === "deplens-up") triggerDeplens(activeHr, "up");
      else if (role === "deplens-down") triggerDeplens(activeHr, "down");
      else if (role === "pin") pinBlock(activeHr);
      // With a mouse the menu closes when the pointer leaves it. A finger
      // does not leave, so on a touch page every pick closes the menu.
      if (isTouch() && activeHr) hideMenu();
      return;
    }
    if (ev.target.closest("#hr-menu-singleton")) return;

    // Collapse zone click (left-side toggle)
    const collapseBtn = ev.target.closest(".hr-collapse");
    if (collapseBtn && collapseBtn.closest(".hr-collapse-zone")) {
      toggleHandrail(ev.target);
      return;
    }

    if (isTouch()) onTap(ev);
  });

  // On a touch page the menu closes on a tap outside it, and that tap does
  // nothing else (touch.js).
  closesOnTapOutside((target, press) => (activeHr && outsideMenu(press) ? hideMenu : null));

  // On window, in the capture phase, so that a press that touch.js stops is
  // seen too.
  window.addEventListener("pointerdown", function () {
    pressHadSelection = !window.getSelection().isCollapsed;
  }, true);

  // On a touch page keyboard focus and the tap highlight are one mark: a
  // block that gets focus from the keyboard gets the highlight, and a later
  // tap moves it or removes it.
  document.addEventListener("focusin", function (ev) {
    if (!isTouch() || !lastInputWasKey()) return;
    if (ev.target.matches && isBlock(ev.target)) setLit(ev.target);
  });

  // The docs' Mouse / Touch switch changes the class on an open page. Without
  // html.touch focus paints the highlight again, so a block that kept the
  // class would be a second mark.
  new MutationObserver(() => {
    if (!isTouch()) setLit(null);
  }).observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });

  // Open a folded block from the keyboard. This lives here, not in keyboard.js,
  // so it works on a page that loads onload with keys:false too (Studio does,
  // so that keyboard.js never runs there). Enter or Space acts only when the
  // handrail block ITSELF is focused and currently folded: it opens the block
  // and keeps focus on it. An open block, or focus on an inner control or
  // widget, is left alone, so Enter stays free for the block's menu and typing
  // is never hijacked. Re-folding is done with the fold button (a real button,
  // reachable by Tab). The fold button handles its own Enter/Space natively, so
  // it is excluded here by the "block itself" check.
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" && ev.key !== " " && ev.key !== "Spacebar") return;
    const hr = ev.target;
    if (!hr || !hr.classList || !hr.classList.contains("hr")) return;
    if (!hr.classList.contains("hr-collapsed")) return;
    ev.preventDefault();
    openHandrail(hr);
  });

  // A click on the handrail's controls (collapse chevron, the dots, or any menu
  // item) must not focus (and so visually select) the enclosing handrail.
  // Suppressing the default on mousedown prevents that focus without blurring
  // whatever the reader had focused before.
  document.addEventListener("mousedown", function (ev) {
    if (!ev.target.closest) return;
    if (
      ev.target.closest(".hr-collapse-zone") ||
      ev.target.closest(".hr-border-zone") ||
      ev.target.closest("#hr-menu-singleton")
    ) {
      ev.preventDefault();
      return;
    }
    // An :as-paragraph: block is itself a focusable handrail, unlike a plain
    // figure's body, so a press on its content (a widget in use) would select
    // the whole block. It selects nothing, as in a plain figure. The press keeps
    // its default, so that text in the content can still be selected, but the
    // block is not focusable while the press lands, and is again right after.
    // Nor are the blocks around it, which would otherwise take the focus.
    // A press on a reader's highlight selects the highlight's words
    // (highlights.js), and gives its block no focus band in the same way.
    const zone = ev.target.closest(
      ".as-paragraph > .hr-content-zone, mark.rsm-hl, .mathblock[data-hl-id]",
    );
    if (!zone) return;
    const blocks = [];
    for (let el = zone.closest(".hr[tabindex]"); el; el = el.parentElement.closest(".hr[tabindex]")) {
      blocks.push([el, el.getAttribute("tabindex")]);
      el.removeAttribute("tabindex");
    }
    setTimeout(() => blocks.forEach(([el, tabindex]) => el.setAttribute("tabindex", tabindex)), 0);
  });

  // Mouse leave on singleton menu → hide
  // Use capture on mouseout (which bubbles, unlike mouseleave) and check
  // that relatedTarget is outside the menu before hiding.
  // The box is inside the menu, so moving from the menu to the box does not
  // leave the menu. With the box open, the pointer may be outside both for a
  // moment before the menu closes.
  document.addEventListener("mouseout", function (ev) {
    const menu = ev.target.closest && ev.target.closest("#hr-menu-singleton .hr-menu");
    if (!menu) return;
    if (ev.relatedTarget && menu.contains(ev.relatedTarget)) return;
    // A tap elsewhere sends this event too. On a touch page only a tap closes
    // the menu (see the click listener on window).
    if (isTouch()) return;
    if (awaitEnter) return;
    if (treeOpen) {
      clearTimeout(leaveTimer);
      leaveTimer = setTimeout(hideMenu, TREE_DELAY);
      return;
    }
    hideMenu();
  }, true);

  // The pointer resting on the heading opens the box, and the pointer on a
  // menu item closes it.
  document.addEventListener("mouseover", function (ev) {
    if (!activeHr || !ev.target.closest) return;
    const inMenu = ev.target.closest("#hr-menu-singleton .hr-menu");
    if (!inMenu) return;
    clearTimeout(leaveTimer);
    awaitEnter = false;
    const head = ev.target.closest(".hr-menu-label.hr-menu-trigger");
    if (head) {
      clearTimeout(treeCloseTimer);
      if (!treeOpen && !noRest && !restTimer) {
        restTimer = setTimeout(() => { restTimer = null; openTree(); }, TREE_DELAY);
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

  // With a mouse the menu closes when the pointer leaves it, so a press
  // outside matters only after a pick, when the pointer has not left the menu
  // (see awaitEnter). A press right after a pick is the second click of a
  // double click on a row, and does nothing.
  document.addEventListener("pointerdown", function (ev) {
    if (isTouch()) return;
    if (!activeHr || !awaitEnter || !ev.target.closest) return;
    if (ev.target.closest("#hr-menu-singleton, .hr-border-dots")) return;
    if (soonAfterPick()) return;
    hideMenu();
  }, true);

}


function showMenuFor(hr) {
  if (!singletonMenu) return;
  // Pinned copies have no menus (rsm-fbgw). braiid.css hides their dots, and
  // this stops the "." key.
  if (hr.closest(".rail-pinned")) return;

  // An open menu still has its page position, which would put it off screen
  // when it is placed in another block.
  if (activeHr) hideMenu();
  activeHr = hr;
  hr.classList.add("hr-menu-open");
  configureMenu(hr);

  // Position, then portal to <body>. An open menu can pop into the gutter where
  // the floating proof-rail sits; an ancestor of the handrail (proof/section/
  // figure) establishes a stacking context that paints below that fixed rail, so
  // any z-index on the menu or handrail is trapped beneath it. Escape the trap by
  // reparenting the singleton to <body>: first append it into the handrail's zone
  // so the existing CSS (left/right, offset, touch variants) computes the correct
  // on-screen spot, measure that, then move it to <body> and re-anchor it in page
  // coordinates so it sits above the rail regardless of which ancestor trapped it.
  const zone = hr.querySelector(":scope > .hr-menu-zone");
  if (zone) {
    zone.appendChild(singletonMenu);
    singletonMenu.hidden = false;
    placeMenu();
    portalMenuToBody();
  }
}


// Fill the menu with the items of hr's menu.
function configureMenu(hr) {
  const label = hr.getAttribute("data-menu-label") || "";
  let collapse = hr.getAttribute("data-menu-collapse");
  const collapseAll = hr.getAttribute("data-menu-collapse-all");
  // On touch the per-block collapse chevron is hidden (CSS), so move its action
  // into the menu: any chevron-collapsible block gets a Collapse/Expand item,
  // even if the build did not mark it menu-collapsible. Persist it on the node so
  // refreshCollapseLabels (which re-reads the attribute) keeps the label in sync.
  // Desktop is unaffected: the chevron stays and isTouch() is false.
  if (
    isTouch() &&
    (!collapse || collapse === "disabled") &&
    hr.querySelector(":scope > .hr-collapse-zone .hr-collapse")
  ) {
    collapse = "enabled";
    hr.setAttribute("data-menu-collapse", collapse);
  }
  const link = hr.getAttribute("data-menu-link");
  const code = hr.getAttribute("data-menu-code");

  // Configure label
  const labelEl = singletonMenu.querySelector('[data-role="label"]');
  const labelSep = singletonMenu.querySelector('[data-role="label-sep"]');
  if (labelEl) {
    labelEl.textContent = label;
    labelEl.closest(".hr-menu-label").hidden = !label;
  }
  if (labelSep) labelSep.hidden = !label;

  // Configure collapse items
  configureItem(singletonMenu.querySelector('[data-role="collapse"]'), collapse);
  configureItem(singletonMenu.querySelector('[data-role="collapse-all"]'), collapseAll);

  // Reflect the handrail's collapsed state in the collapse item labels (the
  // per-handrail flip open/closeHandrail used to do was lost in the singleton
  // refactor). Done here on open, and again right after a collapse click.
  refreshCollapseLabels(hr);

  // Show/hide collapse separator based on whether any collapse item is visible
  const collapseSep = singletonMenu.querySelector('[data-role="collapse-sep"]');
  if (collapseSep) {
    const anyCollapse = collapse || collapseAll;
    collapseSep.hidden = !anyCollapse;
  }

  // Pin: only with the sidebar, on blocks a reader can pin. A pinned block
  // offers Unpin instead.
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
  // The build enables the Source item on every handrail, but the element may
  // have no captured source (missing offsets, or no .rsm-source div to slice
  // from). Disable it up front with a reason so a click cannot reach showSource
  // and raise an error toast. The else branch clears any stale hint, since the
  // menu is a singleton reused across handrails.
  const codeEl = singletonMenu.querySelector('[data-role="code"]');
  if (code && code !== "disabled" && !hrHasSource(hr)) {
    configureItem(codeEl, "disabled");
    setDisabledHint(codeEl, "disabled", "no source available");
  } else {
    configureItem(codeEl, code);
    setDisabledHint(codeEl, null, "no source available");
  }

  // Configure static toggle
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

  // Configure TOC view toggle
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

  // Reorder steps: offered on proofs only. It needs a pointer and the wide
  // floating dependency rail (the constraint view), neither of which a phone
  // affords, so on coarse-pointer touch devices it is shown disabled and
  // labeled rather than offered as a broken affordance. On desktop the label
  // flips to reflect the current mode.
  // It also needs the proof's step graph, which only the sidebar holds, so a
  // page built without the sidebar does not offer it.
  const id = hr.dataset.nodeid;
  const isProof = hr.classList.contains("proof") &&
    !!id && !!document.querySelector(`.proof-rail-item[data-proof="${id}"]`);
  const touch = isTouch();
  const reorder = isProof ? (touch ? "disabled" : "true") : null;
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

  // Focus this step: offered on steps only, and only when the document ships the
  // floating proof rail (focus mode folds the proof against the rail's
  // dependency map; without a rail there is nothing to fold against, so the item
  // would be a dead affordance). A step inside a :calc: chain is not a node in
  // that map (it reads as one step, like reorder's isDagStep), so it has no cone
  // to focus and is excluded. focusmode.js does the work on the dispatched event;
  // here we just gate visibility.
  const isStep = hr.classList.contains("step") && !hr.closest(".calc");
  const hasRail = !!document.querySelector(".proof-rail");
  // Focus mode is opt-in while under development (potf-i4g): only offer the item
  // when the document sets <html data-focus-mode="on">. The submission paper does
  // not, so the item never appears there. Mirrors the guard in focusmode.js.
  const focusOn = document.documentElement.getAttribute("data-focus-mode") === "on";
  const focus = isStep && hasRail && focusOn ? "true" : null;
  const focusEl = singletonMenu.querySelector('[data-role="focus"]');
  const focusSep = singletonMenu.querySelector('[data-role="focus-sep"]');
  configureItem(focusEl, focus);
  if (focusSep) focusSep.hidden = !focus;

  // Dependency lens: on a proof step OR a named result (theorem/lemma/...),
  // offer "What does this rest on?" (its upstream cone) and "What rests on
  // this?" (its downstream cone). Each is offered only when that cone is
  // non-empty so it is never a dead affordance. deplens.js reads the per-proof
  // step graph for steps and an aggregated result graph for results; both need
  // the floating rail, so the items only appear when the rail is present.
  const isResult =
    !!hr.id &&
    (hr.classList.contains("theorem") ||
      hr.classList.contains("lemma") ||
      hr.classList.contains("corollary") ||
      hr.classList.contains("proposition")) &&
    !hr.classList.contains("definition");
  let lensUp = null;
  let lensDown = null;
  if ((isStep || isResult) && document.querySelector(".proof-rail")) {
    const sizes = lensConeSizes(hr);
    // Always offer both directions; DISABLE (rather than hide) the one whose
    // cone is empty, with a tooltip that says why, so the pair is discoverable
    // and a missing direction is explained instead of silently absent.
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
    isStep
      ? "This step depends on nothing earlier in the proof."
      : "This result depends on no other result.",
  );
  setDisabledHint(
    lensDownEl,
    lensDown,
    isStep
      ? "Nothing else in the proof uses this step."
      : "No other result uses this one.",
  );
  if (lensSep) lensSep.hidden = !(lensUp || lensDown);

  configureHeading(hr, label);
}


// The heading opens the tree when the block has a block around it or shares
// its dots. The names of all blocks that share the dots sit in the heading,
// hidden, so that the menu keeps one width whichever of them it shows.
function configureHeading(hr, label) {
  const head = singletonMenu.querySelector(".hr-menu-label");
  const names = singletonMenu.querySelector(".hr-menu-label-names");
  const box = singletonMenu.querySelector('[data-role="tree"]');
  if (!head || !names || !box) return;
  closeTree();
  names.querySelectorAll(".hr-menu-name").forEach((n) => n.remove());
  tree = label ? treeOf(hr) : { blocks: [], first: 0 };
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
  const row = document.createElement("div");
  row.className = "hr-menu-item hr-menu-tree-row";
  row.dataset.index = index;
  row.dataset.level = index;
  const text = document.createElement("span");
  text.className = "hr-menu-item-text";
  text.textContent = block.getAttribute("data-menu-label");
  row.append(text);
  if (index < tree.first) {
    row.classList.add("disabled");
    row.setAttribute("aria-disabled", "true");
  } else if (block === activeHr) {
    row.classList.add("current");
    row.setAttribute("aria-current", "true");
  }
  return row;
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


// The box sits right of the menu. Without room there it goes to the side with
// more room, and names wrap if it fits on neither. It moves up when it would
// pass the bottom of the window. Only classes are set here: braiid.css places
// the box.
function placeTree(box) {
  const menu = menuPopup().getBoundingClientRect();
  const width = box.getBoundingClientRect().width;
  const right = document.documentElement.clientWidth - menu.right;
  const left = menu.left;
  box.classList.toggle("hr-menu-tree-left", width > right && left > right);
  box.classList.toggle("hr-menu-tree-narrow", width > Math.max(left, right));
  box.classList.toggle("hr-menu-tree-up", box.getBoundingClientRect().bottom > window.innerHeight);
}


export function closeTree() {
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


export function treeIsOpen() {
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


// Turn the menu into the menu of another block that shares the dots. The menu
// stays where it is. Picked from the keys, the block takes the focus, so the
// keys act on the block whose menu is shown.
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


// Run a menu row from the keyboard, as a click on it would.
export function activateFromKeys(el) {
  byKeys = true;
  try { el.click(); } finally { byKeys = false; }
}


// Toggle a proof into or out of reorder mode. reorder.js (set up in onload)
// listens for the dispatched event and adds/removes the drag handles.
function toggleReorder(hr) {
  const active = hr.classList.toggle("reorder-active");
  hideMenu();
  hr.dispatchEvent(
    new CustomEvent("reorder:toggle", { bubbles: true, detail: { active } })
  );
}


// Enter focus mode on a step. focusmode.js (set up in onload) listens for the
// dispatched event, finds the step's proof and rail map, and folds the proof to
// this step's prerequisite cone. Mirrors toggleReorder's menu->event handoff.
// Keep this block open in the sidebar's Pinned view, or take it out.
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


// Light a step's dependency cone in the given direction ("up" = what it rests
// on, "down" = what rests on it). deplens.js (set up in onload) listens for the
// dispatched event and marks the body + rail. Mirrors triggerFocus.
function triggerDeplens(hr, direction) {
  hideMenu();
  hr.dispatchEvent(
    new CustomEvent("deplens:show", { bubbles: true, detail: { direction } })
  );
}


// The menu opens upward from its dots when it would pass the bottom of the
// visible page, unless it would then pass the top of the window. On a phone
// the bottom bar covers the foot of the window. Only a class is set here:
// braiid.css places the menu.
function placeMenu() {
  const popup = menuPopup();
  if (!popup) return;
  popup.classList.remove("hr-menu-up");
  const bar = document.documentElement.classList.contains("rail-phone")
    ? document.querySelector(".rail-strip")
    : null;
  const barBox = bar && bar.getBoundingClientRect();
  const floor = barBox && barBox.height ? barBox.top : window.innerHeight;
  if (popup.getBoundingClientRect().bottom <= floor) return;
  popup.classList.add("hr-menu-up");
  if (popup.getBoundingClientRect().top < 0) popup.classList.remove("hr-menu-up");
}


// The inner popup, whose computed rect we capture when portaling to <body>.
function menuPopup() {
  return singletonMenu && singletonMenu.querySelector(".hr-menu");
}


// Re-anchor the menu's CSS-computed screen position as page coordinates on
// <body>, escaping every ancestor stacking context. Called only with the menu
// already laid out inside its handrail zone (so the rect is meaningful).
function portalMenuToBody() {
  const popup = menuPopup();
  if (!popup) return;
  const rect = popup.getBoundingClientRect();
  carryPaperLook(singletonMenu);
  document.body.appendChild(singletonMenu);
  singletonMenu.classList.add("hr-menu-portaled");
  // The inner popup is normally position:relative inside the zone. Re-anchor it as
  // position:absolute in PAGE coordinates (viewport rect + scroll offset) on the
  // body: this keeps it where it opened, scrolls with the page like the in-flow
  // menu did, and -- being a body child rather than nested in the handrail -- sits
  // in the root stacking context, above the fixed rail. (Fixed positioning would
  // also escape the trap but pins to the viewport: a menu opened near the bottom
  // edge would then stay off-screen and unreachable.)
  popup.style.position = "absolute";
  popup.style.left = `${rect.left + window.scrollX}px`;
  popup.style.top = `${rect.top + window.scrollY}px`;
}


// A disabled menu item explains its absence on hover (via our tooltip system,
// keyed off data-tooltip in tooltips.js) and to assistive tech (aria-disabled,
// plus the reason folded into the accessible name). An enabled item carries
// none of these. Used for the dependency-lens items and the Source item.
function setDisabledHint(el, value, disabledText) {
  if (!el) return;
  if (value === "disabled") {
    el.setAttribute("data-tooltip", disabledText);
    el.setAttribute("aria-disabled", "true");
    const label = el.querySelector(".hr-menu-item-text");
    el.setAttribute(
      "aria-label",
      `${label ? label.textContent.trim() + " " : ""}(unavailable: ${disabledText})`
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


// Set a collapse menu item's label, icon class, and icon href from state. opts
// is {collapse: [text, iconClass, href], expand: [text, iconClass, href]}; the
// icon class also drives collapseAll's toggle direction, so keep it in sync.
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


// Sync both collapse item labels to hr's current state. Called on menu open and
// again right after a collapse action, so the open menu updates in place.
function refreshCollapseLabels(hr) {
  if (!singletonMenu || !hr) return;
  const collapse = hr.getAttribute("data-menu-collapse");
  if (collapse && collapse !== "disabled") {
    syncCollapseLabel(
      singletonMenu.querySelector('[data-role="collapse"]'),
      isFolded(hr),
      { collapse: ["Collapse", "collapse", "#hr-icon-collapse"],
        expand: ["Expand", "expand", "#hr-icon-expand"] },
    );
  }
  const collapseAll = hr.getAttribute("data-menu-collapse-all");
  if (collapseAll && collapseAll !== "disabled") {
    syncCollapseLabel(
      singletonMenu.querySelector('[data-role="collapse-all"]'),
      allSubstepsCollapsed(hr),
      { collapse: ["Collapse all", "collapse-all", "#hr-icon-collapse-all"],
        expand: ["Expand all", "expand-all", "#hr-icon-expand-all"] },
    );
  }
}


// Whether every collapsible sub-step under hr is currently collapsed. Mirrors
// the query collapseAll() uses so the label matches what the action would do.
function allSubstepsCollapsed(hr) {
  const withinSubproof = hr.classList.contains("step");
  const qry = withinSubproof
    ? ":scope > .hr-content-zone > .subproof > .hr-content-zone > .step:has(.subproof)"
    : ":scope > .hr-content-zone > .step:has(.subproof)";
  const steps = hr.querySelectorAll(qry);
  if (steps.length === 0) return false;
  return Array.from(steps).every((s) => s.classList.contains("hr-collapsed"));
}


function hideMenu() {
  if (!singletonMenu) return;
  singletonMenu.hidden = true;
  // Undo the portal: drop the inline absolute coordinates and the marker class so
  // the next open re-measures from a clean state inside the handrail zone.
  singletonMenu.classList.remove("hr-menu-portaled");
  const popup = menuPopup();
  if (popup) {
    popup.style.position = "";
    popup.style.left = "";
    popup.style.top = "";
  }
  singletonMenu.querySelectorAll(".active").forEach(it => it.classList.remove("active"));
  closeTree();
  clearTimeout(leaveTimer);
  awaitEnter = false;
  noRest = false;
  if (activeHr) {
    activeHr.classList.remove("hr-menu-open");
  }
  // Return the (now hidden) singleton to its build-time home in the manuscript,
  // rather than leaving it parented to <body>, so it stays a single element
  // inside the manuscript subtree (where clone/strip passes and re-renders expect
  // it) instead of an orphan on <body>.
  const home = document.querySelector(".manuscriptwrapper");
  if (home && singletonMenu.parentElement !== home) home.appendChild(singletonMenu);
  activeHr = null;
}


// Toggle the singleton menu for a handrail, mirroring a click on its dots. Used
// by the "." keyboard shortcut, which must drive the singleton rather than the
// old per-handrail menu-zone (empty until the singleton is moved into it).
export function toggleMenuFor(hr) {
  if (!hr || !hr.classList || !hr.classList.contains("hr")) return;
  if (activeHr === hr) {
    hideMenu();
  } else {
    singletonMenu = document.getElementById("hr-menu-singleton");
    showMenuFor(hr);
  }
}


// Close the open menu, if any (used by the Escape shortcut). With the box of
// the heading open, close only the box.
export function closeMenu() {
  if (treeOpen) {
    closeTree();
    noRest = true;
    return;
  }
  if (activeHr) hideMenu();
}


// Whether a menu is currently open on hr (its zone holds the singleton).
export function menuOpenOn(hr) {
  return !!hr && activeHr === hr;
}


// The author block's handrail does not fold its content: its chevron switches
// the block between closed and open (authors.js), and setFoldIcon turns the
// chevron to show the state.
function isFolded(hr) {
  const authors = authorBlockOf(hr);
  if (authors) return !authorsOpen(authors);
  return hr.classList.contains("hr-collapsed");
}

function setAuthorsState(hr, open) {
  const authors = authorBlockOf(hr);
  if (!authors) return false;
  setAuthorsOpen(authors, open);
  notifyHandrailToggle(hr, !open);
  syncCollapseButton(hr);
  return true;
}


export function toggleHandrail(target) {
  const hr = target.closest ? target.closest(".hr") : target;
  if (isFolded(hr)) { openHandrail(hr) }
  else { closeHandrail(hr) };
};


// The chevron shows the block's state, not what a click does: it points down
// (the "expand" icon) on an open block and right (the "collapse" icon) on a
// folded one. The button's name says what a click does.
export function setFoldIcon(hr, folded) {
  const icon = hr.querySelector(":scope > .hr-collapse-zone .icon.expand, :scope > .hr-collapse-zone .icon.collapse");
  if (!icon) return;
  icon.classList.toggle("collapse", folded);
  icon.classList.toggle("expand", !folded);
  const use = icon.querySelector("use");
  if (use) use.setAttribute("href", folded ? "#hr-icon-collapse" : "#hr-icon-expand");
}

export function openHandrail(hr) {
  if (setAuthorsState(hr, true)) return;
  hr.classList.remove("hr-collapsed");
  const rest = getRest(hr);
  rest.forEach(el => { el.classList.remove("hide"); });
  notifyHandrailToggle(hr, false);
  syncCollapseButton(hr);
  setFoldIcon(hr, false);
}


export function closeHandrail(hr) {
  if (setAuthorsState(hr, false)) return;
  hr.classList.add("hr-collapsed");
  const rest = getRest(hr);
  rest.forEach(el => { el.classList.add("hide"); });
  notifyHandrailToggle(hr, true);
  syncCollapseButton(hr);
  setFoldIcon(hr, true);
}


// Keep a block's fold button in step with its state: aria-expanded reflects
// whether the content is open, the name says which way the button will move it,
// and aria-controls points at the content zone it opens (given an id here, on
// first sync, so the markup needs none). The button lives directly in the
// block's own collapse zone; a nested block's button is skipped via :scope.
// Blocks with no menu label (plain folds) fall back to a generic word so the
// name is never empty.
function syncCollapseButton(hr) {
  const btn = hr.querySelector(":scope > .hr-collapse-zone > .hr-collapse");
  if (!btn || btn.tagName !== "BUTTON") return;
  const collapsed = isFolded(hr);
  const name = (hr.getAttribute("data-menu-label") || "").trim() || "this block";
  btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
  // The fold label is drawn by CSS, which screen readers may skip, so a folded
  // block's button names it too: "Show Proof, 8 steps hidden".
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

// Initialise every fold button's aria state and id wiring once, before the
// load-time collapse passes run. Collapsing a block re-syncs its own button.
export function initCollapseButtons(root) {
  (root || document)
    .querySelectorAll(".hr > .hr-collapse-zone > .hr-collapse")
    .forEach(btn => {
      const hr = btn.closest(".hr");
      if (hr) syncCollapseButton(hr);
    });
}


// Persist each block's/step's collapsed state per document, so a reader's
// disclosure choices survive a reload. `suppressPersist` guards the programmatic
// load-time passes (initial author collapses and the restore below) from writing
// back.
const COLLAPSE_KEY = "rsm-collapse:" + location.pathname;
let suppressPersist = false;

function loadCollapseState() {
  try {
    return JSON.parse(localStorage.getItem(COLLAPSE_KEY)) || {};
  } catch {
    return {};
  }
}

function canFold(hr) {
  return hr.getAttribute("data-menu-collapse") === "true" ||
    !!hr.querySelector(":scope > .hr-collapse-zone .hr-collapse");
}

// The blocks in the text with this hash, in document order. Pinned copies and
// reference previews are copies of a block in the text, so they do not count.
function sameHash(hash) {
  return [...document.querySelectorAll(`[data-hash="${hash}"]`)]
    .filter((el) => !el.closest(".rail-pinned, .tooltipster-base"));
}

// Blocks with the same source text have the same hash, so the second one is
// keyed "h:<hash>#2", the third "h:<hash>#3", and so on.
function hashKey(el) {
  const i = sameHash(el.dataset.hash).indexOf(el);
  return "h:" + el.dataset.hash + (i > 0 ? "#" + (i + 1) : "");
}

// The key under which saved folds and view links name a block: its label, or,
// for a block without a label, the hash of its source text that the build
// writes as data-hash. A block that the build makes without source text (the
// notes list, a bibliography from citations, the author block) is keyed by its
// type, data-block. Node ids are not used because they count blocks in
// document order and so move to another block when the document changes. A
// heading's label sits on its section (or abstract, contents, ...) wrapper.
export function blockKey(el) {
  if (el.closest(".rail-pinned")) return null;
  if (el.dataset.hash) return hashKey(el);
  if (el.dataset.block) return "b:" + el.dataset.block;
  const owner = el.classList.contains("heading") ? el.parentElement : el;
  return owner && owner.id ? "l:" + owner.id : null;
}

// The block that a key from blockKey names, or null when no block on the page
// has that key.
export function blockByKey(key) {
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
    // An id on a block that has data-hash is a build-made id, not a label.
    return el && !el.dataset.hash ? el : null;
  }
  return null;
}

// A saved fold must never fold a block that has no fold control, so such a
// block has no fold key.
export function collapseKey(hr) {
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
    /* private mode / storage full: persistence is best-effort */
  }
}


// Let other modules (the floating sidebar) react when a handrail is collapsed
// or expanded, so the rail can mirror the body's disclosure state instead of
// asserting a step graph the body is hiding.
function notifyHandrailToggle(hr, collapsed) {
  if (!suppressPersist) persistCollapse(hr, collapsed);
  document.dispatchEvent(
    new CustomEvent("rsm:handrail-toggle", { detail: { hr, collapsed } }),
  );
}


// Collapse, on load, every handrail the author marked with :collapsed:. Done in
// JS (not baked into the HTML) so that with scripting off the block renders
// fully expanded and the document stays a complete, readable paper.
export function collapseInitial(root) {
  suppressPersist = true;
  (root || document)
    .querySelectorAll(".hr[data-start-collapsed]")
    .forEach(hr => closeHandrail(hr));
  suppressPersist = false;
}


// Re-apply the reader's persisted collapse choices, overriding the author
// defaults from collapseInitial. Call after collapseInitial on load. A saved
// key that matches no block on the page is not applied.
export function restoreCollapse(root) {
  const state = loadCollapseState();
  suppressPersist = true;
  for (const hr of (root || document).querySelectorAll(".hr")) {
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


// Run open/closeHandrail calls without writing the result to the reader's
// persisted collapse state. Focus mode folds the off-cone steps on enter and
// restores them on exit; those are transient view changes, not disclosure
// choices, so they must not pollute localStorage the way a manual collapse does.
export function withoutPersist(fn) {
  const prev = suppressPersist;
  suppressPersist = true;
  try {
    fn();
  } finally {
    suppressPersist = prev;
  }
}


// Open every collapsed handrail that hides `el`: el itself if it is a collapsed
// block, and each collapsed .hr ancestor, outermost first. A :ref:, TOC link,
// or URL hash that points inside a fold can then reveal its target instead of
// landing on hidden content. Expansion for navigation is transient, so it runs
// through withoutPersist and never writes the reader's saved collapse state.
// Returns true if anything was opened.
export function expandAncestorsTo(el) {
  if (!el) return false;
  const toOpen = [];
  for (let node = el; node && node !== document.documentElement; node = node.parentElement) {
    if (node.classList &&
        node.classList.contains("hr") &&
        node.classList.contains("hr-collapsed")) {
      toOpen.push(node);
    }
  }
  if (toOpen.length === 0) return false;
  toOpen.reverse();
  withoutPersist(() => toOpen.forEach(hr => openHandrail(hr)));
  return true;
}


function getRest(hr) {
  let rest;
  if (hr.classList.contains("hr-labeled")) {
    rest = hr.querySelectorAll(":scope > .hr-content-zone > :not(.hr-label)");
  } else if (hr.classList.contains("step")) {
    rest = hr.querySelectorAll(":scope > .hr-content-zone > :not(.statement)");
  } else {
    rest = Array.from(hr.parentElement.children).filter(el => { return el !== hr });
  };
  return rest;
}


export function collapseAll(target, withinSubproof = true) {
  const qry = withinSubproof
    ? ":scope > .hr-content-zone > .subproof > .hr-content-zone > .step:has(.subproof)"
    : ":scope > .hr-content-zone > .step:has(.subproof)";

  const hr = target.closest ? target.closest(".hr") : target;
  const steps = Array.from(hr.querySelectorAll(qry));
  if (!steps.length) return;

  // Direction comes from the actual substep state, not the singleton menu icon
  // (which is null until the menu has been opened, breaking the "." path).
  const allCollapsed = steps.every(s => s.classList.contains("hr-collapsed"));
  steps.forEach(s => (allCollapsed ? openHandrail(s) : closeHandrail(s)));

  // Keep the shared menu label in sync if it is currently shown for this hr;
  // otherwise showMenuFor re-derives it on the next open.
  refreshCollapseLabels(hr);
};

async function copyLink(hr) {
  let url;
  try {
    if (window.self !== window.parent) {
      url = window.parent.location.href.split('#')[0];
    } else {
      url = document.location.href.split('#')[0];
    }
  } catch (error) {
    url = document.location.href.split('#')[0];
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
  link = `${url}#${anchor}`
  try {
    // The mousedown that stops a menu click from selecting the handrail also
    // stops the document (notably an embedding iframe) from taking focus, and
    // clipboard.writeText requires a focused document. Re-focus the window (not
    // the handrail) so copy-link still works inside an iframe.
    window.focus();
    await navigator.clipboard.writeText(link);
    launchToast("Link copied to clipboard.", "success");
  } catch (error) {
    launchToast("Could not copy link.", "error");
  }
};


function makeToast(text, style) {
  const toast = document.createElement("div");
  toast.className = `toast ${style}`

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
        `
  close.addEventListener("click", ev => toast.remove());
  toast.appendChild(close);

  const bg = document.createElement("div");
  bg.className = "bg";
  toast.appendChild(bg);

  return toast;
}


export function launchToast(text, style = "information") {
  const toast = makeToast(text, style);
  document.querySelector(".manuscriptwrapper").appendChild(toast);
  setTimeout(() => { toast.remove(); }, 5000);
};


// A handrail has source to show only when it carries both offsets and the
// document has a .rsm-source div to slice from. showMenuFor uses this to decide
// whether to disable the Source item, and showSource to guard the modal.
function hrHasSource(hr) {
  return !!(
    hr.getAttribute("data-source-start") &&
    hr.getAttribute("data-source-end") &&
    document.querySelector(".rsm-source")
  );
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
        <pre>${source.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</pre>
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
      window.focus();  // see copyLink: clipboard.writeText needs a focused document
      await navigator.clipboard.writeText(source);
      launchToast("Source copied to clipboard.", "success");
    } catch (error) {
      launchToast("Could not copy source.", "error");
    }
  });
};


export function toggleTocView(hr, menuItem) {
  const toc = hr.closest(".toc");
  if (!toc) return;
  const isTree = !toc.classList.contains("tree");
  tocarcs.setTocView(toc, isTree);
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

  // The interactive content and the fallback are siblings inside the asset's
  // content zone (a chromeless .hr-bare handrail wraps them). Toggle them there:
  // hiding the figure's direct children instead would bury the fallback inside
  // the very wrapper it lives in.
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
