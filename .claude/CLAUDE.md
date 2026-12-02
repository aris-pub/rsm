# CLAUDE.md — RSM

## Testing

**NEVER EVER EVER EVER run the entire test suite.** It will take HOURS.

Use the justfile recipes:

- `just test-fast` — fast tests only (skips slow, visual, accessibility, interactive)
- `just test-slow` — only slow tests
- `just test-visual` — visual regression tests (parallel)
- `just test-a11y` — accessibility tests (parallel)
- `just test-interactive` — interactive browser tests
- `just test-docs` — doctests

When working on a specific feature, run only the relevant test files directly:
```bash
uv run pytest tests/test_author.py tests/test_author_advanced.py -x -q
```

**Do NOT run `uv run pytest tests/` or `just test` — those run everything.**

## Layout belongs in CSS

Page layout is done in CSS, never in JavaScript. Reader scripts in `rsm/static`
may set state that CSS reads (classes, attributes, unitless custom properties
such as `--math-fit`), and may read layout values from CSS. They must not place
or size anything: no positions, sizes, margins, transforms, or measured custom
properties in px.

`tests/test_no_js_layout.py` fails on any such write that is not on its
allowlist. Each allowlist entry carries the reason that CSS cannot do it, and
only Leo adds entries. If something looks impossible in CSS, stop and ask Leo
with the options; do not add a JS measurement. Every agent brief that touches
`rsm/static` or `braiid/braiid.css` carries this rule.
