# Roadmap

Gaps between pymui and a practical UI, as of 2026-11-01.

Evidence was gathered on macOS only. Linux and Windows are untested. Each item is marked:

- measured: a headless probe showed it.
- read: found by reading the code; not run.
- inferred: likely from the code; not confirmed.

## Target

Tools and utility panels. `README.md` lists what is out of scope. Tier 3 needs rework of the text stack, accessibility and probably the renderer.

Decided 2026-12-07: features that need new microui command types or renderer work (multiple font sizes, lines and arcs, proportional layout) are out of scope; cui-py covers them. Composite widgets in Python over the existing API stay in scope.

## Tier 1: bugs and blockers

- [x] Clear held keys and mouse buttons on focus loss. Shift and the left button stay down after `FOCUS_LOST` (measured).
- [x] Keep popups inside the window. A 20-item combo in a 300 px area draws its last item at y=735 (measured). The items past the edge look unreachable (inferred).
- [x] Close popups on Escape. A popup stays open after Escape (measured).
- [x] Keyboard use of all controls. Tab then Return on a button gives 0 activations (measured). Tab cycles only textboxes. Listbox, combo and menu have no arrow keys (read).
- [ ] Deferred until a tool needs it: multi-line text editing. The caret code handles one line (read).
- [ ] Deferred until a tool needs it: undo and word movement in textboxes (read). Double-click word select is in `TODO.md`.

## Tier 2: expected in most real apps

- [x] Widgets: modal dialog, tooltip.
- [ ] Widgets: radio group, right-click menu, table with sortable and resizable columns, message box.
- [x] Full-window layout: a dock or root container that follows the OS window size. `examples/desktop_demo.py` hardcodes 620x460 (read).
- [ ] Rows wider than the 16-column limit (measured).
- [ ] Container and tree-node limits. More than 48 containers in a frame raises `RuntimeError` (measured). `README.md` gives the same limit for 48 toggled tree nodes (not measured). Raising the constants only moves the limit.
- [x] Wake `wait_event` from a worker thread. `app.redraw()` only sets a flag, so an update can wait up to `idle_timeout` (read). The `asyncio` item in `TODO.md` depends on this.
- [ ] File dialogs (in `TODO.md`). Test `tkinter.filedialog` before documenting it. Tk and SDL may conflict over the macOS main thread (inferred).

## Tier 3: end-user and international apps

- [ ] Accessibility: no screen-reader support, because the UI is drawn as GL quads (inferred). Immediate-mode IDs make a bridge such as AccessKit hard to add. If this stays unsupported, state it in `README.md`.
- [ ] Text shaping: right-to-left and complex scripts do not work (`doc/architecture.md`).
- [ ] Fonts: only one font is active at a time, so bold and heading sizes cannot mix. No fallback font. Out of scope (see Target).
- [ ] IME: no `SDL_TEXTEDITING` or `SDL_SetTextInputRect`. Composition text will not appear inline, and the candidate window is probably misplaced (inferred).
- [ ] HiDPI: mouse input on scaled displays is unchecked (in `TODO.md`). No Windows DPI-awareness hint, so output may be blurry (inferred).
- [ ] Renderer: OpenGL 1.x is deprecated by Apple. It works today.

## Checked, no action needed

- Large lists: a 20,000-item listbox took 16 ms per frame and 50,000 took 95 ms, headless, excluding rendering. No command-buffer overflow.
- Long text: a 100 KB `text` and a 100 KB textbox ran without error.
- Closed combos: 79 in one frame used no container slots.

## Tooling

- [x] `make test` does not rebuild a stale extension. It failed on import until `uv pip install -e .` ran. `make test` now runs an incremental `make build` first.
