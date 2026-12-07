#!/usr/bin/env python3
"""Log viewer: a long, filtered, live list with menus and shortcuts.

    python examples/logview.py [--file PATH] [--theme NAME] [--png PATH]

Without --file it shows a synthetic log. With --file it follows the file as
it grows, like `tail -f`.

What it shows:
- `widgets.rows`: only the visible lines of 50,000 are laid out.
- `App.redraw_in`: the source is polled 10 times a second, without a thread.
- `App.shortcut` and `ctx.editing`: Space and 1-4 act unless the filter box
  has focus, where they are typed instead. Cmd/Ctrl shortcuts always work.
- `widgets.MenuItem`: checked, disabled and hinted menu items.
- `draw_control_text` with a `Color`, `widgets.fit_height`, and a
  `widgets.modal` that fits its content.
- `pymui.themes`: the Theme menu, or Cmd/Ctrl+T to cycle, switches at run
  time. The level colors follow the theme's `dark` flag.
"""

from __future__ import annotations

import argparse
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pymui import Color, ColorIndex, Key, Option, Vec2, themes, widgets
from pymui.app import COMMAND_MOD, App, shortcut_label
from pymui.widgets import MenuItem

LEVELS = ["DEBUG", "INFO", "WARN", "ERROR"]
# Level colors for dark and light themes, keyed by Theme.dark.
LEVEL_COLORS = {
    True: [Color(140, 140, 140), Color(120, 180, 240), Color(240, 190, 80), Color(240, 100, 90)],
    False: [Color(110, 110, 110), Color(30, 100, 190), Color(165, 105, 0), Color(200, 40, 40)],
}
MAX_LINES = 200_000  # the oldest half is dropped past this
POLL = 0.1  # seconds between reads of the source
MESSAGES = [
    "request {n} served in {ms} ms",
    "cache miss for key user:{n}",
    "retrying upstream call ({k} of 3)",
    "connection pool at {n}% capacity",
    "worker {n} restarted",
    "slow query: {ms} ms",
]


@dataclass
class Line:
    t: float
    level: int  # index into LEVELS
    text: str


class Synthetic:
    """Seeded fake log: about `rate` lines a second, mostly INFO."""

    def __init__(self, seed: int = 1, rate: float = 40.0) -> None:
        self.rng = random.Random(seed)
        self.rate = rate
        self.t = 0.0

    def lines(self, n: int) -> list[Line]:
        out = []
        for _ in range(n):
            self.t += self.rng.expovariate(self.rate)
            level = self.rng.choices(range(4), weights=[20, 65, 10, 5])[0]
            msg = self.rng.choice(MESSAGES).format(
                n=self.rng.randint(1, 99), k=self.rng.randint(1, 3), ms=self.rng.randint(1, 900)
            )
            out.append(Line(self.t, level, msg))
        return out

    def read(self, dt: float) -> list[Line]:
        return self.lines(self.rng.randint(0, round(2 * self.rate * dt)))


