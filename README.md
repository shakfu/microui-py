# microui-py

**A Python wrapper for the microui immediate-mode UI library**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/) [![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![CI](https://github.com/shakfu/pymui/actions/workflows/memory-leak-detection.yml/badge.svg)](https://github.com/shakfu/pymui/actions/workflows/memory-leak-detection.yml)

microui-py provides Python bindings for [microui](https://github.com/rxi/microui), a tiny (~1100 SLOC) portable immediate-mode UI library written in ANSI C. This wrapper allows you to create lightweight, responsive user interfaces in Python while maintaining the performance and simplicity of the original C library.

Note: Earlier iterations of microui-py were created with the intent to contribute the python wrapper back into the original [microui](https://github.com/rxi/microui) project. However, it is now clear that the author of `microui` is not accepting PRs and wants to keep the project miminal. While this is fair enough, it was decided to move pymui to its own repo to develop it independently and possibly track other active forks which [may emerge](https://github.com/rxi/microui/issues/79).

## Features

- **Pythonic API** - Clean, intuitive Python interface

- **High Performance** - Direct Cython bindings to C library

- **Immediate Mode** - No retained widget objects, simple state management

- **Flexible Layout** - Dynamic row-based layout system

- **Customizable** - Full control over styling and rendering

- **Memory Safe** - Comprehensive bounds checking and error handling

- **Easy Integration** - Bundled SDL2/OpenGL app loop, or feed draw commands to your own renderer

- **Unicode Text** - Load any TrueType/OpenType font with `pymui.load_font()`

![screenshot](https://github.com/shakfu/microui-py/blob/main/doc/media/screenshot.png?raw=true)

## Upgrading from 0.3

0.4.0 changes behavior that 0.3 code may rely on. Full list in the [CHANGELOG](CHANGELOG.md).

- Tab stops on every interactive control, not only textboxes, and Return or Space activates the focused one. Forms have more Tab stops.

- Escape closes the open popup and is consumed, so the application no longer sees it while a popup is open.

- Renderers that walk the command list must handle `Command.IMAGE`. `Command.MAX` rose by one.

- `App.step` renders with `present=False`, then calls `renderer_present()`. A replacement for `pymui.app.render` must accept `present`.

- `App` maps horizontal wheel input to horizontal scrolling.

- C code built against the vendored `microui.h` must be rebuilt: `mu_Context` has new fields.

## Upgrading from 0.2

0.3.0 changes behavior that 0.2 code may rely on. Full list in the [CHANGELOG](CHANGELOG.md).

- The PyPI distribution is `microui-py` (`pip install microui-py`); `import pymui` is unchanged.

- `textbox(text, bufsz)` returns `(result, text)`; it was a stub returning `0`.

- `draw_text(text, pos, color)` lost its unused `font` argument.

- Two widgets with the same ID in one frame raise `DuplicateIDError`. Repeated labels need `key=` or `ctx.id_scope()`.

- Misuse that used to crash the interpreter raises `RuntimeError` or `ValueError`; see [Errors Instead of Aborts](#errors-instead-of-aborts).

- `Color` channels outside 0..255 raise instead of wrapping.

## Quick Start

### Installation

The distribution is named `microui-py`; the import name is `pymui`.

```bash
pip install microui-py     # abi3 wheels for CPython 3.12+; 3.10/3.11 build from source
```

```python
import pymui
```

From a clone, for development:

```bash
git clone https://github.com/shakfu/pymui.git
cd pymui
uv sync --dev
make build                 # editable build of the extension
```

### Basic Usage

```python
import pymui

# Recommended: Use context managers for both frame and window management
with pymui.Context() as ctx:
    # Window context manager (automatically calls begin_window/end_window)
    with ctx.window("My Window", 10, 10, 200, 150) as window:
        if window.is_open:
            # Create a button
            if ctx.button("Click me!"):
                print("Button was clicked!")

            # Create a checkbox
            result, checked = ctx.checkbox("Enable feature", True)

            # Create a slider
            result, value = ctx.slider(50.0, 0.0, 100.0)

# Alternative: Manual window management
with pymui.Context() as ctx:
    if ctx.begin_window("Manual Window", pymui.Rect(10, 10, 200, 150)):
        # UI elements here...
        ctx.end_window()

# Legacy: Manual frame management
ctx = pymui.Context()
ctx.begin()
try:
    # UI code here...
    pass
finally:
    ctx.end()
```

## Core Concepts

### Immediate Mode UI

microui-py follows the immediate-mode paradigm where UI elements are created and processed every frame:

```python
# No widget objects to manage - just call functions each frame
for frame in main_loop():
    with pymui.Context() as ctx:  # Automatic begin/end
        # UI is rebuilt each frame
        if ctx.button("Dynamic Button"):
            handle_click()

    render_frame(ctx)
```

### Context Manager vs Manual Frame Management

microui-py supports both automatic and manual frame management:

```python
# Recommended: Context Manager (Automatic)
with pymui.Context() as ctx:
    # begin() called automatically
    if ctx.button("Safe Button"):
        print("Clicked!")
    # end() called automatically, even on exceptions

# Manual Management (Advanced)
ctx = pymui.Context()
ctx.begin()
try:
    if ctx.button("Manual Button"):
        print("Clicked!")
finally:
    ctx.end()  # Must always call end()
```

**Benefits of Context Manager:**

- **Automatic cleanup** - `end()` always called, even on exceptions

- **Cleaner code** - No need to remember begin/end pairs

- **Exception safety** - Proper cleanup guaranteed

- **Pythonic** - Follows Python's context manager idiom

### Context Manager Best Practices

```python
# Good: Use context manager for each frame
def render_frame():
    with pymui.Context() as ctx:
        # All UI code here
        if ctx.begin_window("Window", pymui.rect(10, 10, 200, 150)):
            ctx.label("Hello!")
            ctx.end_window()

# Good: Exception handling is automatic
def risky_ui_operation():
    with pymui.Context() as ctx:
        if ctx.begin_window("Risk", pymui.rect(10, 10, 200, 150)):
            if some_condition():
                raise ValueError("Something went wrong")
            ctx.label("This might not execute")
            ctx.end_window()
        # ctx.end() called automatically even if exception occurs

# Avoid: Manual management without proper exception handling
def bad_manual_approach():
    ctx = pymui.Context()
    ctx.begin()
    # If exception occurs here, end() won't be called!
    risky_operation()
    ctx.end()

# Better: Manual with proper exception handling
def good_manual_approach():
    ctx = pymui.Context()
    ctx.begin()
    try:
        risky_operation()
    finally:
        ctx.end()  # Always called
```

### Window Context Manager

microui-py provides an additional context manager for windows that automatically handles `begin_window()` and `end_window()` calls:

```python
# Recommended: Window context manager
with pymui.Context() as ctx:
    with ctx.window("My App", 10, 10, 300, 200) as window:
        if window.is_open:
            ctx.label("Content goes here")
            if ctx.button("Click me"):
                print("Button clicked!")
        # end_window() called automatically

# Alternative: Manual window management
with pymui.Context() as ctx:
    if ctx.begin_window("Manual", pymui.Rect(10, 10, 300, 200)):
        ctx.label("Content goes here")
        ctx.end_window()  # Must remember to call this

# Multiple windows with context managers
with pymui.Context() as ctx:
    with ctx.window("Window 1", 10, 10, 200, 150) as w1:
        if w1.is_open:
            ctx.label(f"Window: {w1.title}")

    with ctx.window("Window 2", 220, 10, 200, 150) as w2:
        if w2.is_open:
            ctx.label(f"Size: {w2.rect.w}x{w2.rect.h}")
```

**Window Context Manager Benefits:**

- **Automatic cleanup** - `end_window()` always called

- **Exception safety** - Cleanup on errors

- **Window state access** - `window.is_open`, `window.title`, `window.rect`, `window.opt`

- **Cleaner code** - No manual begin/end window pairs

- **Convenient API** - `ctx.window(title, x, y, w, h, opt=0)`

### Layout System

microui-py uses a flexible row-based layout system:

```python
with pymui.Context() as ctx:
    if ctx.begin_window("Layout Demo", pymui.Rect(10, 10, 300, 200)):
        # Two columns: 100px wide, remaining space
        ctx.layout_row([100, -1], 25)

        ctx.label("Name:")
        result, name = ctx.textbox("", 64)

        # Three equal columns
        ctx.layout_row([80, 80, 80], 25)

        if ctx.button("OK"):
            print("OK clicked")
        if ctx.button("Cancel"):
            print("Cancel clicked")
        if ctx.button("Help"):
            print("Help clicked")

        ctx.end_window()
```

### State Management

Since immediate-mode UIs rebuild every frame, you manage state in your application:

```python
class AppState:
    def __init__(self):
        self.counter = 0
        self.text = ""
        self.enabled = True

state = AppState()

def update_ui():
    with pymui.Context() as ctx:
        with ctx.window("Counter", 10, 10, 200, 100) as window:
            if window.is_open:
                ctx.label(f"Count: {state.counter}")

                if ctx.button("Increment"):
                    state.counter += 1

                result, state.enabled = ctx.checkbox("Enabled", state.enabled)
```

## Complete Example: Todo App

`pymui.app.App` owns the SDL window, event translation, and rendering. Override `frame(ctx)`; it runs between `ctx.begin()` and `ctx.end()`.

```python
import pymui
from pymui.app import App

class TodoApp(App):
    def __init__(self):
        super().__init__("Todo", 640, 480)
        self.todos = ["Learn microui-py", "Build an app"]
        self.new_todo = ""

    def frame(self, ctx):
        with ctx.window("Todo App", 50, 50, 400, 300) as window:
            if not window.is_open:
                return
            ctx.layout_row([-1], 25)
            ctx.label("My Todo List")

            for i, todo in enumerate(list(self.todos)):
                ctx.layout_row([-50, -1], 25)
                ctx.label(todo)
                with ctx.id_scope(i):  # "Delete" repeats; scope its ID
                    if ctx.button("Delete"):
                        self.todos.remove(todo)

            ctx.layout_row([-80, -1], 25)
            result, self.new_todo = ctx.textbox(self.new_todo, 128, key="new")
            if (ctx.button("Add") or result & pymui.Result.SUBMIT) and self.new_todo.strip():
                self.todos.append(self.new_todo.strip())
                self.new_todo = ""

if __name__ == "__main__":
    TodoApp().run()
```

`App.run()` blocks until the window closes or `app.quit()` is called. The renderer requests vsync; `App(max_fps=120)` (the default) caps the loop where the driver ignores it. Pass `max_fps=None` to disable the cap. For a custom loop, call `app.step(frame)` per iteration, or use `pymui.render(ctx, bg)` with `renderer_init_window()` directly.

`App(idle_timeout=1.0)` redraws only after input, or once per `idle_timeout` seconds without it. Each input frame is followed by one more, because microui settles hover and popups a frame late. Call `app.redraw()` after changing state from outside the UI. `app.redraw_in(seconds)` asks for a frame by a deadline, for animation or delays, without a worker thread.

Other events: override `drop_file(path)` to receive files dropped on the window. `app.focused` tracks window focus. `Event.clicks` is 2 on a double click. `pymui.set_cursor(pymui.Cursor.HAND)` changes the mouse cursor.

## Available Widgets

### Basic Controls

```python
# Text display
ctx.text("Hello World")
ctx.label("Label text")

# Buttons
if ctx.button("Click me"):
    print("Button pressed")

# Checkboxes
result, checked = ctx.checkbox("Enable feature", current_state)

# Sliders
result, value = ctx.slider(current_value, min_val, max_val)

# Text input
result, text = ctx.textbox(current_text, buffer_size)
```

### Widget IDs

microui tracks hover and focus by widget ID. Buttons, checkboxes, headers and tree nodes derive the ID from their label. Sliders, number fields and textboxes have no label; their default ID comes from the calling line plus a count of earlier calls from that line in the same scope. Widgets shown conditionally elsewhere therefore do not change it.

Two widgets with the same ID in one frame would share hover, focus and clicks, so pymui raises `DuplicateIDError`. Typical causes are repeated labels and widgets inside a reusable helper function. Disambiguate with `key=` or a scope:

```python
_, volume = ctx.slider(volume, 0, 100, key="volume")
_, on = ctx.checkbox("Enabled", on, key=("channel", i))

with ctx.id_scope(row_index):   # scope every ID inside the block
    if ctx.button("Delete"):
        ...
```

### Layout Controls

```python
# Windows
with ctx.window("Window Title", x, y, w, h) as win:
    if win.is_open:
        ...

# Tree nodes (collapsible sections)
with ctx.treenode("Section") as expanded:
    if expanded:
        ...

# Headers (no end call)
if ctx.header("Section Header"):
    ...

# Panels (scrollable areas)
with ctx.panel("Panel Name") as panel:
    ...

# Popups
if ctx.button("Menu"):
    ctx.open_popup("menu")
with ctx.popup("menu") as is_open:
    if is_open:
        ...
```

Each scope calls its `end_*` function even if the body raises. The `begin_*`/`end_*` methods remain available; an `end_*` that does not match the innermost open scope raises `RuntimeError`. If an exception escapes a frame, `Context.__exit__` discards that frame instead of calling `end()`.

Container fields read as copies. Assign a whole value to change one: `win.rect = pymui.Rect(...)`, `panel.scroll = pymui.Vec2(...)`.

### Layout Functions

```python
# Set row layout: [col1_width, col2_width, ...], row_height
ctx.layout_row([100, -1, 50], 25)  # 100px, remaining, 50px

# Set individual dimensions
ctx.layout_width(200)
ctx.layout_height(30)

# Columns
with ctx.column():
    ...
```

### Errors Instead of Aborts

microui checks its limits with `abort()`, which kills the interpreter. pymui checks first and raises:

| Condition | Error |
|-|-|
| Widget, layout or draw call outside a window or panel | `RuntimeError` |
| Mismatched `end_*`/`pop_*`, or `end()` with scopes open | `RuntimeError` |
| More than 32 nested ID scopes, 32 clips, 16 layouts, 32 windows per frame | `RuntimeError` |
| More than 48 live containers, or 48 toggled headers/tree nodes | `RuntimeError` |
| Command buffer (256 KB per frame) full | `RuntimeError` |
| Repeated widget ID, or a window begun twice in one frame | `DuplicateIDError` |
| `fmt` other than one `%f`/`%e`/`%g` conversion | `ValueError` |
| Color channel outside 0..255 | `ValueError` |

Typed text beyond microui's 31-byte per-frame buffer is delivered over the following frames.

### Custom Widgets

```python
def toggle(ctx, name, on):
    wid = ctx.get_id(name)
    r = ctx.layout_next()
    ctx.update_control(wid, r)
    if ctx.mouse_pressed & pymui.Mouse.LEFT and ctx.focus == wid:
        on = not on
    ctx.draw_control_frame(wid, r, pymui.ColorIndex.BUTTON)
    ctx.draw_control_text("ON" if on else "OFF", r, pymui.ColorIndex.TEXT,
                          pymui.Option.ALIGNCENTER)
    return on
```

`draw_control_text` takes a `ColorIndex` or a `Color`.

### Composite Widgets

`pymui.widgets` builds controls that microui lacks from the calls above:

```python
from pymui import widgets

choice = widgets.menu_bar(ctx, {"File": ["Open", "Quit"]})  # ("File", "Quit") or None
tab = widgets.tabs(ctx, "main", ["General", "Advanced"], tab)
changed, size = widgets.combo(ctx, "size", ["S", "M", "L"], size)
changed, row = widgets.listbox(ctx, "files", names, row, height=120)
widgets.progress_bar(ctx, done, 0, total)
```

The `name` argument is the ID key and popup/panel name; keep it unique within the window. Menus and combo lists open below their button.

Panels and dialogs can size to their content. Each settles one frame after it first appears.

```python
ctx.layout_row([150, 150], widgets.fit_height(ctx, "left", "right"))
with ctx.panel("left", pymui.Option.NOSCROLL): ...
with ctx.panel("right", pymui.Option.NOSCROLL): ...

with widgets.modal(ctx, "Confirm", 260):   # no height: fits its content
    ...
```

`widgets.rows` lays out only the visible rows of a long list. Spacers stand in for the rest, so the panel scrolls over the whole list:

```python
with ctx.panel("log"):
    with widgets.rows(ctx, len(lines)) as visible:
        for i in visible:
            ctx.layout_row([-1], 0)
            ctx.label(lines[i])
```

A menu entry is a string, a `MenuItem`, or `None` for a separator. A disabled item is dimmed and cannot be chosen. The shortcut text is a hint only; bind the key with `App.shortcut`.

```python
from pymui.widgets import MenuItem

widgets.menu_bar(ctx, {"Edit": [
    MenuItem("Undo", shortcut=shortcut_label("z", COMMAND_MOD), enabled=can_undo),
    None,
    MenuItem("Word wrap", checked=wrap),
]})
```

### Keyboard

| Key | Action |
|-|-|
| Tab, Shift+Tab | Next or previous control; scrolls it into view |
| Return, Space | Activate a button, checkbox, header, tree node or menu item |
| Left, Right | Adjust a slider or number field |
| Up, Down | Move a listbox selection, or move through an open popup |
| Escape | Close the open popup |

`ctx.nav_stop(id, rect)` makes a custom control a Tab stop.

`App.shortcut` reads application shortcuts inside `frame()`. It is true once per key press, and its modifiers must match exactly. A shortcut without Ctrl, Alt or Cmd is ignored while a textbox has focus (`ctx.editing`), so typing is not taken as a command.

```python
from pymui.app import COMMAND_MOD  # Cmd on macOS, Ctrl elsewhere

if app.shortcut("n", COMMAND_MOD):
    new_document()
```

### Scope

pymui targets tools and utility panels. It does not support:

- Screen readers.
- Right-to-left or complex-script text, and inline IME composition.
- Multi-line text editing and undo.
- More than one font size, so no headings.
- Drawing beyond rectangles, text, icons and images: no lines, arcs or rounded corners.
- Proportional layout columns; widths are pixels or fill-to-the-right.

The last three would need new microui command types and renderer work. [cui-py](https://github.com/shakfu/cui-py), a binding of the CUI library, covers them.

## Data Types

### Core Types

```python
# 2D Vector
pos = pymui.Vec2(x=10, y=20)
print(f"Position: {pos.x}, {pos.y}")

# Rectangle
rect = pymui.Rect(x=10, y=20, w=100, h=50)

# Color (RGBA)
color = pymui.Color(r=255, g=128, b=0, a=255)  # Orange
color = pymui.Color(255, 128, 0)  # Alpha defaults to 255

# Convenience functions
pos = pymui.vec2(10, 20)
rect = pymui.rect(10, 20, 100, 50)
color = pymui.color(255, 128, 0, 255)
```

Integer fields truncate floats toward zero: `Vec2(1.7, 2.2)` is `Vec2(1, 2)`. Color channels outside 0..255 raise `ValueError`.

### Text Input

```python
# Simple textbox
textbox = pymui.Textbox(buffer_size=128)
textbox.text = "Initial text"
current_text = textbox.text

# In UI context: pass the text in, keep what comes back
result, current_text = ctx.textbox(current_text, 128, key="name")
if result & pymui.Result.SUBMIT:
    print(f"User submitted: {current_text}")
```

Text longer than `buffer_size - 1` UTF-8 bytes is cut at the last whole character. Typed input stops at the same limit.

The focused textbox has a caret. Left/Right move it by one character, Home/End jump to either end, a click places it, Backspace and Delete remove the character before or after it.

Selection: Shift with Left/Right/Home/End or a click extends it, as does a mouse drag, which continues past the box edge. Typing, Backspace and Delete replace the selection; Left/Right without Shift collapse it to that end. `ctx.input_select_all()` selects everything.

Tab and Shift+Tab move focus through the frame's textboxes in call order, wrapping at either end.

Clipboard: `ctx.input_copy()` and `ctx.input_cut()` act on the focused textbox's selection during the next frame; with nothing selected they do nothing. `ctx.input_paste()` types the clipboard text at the caret, replacing the selection. `App` maps Ctrl+A/C/X/V (Cmd on macOS) to these. `get_clipboard_text()` and `set_clipboard_text()` use the system clipboard while a window is open, and a process-local string otherwise.

`Key` defines `SHIFT`, `CTRL`, `ALT`, `RETURN`, `BACKSPACE`, `ESCAPE`, `DELETE`, `LEFT`, `RIGHT`, `UP`, `DOWN`, `HOME`, `END` and `TAB`. These set bits in `ctx.key_down` and `ctx.key_pressed`. `Event.key` is one of these or 0. For any other key, read `Event.keycode`, the raw SDL keycode, and `Event.mod`, a mask of `Mod` bits.

### Images

```python
img = pymui.Image(w, h, rgba_bytes)       # needs an open window
img = pymui.Image(*pil.size, pil.convert("RGBA").tobytes())  # from Pillow

ctx.layout_row([64], 64)
ctx.image(img)                            # fill the next cell
ctx.draw_image(img, pymui.Rect(x, y, w, h), pymui.Color(255, 255, 255, 128))
img.update(new_rgba_bytes)                # same size
img.close()                               # or let it be collected
```

Images are scaled with linear filtering. Closing the window invalidates every `Image`; using one afterwards raises `RuntimeError`.

## Styling

microui-py supports comprehensive styling through the style system:

```python
# Get current style
style = ctx.style

# Modify colors
style.set_color(pymui.ColorIndex.BUTTON, pymui.Color(100, 150, 200))
style.set_color(pymui.ColorIndex.TEXT, pymui.Color(255, 255, 255))

# Available color indices
colors = [
    pymui.ColorIndex.TEXT,
    pymui.ColorIndex.BORDER,
    pymui.ColorIndex.WINDOWBG,
    pymui.ColorIndex.TITLEBG,
    pymui.ColorIndex.BUTTON,
    pymui.ColorIndex.BUTTONHOVER,
    # ... and more
]
```

### Themes

A theme sets every style color and the window background. `pymui.themes` has `DARK`, `LIGHT`, `MIDNIGHT` (blue), `FOREST` (green), `SEPIA` (warm light) and `HIGH_CONTRAST` (white on black, yellow titles). `themes.THEMES` maps their names to them; `make demo` shows each one in its Style Editor.

```python
from pymui import themes
from pymui.app import App

app = App("Tool", theme=themes.LIGHT)
app.theme = themes.DARK        # switch at run time; applies to the style and app.bg
themes.LIGHT.apply(ctx)        # style colors only, for a Context without App
```

`DARK` is microui's default style except for two button colors: text on microui's focused-button grey has a contrast of 3.8:1, under WCAG AA's 4.5:1. An `App` without a theme keeps microui's colors. Every built-in theme passes 4.5:1 for text on its backgrounds; a test checks this.

Build your own from a full color set, or capture a style you edited:

```python
import dataclasses

mine = dataclasses.replace(themes.DARK, name="mine",
                           colors={**themes.DARK.colors, pymui.ColorIndex.BUTTON: (60, 90, 140, 255)})
mine = themes.Theme.from_context(ctx, "mine", background=app.bg, dark=True)
```

`theme.dark` tells an application which palette its own colors should use; `examples/logview.py` picks its level colors with it.

## Building and Development

### Prerequisites

- Python 3.10 or higher

- CMake 3.28+

- C11 compiler (GCC or Clang; Windows is untested)

- SDL2 development libraries, including its CMake config

- OpenGL development libraries (Linux: `libgl-dev`, macOS: included)

### Building from Source

```bash
git clone https://github.com/shakfu/pymui.git
cd pymui

# Install dependencies
uv sync --dev

# Build the project
make build

# Run tests
make test

# Run the demo
make demo
```

### Development Commands

```bash
# Build
make build

# Run all tests
make test

# Run memory leak detection
make memory-test

# Run performance benchmarks
make performance-test

# Clean build artifacts
make clean
```

### Project Structure

```text
pymui/
├── src/pymui/          # Main Python package
│   ├── pymui.pyx      # Cython wrapper
│   ├── app.py         # SDL window and event loop
│   ├── widgets.py     # menu bar, tabs, combo, listbox, progress bar
│   ├── testing.py     # headless input and frame helpers
│   └── __init__.py    # Package init
├── microui/           # Vendored microui, SDL/OpenGL renderer, stb_truetype
├── tests/            # Test suite
├── examples/         # showcase.py, demo.py, context-manager demos
├── scripts/          # Leak, valgrind and benchmark tools
├── doc/              # Architecture and development guides
└── .github/          # CI workflow
```

## Examples

| File | Run | Shows |
|-|-|-|
| `examples/todo.py` | `make todo` | A usable todo list saved to `~/.pymui-todo.json` |
| `examples/showcase.py` | `make showcase` | Every feature: widgets, stable IDs, scopes, custom widgets, layout, live guard errors, style editing, TrueType fonts |
| `examples/demo.py` | `make demo` | Port of microui's C demo, with a theme picker in the Style Editor |
| `examples/hello.py` | `uv run python examples/hello.py` | The smallest app: a label, a checkbox and a counter |
| `examples/tictactoe.py` | `uv run python examples/tictactoe.py` | Menus and keyboard shortcuts from one action table, a minimax opponent |
| `examples/dashboard.py` | `uv run python examples/dashboard.py` | Tabs, metric panels, drawn bar charts, a live feed from a worker thread, a sortable 2000-row table |
| `examples/logview.py` | `uv run python examples/logview.py [--file PATH]` | A live log of 50,000 lines: virtualized rows, filtering, menus with checked and disabled items, shortcuts that yield to the filter box, polling with `redraw_in`, `tail -f` of a file |
| `examples/desktop_demo.py` | `uv run python examples/desktop_demo.py` | Menu bar, tabs, combo, listbox, progress bar, caret editing, clipboard, images, file drop, idle redraw |
| `examples/context_manager_demo.py` | `uv run python examples/context_manager_demo.py` | Frame context manager, printed to the console |
| `examples/window_context_demo.py` | `uv run python examples/window_context_demo.py` | Window context manager, printed to the console |

`tests/test_examples.py` runs the first seven headless, so they stay in step with the API. `hello.py`, `tictactoe.py`, `dashboard.py` and `logview.py` take `--png PATH` to save one frame and quit.

## Fonts and Unicode

The bundled bitmap font covers ASCII; other characters draw as a box. Load a TrueType or OpenType font for everything else:

```python
pymui.load_font("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)  # path or bytes
pymui.reset_font()                                                       # back to the bitmap font
```

The font is global: it applies to text measurement in every `Context` (and so to layout) and to rendering. Characters missing from the font draw as the font's own missing-glyph box. Glyphs are rasterized on first use into a 512x512 texture shared with the icons.

On HiDPI displays the window has more device pixels than logical ones. Layout, input and `Rect`s stay in logical pixels; the renderer scales to the drawable and rasterizes loaded fonts at device resolution. The bitmap font and icons are scaled up. `renderer_get_scale()` returns the ratio.

Only load trusted font files. The renderer uses [stb_truetype](https://github.com/nothings/stb), which does not validate font tables; pymui rejects files whose table directory points past the end of the data (truncated files) but cannot make a crafted file safe.

## Custom Renderers

After `ctx.end()`, the frame is a list of commands. `pymui.render(ctx, bg)` draws them with the bundled renderer; to draw them elsewhere, iterate:

```python
def draw_frame(ctx, backend):
    ctx.reset_command_iterator()
    while (cmd := ctx.next_command()) is not None:
        if cmd.type == pymui.Command.RECT:
            backend.draw_rect(cmd.rect, cmd.color)
        elif cmd.type == pymui.Command.TEXT:
            backend.draw_text(cmd.text, cmd.pos, cmd.color)
        elif cmd.type == pymui.Command.ICON:
            backend.draw_icon(cmd.icon_id, cmd.rect, cmd.color)
        elif cmd.type == pymui.Command.IMAGE:
            backend.draw_image(cmd.image_id, cmd.rect, cmd.color)  # an OpenGL texture name
        elif cmd.type == pymui.Command.CLIP:
            backend.set_clip(cmd.rect)
```

Layout measures text with the current pymui font, so a custom renderer should draw text with the same font and size.

## Testing

```bash
make test           # all tests, headless
make test-window    # also image, cursor and clipboard tests; opens windows
make memory-test    # RSS and tracemalloc growth
```

`pymui.testing` drives a UI without a window, for testing your own code:

```python
from pymui import testing

testing.click(ctx, ui, x, y)             # ui(ctx) builds the frame
testing.type_text(ctx, ui, "hello")
testing.press(ctx, ui, pymui.Key.TAB)
assert "Saved" in testing.drawn_text(ctx)
assert ctx.overflowed == []              # no NOSCROLL window or panel clipped its content
```

Screenshots need a window. `app.run(png="out.png")` builds a few frames, saves the last and quits; the new examples take `--png PATH` for this. `app.screenshot(path)` saves the next frame. For lower-level use, `render(ctx, bg, present=False)`, then `renderer_read_pixels()`, then `renderer_present()`.

See [doc/development.md](doc/development.md) for valgrind, AddressSanitizer and benchmark instructions.

## Contributing

Setup, the checklist for adding wrapper methods, and test-writing notes are in [doc/development.md](doc/development.md). Design and the safety layer are in [doc/architecture.md](doc/architecture.md).

## API Reference

The type stubs in [`src/pymui/pymui.pyi`](src/pymui/pymui.pyi) list every class, method and signature. By area:

| Area | Names |
|-|-|
| Frame | `begin`, `end`, `abort_frame`, `in_frame`, `with ctx:` |
| Containers | `window`, `popup`, `panel`, `begin_*`/`end_*`, `open_popup`, `get_current_container`, `get_container`, `bring_to_front` |
| Widgets | `button`, `checkbox`, `slider`, `number`, `textbox`, `label`, `text`, `header`, `treenode` |
| Layout | `layout_row`, `layout_width`, `layout_height`, `column`, `layout_set_next`, `layout_next` |
| IDs | `id_scope`, `push_id`, `pop_id`, `get_id`, `key=` arguments |
| Custom widgets | `update_control`, `draw_control_frame`, `draw_control_text`, `draw_rect`, `draw_box`, `draw_text`, `draw_icon`, `draw_image`, `image`, `mouse_over` |
| Composite widgets | `pymui.widgets`: `menu_bar`, `MenuItem`, `tabs`, `combo`, `listbox`, `progress_bar`, `modal`, `tooltip`, `root_window`, `fit_height`, `rows` |
| Input state | `hover`, `focus`, `editing`, `overflowed`, `mouse_pos`, `mouse_delta`, `mouse_down`, `mouse_pressed`, `key_down`, `key_pressed` |
| Input | `input_mousemove`, `input_mousedown`, `input_mouseup`, `input_scroll`, `input_keydown`, `input_keyup`, `input_text`, `input_copy`, `input_cut`, `input_paste` |
| Rendering | `render`, `renderer_init_window`, `renderer_resize`, `renderer_shutdown`, `renderer_get_scale`, `renderer_read_pixels`, `next_command`, `load_font`, `reset_font`, `Image` |
| Events | `poll_event`, `wait_event`, `Event`, `EventType`, `Mod` |
| Desktop | `get_clipboard_text`, `set_clipboard_text`, `set_cursor`, `Cursor` |
| Themes | `pymui.themes`: `Theme`, `DARK`, `LIGHT`, `MIDNIGHT`, `FOREST`, `SEPIA`, `HIGH_CONTRAST`, `THEMES`, `Theme.apply`, `Theme.from_context` |
| App | `pymui.app.App`: `frame`, `run`, `step`, `quit`, `redraw`, `redraw_in`, `theme`, `shortcut`, `screenshot`, `drop_file`, `handle_event`; `shortcut_label`, `write_png` |
| Testing | `pymui.testing`: `run_frame`, `commands`, `drawn_text`, `click`, `press`, `type_text`, `sdl_event` |

### Result Flags

Bit flags; `0` means no interaction.

```python
pymui.Result.ACTIVE   # Widget is active
pymui.Result.SUBMIT   # Widget was submitted (Enter key, etc.)
pymui.Result.CHANGE   # Widget value changed
```

### Options

```python
pymui.Option.ALIGNCENTER   # Center-align content
pymui.Option.ALIGNRIGHT    # Right-align content
pymui.Option.NOINTERACT    # Disable interaction
pymui.Option.NOFRAME       # Don't draw frame
pymui.Option.NORESIZE      # Disable resizing
pymui.Option.NOSCROLL      # Disable scrolling
pymui.Option.NOCLOSE       # Disable close button
pymui.Option.NOTITLE       # Don't draw title
pymui.Option.HOLDFOCUS     # Hold focus
pymui.Option.AUTOSIZE      # Auto-size to content
pymui.Option.POPUP         # Popup window
pymui.Option.CLOSED        # Window is closed
pymui.Option.EXPANDED      # Header is expanded
```

## Troubleshooting

### Common Issues

**Import Error**: `ImportError: cannot import name 'pymui'`

```bash
# Make sure you've built the project
make build

# Check which extension Python imports
uv run python -c "import pymui.pymui as m; print(m.__file__)"
```

**`RuntimeError` or `DuplicateIDError` from a widget call**: pymui checks microui's preconditions and raises instead of letting microui abort. See [Errors Instead of Aborts](#errors-instead-of-aborts).

**`Fatal error: ... assertion ... failed` from microui**: a precondition pymui does not check yet. Please report it with the call that triggered it.

**Non-ASCII text draws as boxes**: the bundled font is ASCII-only; call `pymui.load_font()` (see [Fonts and Unicode](#fonts-and-unicode)).

### Getting Help

- Check the [documentation](doc/)

- Review [examples](examples/)

- Search [issues](https://github.com/shakfu/pymui/issues)

- Read the [microui usage guide](doc/usage.md)

## License

microui-py is released under the MIT License. See [LICENSE](LICENSE) for details.

The underlying microui library is also MIT licensed.

## Acknowledgments

- [rxi](https://github.com/rxi) for creating the excellent microui library

- The Cython team for making Python-C integration seamless

- Contributors and testers who helped improve microui-py

---

**Happy UI building with microui-py! 🎨🐍**
