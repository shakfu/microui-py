# TODO

Items marked (examples) came from porting cui-py's `hello`, `tictactoe` and `dashboard`. Their priority assumes microui-py targets utility panels (`docs/dev/roadmap.md`); items under Low point to cui-py instead if it does not.

## Critical

## High

- [ ] Pixel output: read back the rendered frame to a PNG (`render()` then `renderer_read_pixels`, or a headless rasterizer). No example can be checked visually today; cui-py has `save_png`. (examples)

- [ ] App-level shortcuts. `App` forwards only microui's 15 `Key` values, so `tictactoe.py` overrides `handle_event` and matches SDL keycodes and `COMMAND_MOD` by hand. A matched shortcut should also drop its `TEXT` event, which digits currently send to a focused textbox. (examples)

- [ ] `widgets.menu_bar` items with state: checked, disabled, separators, shortcut hints. Items are plain strings, so `tictactoe.py` prefixes "[x]", leaves disabled items out, and matches on label text. (examples)

## Medium

- [ ] Detect clipped content in fixed-height containers. A 54 px panel silently dropped its third row in `dashboard.py`. Panels and `widgets.modal` take a height in pixels; consider an autosize option or a warning when content overflows a `NOSCROLL` container. (examples)

- [ ] Virtualized rows: a helper that gives the first and last visible row of a panel from `scroll` and `body`. `dashboard.py` lays out all 2000 rows each frame; 50,000 listbox items took 95 ms (roadmap). (examples)

- [ ] `draw_control_text` with a `Color`, not only a `ColorIndex`. `dashboard.py` centres coloured text by hand with `draw_text` and `renderer_get_text_height()`. (examples)

- [ ] Timed redraw, such as `app.redraw_in(seconds)`. `idle_timeout` is a fixed poll; animation and delayed tooltips need continuous redraw or a thread calling `redraw()`. (examples)

## Low

- [ ] Native file dialogs, or document `tkinter.filedialog`.

- [ ] `asyncio` integration example built on `App.step` and `pymui.wake`.

- [ ] Double-click selects a word in a textbox (`Event.clicks` exists; microui input does not carry it).

- [ ] Check HiDPI mouse input on a scaled display; only rendering was checked at scale 2.

- [ ] Line, polyline, arc and rounded-rect commands. Charts are bars only, and `tictactoe.py` draws marks as button text. Needs new command types in `microui.c` and the renderer. (examples)

- [ ] Proportional layout columns, such as cui-py's `grow(2)`. Widths are fixed pixels or fill-from-the-right; `tictactoe.py` computes its cell size from the viewport. (examples)

- [ ] Font sizes for headings and large values. Tracked as roadmap Tier 3 "Fonts"; `dashboard.py` and `tictactoe.py` show the need. (examples)
