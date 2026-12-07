"""SDL2 window and event loop for pymui.

`App` owns the window, translates SDL events into microui input, runs one
UI frame per iteration, and renders with the bundled OpenGL renderer.

    from pymui.app import App

    def frame(ctx):
        with ctx.window("Hello", 10, 10, 200, 100) as win:
            if win.is_open and ctx.button("Quit"):
                app.quit()

    app = App("demo")
    app.run(frame)
"""

from __future__ import annotations

import struct
import sys
import threading
import time
import zlib
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from .pymui import (
    Color,
    Context,
    Event,
    EventType,
    Mod,
    poll_event,
    render,
    renderer_init_window,
    renderer_present,
    renderer_read_pixels,
    renderer_resize,
    renderer_shutdown,
    wait_event,
    wake,
)

if TYPE_CHECKING:
    from .themes import Theme

# Pixels scrolled per wheel notch; matches the microui C demo.
SCROLL_STEP = 30

# Modifier for clipboard shortcuts: Cmd on macOS, Ctrl elsewhere.
COMMAND_MOD = Mod.GUI if sys.platform == "darwin" else Mod.CTRL

# Frames `run(png=...)` builds before saving one; hover and popups settle a frame late.
PNG_SETTLE_FRAMES = 3

_MOD_NAMES = [
    (Mod.CTRL, "Ctrl"),
    (Mod.ALT, "Option" if sys.platform == "darwin" else "Alt"),
    (Mod.SHIFT, "Shift"),
    (Mod.GUI, "Cmd" if sys.platform == "darwin" else "Super"),
]


def _keycode(key: str | int) -> int:
    if isinstance(key, str):
        if len(key) != 1:
            raise ValueError("key must be one character or an SDL keycode")
        return ord(key.lower())
    return key


_KEY_NAMES = {
    ord(" "): "Space",
    8: "Backspace",
    9: "Tab",
    13: "Return",
    27: "Escape",
    127: "Delete",
}


def shortcut_label(key: str | int, mod: int = 0) -> str:
    """Text for a shortcut hint, such as "Cmd+N" on macOS or "Ctrl+N" elsewhere."""
    names = [name for bit, name in _MOD_NAMES if mod & bit]
    code = _keycode(key)
    names.append(
        _KEY_NAMES.get(code) or (chr(code).upper() if 32 < code < 127 else f"#{code}")
    )
    return "+".join(names)


