#!/usr/bin/env python3
"""A dashboard: tabs, metrics, bar charts, a live feed and a sortable table.

The live feed comes from a worker thread. The app redraws only on input or
when the thread calls `redraw()`, which wakes the event loop, so it idles at
no CPU cost between samples.

    python examples/dashboard.py [--png PATH]
"""

from __future__ import annotations

import argparse
import random
import threading
from collections import deque

from pymui import Color, ColorIndex, Option, Rect, widgets
from pymui.app import App

ACCENT = Color(90, 160, 230)
UP = Color(90, 190, 110)
DOWN = Color(230, 100, 90)
COLUMNS = [("Region", 160), ("Orders", 100), ("Revenue", -1)]
FEED_LEN = 60


class Dashboard(App):
    def __init__(self, seed: int = 7) -> None:
        super().__init__("Dashboard", 720, 520, idle_timeout=1.0)
        rng = random.Random(seed)
        self.tab = 0
        self.weekly = [rng.uniform(20, 80) for _ in range(12)]
        self.channels = [("Search", 52), ("Direct", 31), ("Social", 17)]
        self.rows = [
            (f"Region {i:03d}", rng.randint(10, 999), rng.uniform(1e3, 9e4))
            for i in range(2000)
        ]
        self.sort_col, self.sort_desc = 0, False
        self.feed: deque[float] = deque([50.0] * FEED_LEN, maxlen=FEED_LEN)
        self.feed_lock = threading.Lock()
        self._rng = rng
        self._stop = threading.Event()

    # -- live feed -------------------------------------------------------

    def tick(self) -> None:
        """Append one sample. The worker thread calls this; tests call it directly."""
        with self.feed_lock:
            last = self.feed[-1]
            self.feed.append(min(max(last + self._rng.uniform(-8, 8), 0), 100))
        self.redraw()

    def _feed_loop(self) -> None:
        while not self._stop.wait(0.25):
            self.tick()

    def run(self, frame=None, **kwargs) -> None:
        worker = threading.Thread(target=self._feed_loop, daemon=True)
        worker.start()
        try:
            super().run(frame, **kwargs)
        finally:
            self._stop.set()
            worker.join()

    # -- frame -----------------------------------------------------------

    def frame(self, ctx) -> None:
        with widgets.root_window(ctx):
            self.tab = widgets.tabs(ctx, "tabs", ["Overview", "Orders"], self.tab)
            if self.tab == 0:
                self.overview(ctx)
            else:
                self.orders(ctx)

    def overview(self, ctx) -> None:
        with self.feed_lock:
            feed = list(self.feed)
        metrics = [
            ("Revenue", "$48.2k", "+12.5%"),
            ("Orders", "1,284", "-3.1%"),
            ("Live", f"{feed[-1]:.1f}", f"{feed[-1] - feed[-2]:+.1f}"),
        ]
        ctx.layout_row([-1], 0)
        ctx.label("Today")
        names = [f"metric{i}" for i in range(len(metrics))]
        ctx.layout_row([150, 150, -1], widgets.fit_height(ctx, *names))
        for i, (label, value, delta) in enumerate(metrics):
            with ctx.panel(f"metric{i}", Option.NOSCROLL):
                ctx.layout_row([-1], 0)
                ctx.label(label)
                ctx.label(value)
                draw_delta(ctx, delta)

        ctx.layout_row([-200, -1], 0)
        ctx.label("Weekly orders")
        ctx.label("Channels")
        ctx.layout_row([-200, -1], 160)
        bar_chart(ctx, self.weekly, 100)
        with ctx.panel("channels", Option.NOSCROLL):
            total = sum(v for _, v in self.channels)
            for name, value in self.channels:
                ctx.layout_row([60, -1], 0)
                ctx.label(name)
                widgets.progress_bar(ctx, value / total)

        ctx.layout_row([-1], 0)
        ctx.label("Live feed (worker thread, 4 samples a second)")
        ctx.layout_row([-1], -1)
        bar_chart(ctx, feed, 100, gap=1)

    def orders(self, ctx) -> None:
        widths = [w for _, w in COLUMNS]
        ctx.layout_row(widths, 0)
        for i, (title, _) in enumerate(COLUMNS):
            arrow = ("  v" if self.sort_desc else "  ^") if i == self.sort_col else ""
            if ctx.button(title + arrow, key=f"col{i}"):
                if i == self.sort_col:
                    self.sort_desc = not self.sort_desc
                else:
                    self.sort_col, self.sort_desc = i, False
                self.rows.sort(key=lambda r: r[self.sort_col], reverse=self.sort_desc)
        ctx.layout_row([-1], -1)
        with ctx.panel("orders"):
            # Only the visible rows are laid out; the panel scrolls over all of them.
            with widgets.rows(ctx, len(self.rows)) as visible:
                for i in visible:
                    region, n, revenue = self.rows[i]
                    ctx.layout_row(widths, 0)
                    ctx.label(region)
                    right, text = Option.ALIGNRIGHT, ColorIndex.TEXT
                    ctx.draw_control_text(f"{n:,}", ctx.layout_next(), text, right)
                    ctx.draw_control_text(f"${revenue:,.0f}", ctx.layout_next(), text, right)


def draw_delta(ctx, delta: str) -> None:
    """Draw a signed change such as "+1.5%", green if it rose, red if it fell."""
    color = DOWN if delta.startswith("-") else UP
    ctx.draw_control_text(delta, ctx.layout_next(), color)


def bar_chart(ctx, values: list[float], top: float, gap: int = 4) -> None:
    """Bars scaled so `top` fills the height, in the next layout cell."""
    r = ctx.layout_next()
    ctx.draw_rect(r, ctx.style.get_color(ColorIndex.BASE))
    if not values or r.w <= 0:
        return
    pitch = r.w / len(values)
    for i, v in enumerate(values):
        h = int(r.h * min(max(v / top, 0), 1))
        x = r.x + int(i * pitch)
        w = max(int(pitch) - gap, 1)
        ctx.draw_rect(Rect(x, r.y + r.h - h, w, h), ACCENT)


def main() -> None:
    parser = argparse.ArgumentParser(description="A pymui dashboard.")
    parser.add_argument("--png", help="save one frame to this PNG file and quit")
    Dashboard().run(png=parser.parse_args().png)


if __name__ == "__main__":
    main()