class FileTail:
    """New complete lines of a text file. A line's level is the first level name in it."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.pos = 0
        self.partial = ""
        self.start = time.monotonic()

    def read(self, dt: float) -> list[Line]:
        try:
            with self.path.open(encoding="utf-8", errors="replace") as f:
                f.seek(0, 2)
                if f.tell() < self.pos:  # truncated or replaced: start over
                    self.pos, self.partial = 0, ""
                f.seek(self.pos)
                chunk = f.read()
                self.pos = f.tell()
        except OSError:
            return []
        *done, self.partial = (self.partial + chunk).split("\n")
        now = time.monotonic() - self.start
        return [Line(now, _guess_level(s), s) for s in done]


def _guess_level(text: str) -> int:
    upper = text.upper()
    for i in reversed(range(4)):
        if LEVELS[i] in upper:
            return i
    return 1


class LogView(App):
    def __init__(self, source=None, backlog: int = 50_000, theme: themes.Theme = themes.DARK) -> None:
        super().__init__("Log viewer", 760, 520, idle_timeout=1.0, theme=theme)
        self.source = source if source is not None else Synthetic()
        self.lines: list[Line] = []
        if isinstance(self.source, Synthetic):
            self.lines = self.source.lines(backlog)
        self.counts = [0] * 4
        for line in self.lines:
            self.counts[line.level] += 1
        self.shown_levels = [True] * 4
        self.filter = ""
        self.paused = False
        self.follow = True
        self.confirm_clear = False
        self.focus_filter = False
        self._last_poll = time.monotonic()
        self._key: tuple = ()
        self._shown: list[int] = []
        self._scanned = 0

    # -- data ------------------------------------------------------------

    def poll(self, now: float) -> None:
        """Read the source if POLL seconds have passed, then ask for the next poll."""
        if not self.paused and now - self._last_poll >= POLL:
            self.append(self.source.read(now - self._last_poll))
            self._last_poll = now
        if not self.paused:
            self.redraw_in(POLL)

    def append(self, new: list[Line]) -> None:
        for line in new:
            self.counts[line.level] += 1
        self.lines.extend(new)
        if len(self.lines) > MAX_LINES:
            del self.lines[: len(self.lines) // 2]
            self._key = ()  # indices shifted

    def clear(self) -> None:
        self.lines, self.counts, self._key = [], [0] * 4, ()

    def shown(self) -> list[int]:
        """Indices of lines that pass the filter. Only new lines are scanned
        unless the filter or levels changed."""
        key = (self.filter.lower(), tuple(self.shown_levels))
        if key != self._key:
            self._key, self._shown, self._scanned = key, [], 0
        needle, levels = key
        for i in range(self._scanned, len(self.lines)):
            line = self.lines[i]
            if levels[line.level] and needle in line.text.lower():
                self._shown.append(i)
        self._scanned = len(self.lines)
        return self._shown

    @property
    def level_colors(self) -> list[Color]:
        return LEVEL_COLORS[self.theme is None or self.theme.dark]

    def next_theme(self) -> None:
        order = list(themes.THEMES.values())
        i = order.index(self.theme) if self.theme in order else -1
        self.theme = order[(i + 1) % len(order)]

    def toggle_level(self, i: int) -> None:
        self.shown_levels[i] = not self.shown_levels[i]

    # -- frame -----------------------------------------------------------

    def frame(self, ctx) -> None:
        self.poll(time.monotonic())
        self.run_shortcuts()
        with widgets.root_window(ctx):
            self.menus(ctx)
            self.toolbar(ctx)
            self.stats(ctx)
            self.log_list(ctx)
        if self.confirm_clear:
            self.clear_dialog(ctx)

    def run_shortcuts(self) -> None:
        for a in ACTIONS:
            if a.key and self.shortcut(a.key, a.mod) and a.enabled(self):
                a.run(self)
                return

    def menus(self, ctx) -> None:
        items: dict[str, list[MenuItem | None]] = {}
        for a in ACTIONS:
            entries = items.setdefault(a.menu, [])
            if a.separator:
                entries.append(None)
            entries.append(a.menu_item(self))
        if chosen := widgets.menu_bar(ctx, items):
            BY_MENU[chosen].run(self)

    def toolbar(self, ctx) -> None:
        ctx.layout_row([50, -170, 80, -1], 0)
        ctx.label("Filter")
        _, self.filter = ctx.textbox(self.filter, 128, key="filter")
        if self.focus_filter:
            ctx.set_focus(ctx.get_id("filter"))
            self.focus_filter = False
        if ctx.button("Resume" if self.paused else "Pause", opt=Option.ALIGNCENTER):
            self.paused = not self.paused
        ctx.label("Space: text" if ctx.editing else "Space: pause")

    def stats(self, ctx) -> None:
        names = [f"stat{i}" for i in range(4)]
        ctx.layout_row([-1], 0)
        ctx.layout_row([120, 120, 120, -1], widgets.fit_height(ctx, *names))
        for i, name in enumerate(names):
            with ctx.panel(name, Option.NOSCROLL):
                ctx.layout_row([-1], 0)
                ctx.draw_control_text(LEVELS[i], ctx.layout_next(), self.level_colors[i])
                ctx.label(f"{self.counts[i]:,}")

    def log_list(self, ctx) -> None:
        shown = self.shown()
        ctx.layout_row([-1], -26)
        with ctx.panel("log") as panel:
            with widgets.rows(ctx, len(shown)) as visible:
                for i in visible:
                    line = self.lines[shown[i]]
                    ctx.layout_row([70, 60, -1], 0)
                    ctx.draw_control_text(f"{line.t:9.3f}", ctx.layout_next(), ColorIndex.TEXT)
                    ctx.draw_control_text(LEVELS[line.level], ctx.layout_next(), self.level_colors[line.level])
                    ctx.label(line.text)
            if self.follow and not self.paused:
                # After rows(), which reads the scroll microui clamped this frame.
                # The next frame clamps this value to the end.
                panel.scroll = Vec2(panel.scroll.x, 1 << 30)
        state = "paused" if self.paused else ("following" if self.follow else "live")
        ctx.layout_row([-1], 0)
        ctx.label(f"{len(shown):,} of {len(self.lines):,} lines shown, {state}")

    def clear_dialog(self, ctx) -> None:
        with widgets.modal(ctx, "Clear log", 280):
            ctx.layout_row([-1], 0)
            ctx.text(f"Delete all {len(self.lines):,} lines? New lines keep arriving.")
            ctx.layout_row([120, -1], 0)
            if ctx.button("Clear", opt=Option.ALIGNCENTER) or ctx.key_pressed & Key.RETURN:
                self.clear()
                self.confirm_clear = False
            if ctx.button("Cancel", opt=Option.ALIGNCENTER) or ctx.key_pressed & Key.ESCAPE:
                self.confirm_clear = False


# -- the action table ----------------------------------------------------


@dataclass(frozen=True)
class Action:
    menu: str
    label: str
    run: Callable[[LogView], None]
    key: str = ""
    mod: int = 0
    checked: Callable[[LogView], bool] | None = None
    enabled: Callable[[LogView], bool] = lambda v: True
    separator: bool = False

    def menu_item(self, view: LogView) -> MenuItem:
        return MenuItem(
            self.label,
            shortcut=shortcut_label(self.key, self.mod) if self.key else "",
            checked=self.checked(view) if self.checked else None,
            enabled=self.enabled(view),
        )


def _level_action(i: int) -> Action:
    return Action("View", f"Show {LEVELS[i]}", lambda v: v.toggle_level(i), str(i + 1),
                  checked=lambda v: v.shown_levels[i], separator=i == 0)  # fmt: skip


def _theme_action(t: themes.Theme, first: bool) -> Action:
    return Action("Theme", t.name.capitalize(), lambda v: setattr(v, "theme", t),
                  checked=lambda v: v.theme is t, separator=first)  # fmt: skip


# fmt: off
ACTIONS: list[Action] = [
    Action("Log", "Clear...", lambda v: setattr(v, "confirm_clear", True), "k", COMMAND_MOD, enabled=lambda v: bool(v.lines)),
    Action("Log", "Quit", LogView.quit, "q", COMMAND_MOD, separator=True),
    Action("Edit", "Find", lambda v: setattr(v, "focus_filter", True), "f", COMMAND_MOD),
    Action("Edit", "Clear filter", lambda v: setattr(v, "filter", ""), enabled=lambda v: bool(v.filter)),
    Action("View", "Pause", lambda v: setattr(v, "paused", not v.paused), " ", checked=lambda v: v.paused),
    Action("View", "Follow end", lambda v: setattr(v, "follow", not v.follow), "e", checked=lambda v: v.follow),
    *(_level_action(i) for i in range(4)),
    Action("Theme", "Next theme", LogView.next_theme, "t", COMMAND_MOD),
    *(_theme_action(t, first=i == 0) for i, t in enumerate(themes.THEMES.values())),
]
# fmt: on
BY_MENU = {(a.menu, a.label): a for a in ACTIONS}


def main() -> None:
    parser = argparse.ArgumentParser(description="pymui log viewer.")
    parser.add_argument("--file", type=Path, help="follow this file instead of a synthetic log")
    parser.add_argument("--theme", choices=themes.THEMES, default="dark")
    parser.add_argument("--png", help="save one frame to this PNG file and quit")
    args = parser.parse_args()
    theme = themes.THEMES[args.theme]
    view = LogView(FileTail(args.file), theme=theme) if args.file else LogView(theme=theme)
    view.run(png=args.png)


if __name__ == "__main__":
    main()