def write_png(path: str | Path, width: int, height: int, rgba: bytes) -> None:
    """Write RGBA pixels, rows top to bottom, as an opaque 8-bit RGB PNG."""
    if len(rgba) != width * height * 4:
        raise ValueError("rgba must hold width * height * 4 bytes")
    rgb = bytearray(width * height * 3)
    for c in range(3):
        rgb[c::3] = rgba[c::4]
    row = width * 3
    raw = b"".join(b"\0" + rgb[y * row : (y + 1) * row] for y in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class App:
    """Run `frame(ctx)` once per frame in an SDL window.

    Override `frame` in a subclass, or pass a callable to `run`.

    Args:
        title: Window title.
        width, height: Initial window size in pixels.
        bg: Clear color. Mutable: assign `app.bg` to change it.
        resizable: Allow the user to resize the window.
        max_fps: Frame-rate cap, or None for none. The renderer requests
            vsync, but drivers and compositors may ignore it; without a cap
            the loop would then redraw as fast as the CPU allows.
        theme: A `pymui.themes.Theme` for the style colors and `bg`. Mutable:
            assign `app.theme` to switch. An explicit `bg` overrides its background.
        idle_timeout: If set, wait up to this many seconds for input
            before each frame, instead of redrawing continuously. One extra
            frame follows each input, because some microui state (hover,
            popups) settles a frame late. Call `redraw()` after changing
            state from outside the UI.
    """

    def __init__(
        self,
        title: str = "pymui",
        width: int = 800,
        height: int = 600,
        *,
        bg: Color | None = None,
        resizable: bool = True,
        max_fps: float | None = 120,
        idle_timeout: float | None = None,
        theme: Theme | None = None,
    ) -> None:
        self.title = title
        self.width = width
        self.height = height
        self.resizable = resizable
        self.bg = bg if bg is not None else Color(90, 95, 100)
        self.ctx = Context()
        self.ctx.set_viewport(width, height)
        self._theme: Theme | None = None
        if theme is not None:
            self.theme = theme
            if bg is not None:
                self.bg = bg
        self.running = False
        self.max_fps = max_fps
        self.idle_timeout = idle_timeout
        self.focused = True
        self._next_frame = 0.0
        self._redraw = True
        self._keys: list[tuple[int, int, int]] = []  # (ctx.frame, keycode, mod)
        self._capture: Path | None = None
        self._deadline: float | None = None  # time.monotonic() of a requested frame

    @property
    def theme(self) -> Theme | None:
        """The theme last assigned, or None for microui's default style."""
        return self._theme

    @theme.setter
    def theme(self, theme: Theme) -> None:
        theme.apply(self.ctx)
        self.bg = theme.bg
        self._theme = theme
        self.redraw()

    @property
    def max_fps(self) -> float | None:
        return self._max_fps

    @max_fps.setter
    def max_fps(self, value: float | None) -> None:
        if value is not None and not value > 0:
            raise ValueError("max_fps must be positive or None")
        self._max_fps = value

    def frame(self, ctx: Context) -> None:
        """Build one frame of UI. Called between ctx.begin() and ctx.end()."""
        raise NotImplementedError("override frame() or pass a callable to run()")

    def quit(self) -> None:
        """Stop the loop after the current frame."""
        self.running = False

    def redraw(self) -> None:
        """Build the next frame without waiting for input (see `idle_timeout`).

        Safe from a worker thread, which also interrupts the wait.
        """
        self._redraw = True
        if threading.current_thread() is not threading.main_thread():
            wake()

    def redraw_in(self, seconds: float) -> None:
        """Build a frame within `seconds` even without input (see `idle_timeout`).

        For animation and delays. The earliest pending request wins. Call from
        the main thread; worker threads use `redraw()`.
        """
        due = time.monotonic() + max(seconds, 0.0)
        if self._deadline is None or due < self._deadline:
            self._deadline = due

    def shortcut(self, key: str | int, mod: int = 0) -> bool:
        """True once if `key` was pressed with exactly the `Mod` bits `mod` before this frame.

        Call it inside `frame()`. `key` is one character ("n", "5") or an SDL
        keycode; use `COMMAND_MOD` for Cmd on macOS and Ctrl elsewhere. A
        shortcut without Ctrl, Alt or Cmd is ignored while a textbox has focus,
        so typing is not taken as a command.
        """
        code, mod = _keycode(key), _mod_groups(mod)
        if not mod & (Mod.CTRL | Mod.ALT | Mod.GUI) and self.ctx.editing:
            return False
        frame = self.ctx.frame
        for i, (f, k, m) in enumerate(self._keys):
            if f == frame - 1 and k == code and m == mod:
                del self._keys[i]
                return True
        return False

    def screenshot(self, path: str | Path) -> None:
        """Save the next rendered frame to `path` as a PNG, in device pixels."""
        self._capture = Path(path)
        self.redraw()

    def drop_file(self, path: str) -> None:
        """Called when a file is dropped on the window. Override to handle it."""

    def handle_event(self, event: Event) -> None:
        """Forward one event to the context."""
        ctx = self.ctx
        t = event.type
        if t == EventType.KEYDOWN:
            # Kept for one frame; see `shortcut`.
            self._keys = [k for k in self._keys if k[0] == ctx.frame]
            self._keys.append((ctx.frame, event.keycode, _mod_groups(event.mod)))
        if t == EventType.QUIT:
            self.quit()
        elif t == EventType.MOUSEMOTION:
            ctx.input_mousemove(event.x, event.y)
        elif t == EventType.MOUSEWHEEL:
            ctx.input_scroll(event.x * SCROLL_STEP, event.y * -SCROLL_STEP)
        elif t == EventType.TEXT:
            ctx.input_text(event.text)
        elif t == EventType.MOUSEDOWN and event.button:
            ctx.input_mousedown(event.x, event.y, event.button)
        elif t == EventType.MOUSEUP and event.button:
            ctx.input_mouseup(event.x, event.y, event.button)
        elif (
            t == EventType.KEYDOWN
            and event.mod & COMMAND_MOD
            and event.keycode in _CLIPBOARD
        ):
            _CLIPBOARD[event.keycode](ctx)
        elif t == EventType.KEYDOWN and event.key:
            ctx.input_keydown(event.key)
        elif t == EventType.KEYUP and event.key:
            ctx.input_keyup(event.key)
        elif t == EventType.RESIZE:
            self.width, self.height = event.x, event.y
            renderer_resize(self.width, self.height)
            ctx.set_viewport(self.width, self.height)
        elif t == EventType.DROPFILE:
            self.drop_file(event.text)
        elif t == EventType.FOCUS_GAINED:
            self.focused = True
        elif t == EventType.FOCUS_LOST:
            self.focused = False
            # The release events go to whichever window has focus now.
            ctx.input_keyup(ctx.key_down)
            pos = ctx.mouse_pos
            ctx.input_mouseup(pos.x, pos.y, ctx.mouse_down)

    def step(self, frame: Callable[[Context], None]) -> None:
        """Handle pending events, build one frame, and render it.

        With `idle_timeout` set, first wait for an event unless a redraw is
        due; a `redraw_in` deadline shortens the wait.
        """
        had_input = False
        if self.idle_timeout is not None and not self._redraw:
            timeout = self.idle_timeout
            if self._deadline is not None:
                timeout = min(timeout, max(self._deadline - time.monotonic(), 0.0))
            event = wait_event(timeout)
            if event is not None:
                self.handle_event(event)
                had_input = True
        if self._deadline is not None and time.monotonic() >= self._deadline:
            self._deadline = None
        while (event := poll_event()) is not None:
            self.handle_event(event)
            had_input = True
        self._redraw = had_input
        with self.ctx:
            frame(self.ctx)
        render(self.ctx, self.bg, present=False)
        if self._capture is not None:
            path, self._capture = self._capture, None
            write_png(path, *renderer_read_pixels())
        renderer_present()
        self._limit_rate()

    def _limit_rate(self) -> None:
        """Sleep until the next frame slot. A late frame resets the schedule
        instead of being followed by a burst of catch-up frames."""
        if self._max_fps is None:
            return
        interval = 1.0 / self._max_fps
        now = time.perf_counter()
        if now < self._next_frame:
            time.sleep(self._next_frame - now)
            self._next_frame += interval
        else:
            self._next_frame = now + interval

    def run(
        self,
        frame: Callable[[Context], None] | None = None,
        *,
        png: str | Path | None = None,
    ) -> None:
        """Open the window and loop until `quit()` or the window closes.

        With `png`, build `PNG_SETTLE_FRAMES` frames, save the last to `png`, and quit.

        Raises:
            RuntimeError: If SDL or the window cannot be initialized.
        """
        frame = frame if frame is not None else self.frame
        renderer_init_window(self.title, self.width, self.height, self.resizable)
        try:
            self.running = True
            built = 0
            while self.running:
                if png is not None:
                    self._redraw = True  # do not wait for input
                    if built == PNG_SETTLE_FRAMES - 1:
                        self.screenshot(png)
                self.step(frame)
                built += 1
                if png is not None and built == PNG_SETTLE_FRAMES:
                    self.quit()
        finally:
            self.running = False
            renderer_shutdown()


def _mod_groups(mod: int) -> int:
    """Widen each left or right modifier bit to its `Mod` group: SDL sets one side."""
    return sum(
        group for group in (Mod.SHIFT, Mod.CTRL, Mod.ALT, Mod.GUI) if mod & group
    )


_CLIPBOARD = {
    ord("c"): Context.input_copy,
    ord("x"): Context.input_cut,
    ord("v"): Context.input_paste,
    ord("a"): Context.input_select_all,
}
