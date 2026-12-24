// tocarcs.js
//
// Hover interaction for the graphs of numbered boxes: the sections of the paper
// and the steps of a proof. The builder places the boxes and draws the lines,
// and braiid.css sizes them. This module lights the path of the box under the
// pointer and mutes the rest. No layout runs in the browser.

import { isTouch } from "./touch.js";

// Directed adjacency over a graph's non-forward edges. An edge from X to Y (a
// containment-up or a backward reference, never a forward pointer) means "read Y
// before X": Y is a prerequisite of X. dir "up" walks toward prerequisites
// (from -> to), dir "down" walks toward dependents (to -> from). Shared by the
// rail's hover cone and the sticky dependency lens (deplens.js).
export function buildAdj(graph, dir = "up") {
  const adj = new Map();
  for (const e of graph.querySelectorAll(".toc-edge")) {
    if (e.classList.contains("fwd")) continue;
    const a = dir === "down" ? e.dataset.to : e.dataset.from;
    const b = dir === "down" ? e.dataset.from : e.dataset.to;
    if (!adj.has(a)) adj.set(a, []);
    adj.get(a).push(b);
  }
  return adj;
}

// The transitive cone of node `idx` in a direction: every node reachable over
// non-forward edges, including `idx` itself. Returns a Set of idx strings.
export function coneOver(graph, idx, dir = "up") {
  const adj = buildAdj(graph, dir);
  const start = String(idx);
  const seen = new Set([start]);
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

export function wireTree(graph) {
  const nodes = [...graph.querySelectorAll(".toc-node")];
  const edges = [...graph.querySelectorAll(".toc-edge")];
  if (!nodes.length) return;

  // The upstream closure of X is everything to read first (see coneOver).
  const closure = (idx) => coneOver(graph, idx, "up");

  // Light up a node's prerequisite cone (the path to read before it) and fade
  // the rest. idx == null clears the fade entirely.
  function applyCone(idx) {
    if (idx == null) {
      for (const x of graph.querySelectorAll(".toc-faded")) x.classList.remove("toc-faded");
      return;
    }
    const cone = closure(idx);
    for (const e of edges) {
      const on =
        !e.classList.contains("fwd") &&
        cone.has(e.dataset.from) &&
        cone.has(e.dataset.to);
      e.classList.toggle("toc-faded", !on);
    }
    for (const n of nodes) {
      n.classList.toggle("toc-faded", !cone.has(n.getAttribute("data-idx")));
    }
  }
  graph.__applyCone = applyCone;

  // A tap sends these events too, and the path would stay lit after it. On a
  // touch page a node has its lit path while its tooltip is open (tooltips.js).
  nodes.forEach((node) => {
    node.addEventListener("mouseenter", () => {
      if (!isTouch()) lightPath(node, true);
    });
    node.addEventListener("mouseleave", () => {
      if (!isTouch()) lightPath(node, false);
    });
  });

  // A pin requested before this tree was wired takes effect now.
  if (graph.__pinnedIdx != null) applyCone(graph.__pinnedIdx);
}

// Light the path of a node, or go back to the pinned "current path" that the
// tree rests in (or to no path).
export function lightPath(node, on) {
  const graph = node.closest(".toc-tree");
  if (!graph || !graph.__applyCone) return;
  graph.__applyCone(on ? node.getAttribute("data-idx") : graph.__pinnedIdx ?? null);
}

// Persistently highlight a node's prerequisite cone: the "current path" the
// tree rests in between hovers. Pass null to clear. Safe to call before wiring.
export function pinTreeCurrent(graph, idx) {
  graph.__pinnedIdx = idx;
  if (graph.__applyCone) graph.__applyCone(idx);
}

function wireAll(root) {
  root.querySelectorAll(".toc .toc-tree").forEach((graph) => {
    if (graph.dataset.wired) return;
    graph.dataset.wired = "1";
    wireTree(graph);
  });
}

// Show a table of contents as a graph (tree) or as a list, and keep its
// list/graph buttons and its Graph switch in step. The handrail menu item,
// the buttons and the switch all switch views through here. BRAIID shows the
// buttons and Book shows the switch; with the switch on, Book keeps the list
// and adds the graph beside it.
export function setTocView(toc, tree) {
  toc.classList.toggle("tree", tree);
  for (const btn of toc.querySelectorAll(".toc-switch-btn")) {
    btn.setAttribute("aria-pressed", String((btn.dataset.tocView === "tree") === tree));
  }
  for (const sw of toc.querySelectorAll(".toc-graph-toggle")) {
    sw.setAttribute("aria-checked", String(tree));
  }
}

function setupSwitch(root) {
  const buttons = root.querySelectorAll(".toc .toc-switch-btn, .toc .toc-graph-toggle");
  if (!buttons.length) return;
  for (const btn of buttons) {
    btn.addEventListener("click", () => {
      const toc = btn.closest(".toc");
      if (!toc) return;
      const tree = btn.classList.contains("toc-graph-toggle")
        ? !toc.classList.contains("tree")
        : btn.dataset.tocView === "tree";
      setTocView(toc, tree);
    });
  }
  document.documentElement.classList.add("has-toc-switch");
}

export function setup(root = document) {
  wireAll(root);
  setupSwitch(root);
}
