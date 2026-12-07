# TODO

Items marked (examples) came from porting cui-py's `hello`, `tictactoe` and `dashboard`. microui-py targets utility panels; see Target in `docs/dev/roadmap.md`.

## Critical

## High

- [x] Pixel output: `renderer_read_pixels`, `App.run(png=...)`, `--png` in the new examples. Needs a window; a headless rasterizer remains open if CI screenshots matter. (examples)

- [x] App-level shortcuts: `App.shortcut`. Bare-key shortcuts are ignored while a textbox has focus instead of dropping their `TEXT` event. (examples)

- [x] `widgets.menu_bar` items with state: `MenuItem` (checked, disabled, shortcut hint) and `None` separators. (examples)

## Medium

- [x] Detect clipped content in fixed-height containers: `ctx.overflowed`; `tests/test_examples.py` asserts it is empty for the new examples. (examples)

- [x] Autosize for panels and `widgets.modal`: `widgets.fit_height`, and `modal` without `height`. (examples)

- [x] Virtualized rows: `widgets.rows`. `widgets.listbox` does not use it yet. (examples)

- [x] `draw_control_text` with a `Color`. (examples)

- [x] Timed redraw: `App.redraw_in(seconds)`. (examples)

## Low

- [ ] Native file dialogs, or document `tkinter.filedialog`.

- [ ] `asyncio` integration example built on `App.step` and `pymui.wake`.

- [ ] Double-click selects a word in a textbox (`Event.clicks` exists; microui input does not carry it).

- [ ] Check HiDPI mouse input on a scaled display; only rendering was checked at scale 2.

## Out of scope

Decided 2026-12-07 (`docs/dev/roadmap.md`, Target): these need new microui command types or renderer work; cui-py covers them.

- Line, polyline, arc and rounded-rect commands. (examples)

- Proportional layout columns, such as cui-py's `grow(2)`. (examples)

- Font sizes for headings and large values. (examples)
