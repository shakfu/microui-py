#!/usr/bin/env python3
"""The smallest app: a window, a few controls and a counter."""

from pymui import Option, widgets
from pymui.app import App


class Hello(App):
    def __init__(self):
        super().__init__("Hello", 420, 140, idle_timeout=1.0)
        self.notifications = True
        self.clicks = 0

    def frame(self, ctx):
        with widgets.root_window(ctx):
            ctx.layout_row([-1], 0)
            ctx.label("A native window, a few controls and no Python dependencies.")
            _, self.notifications = ctx.checkbox("Notifications", self.notifications)
            ctx.layout_row([100, -1], 0)
            if ctx.button("Click me", opt=Option.ALIGNCENTER):
                self.clicks += 1
            ctx.label(f"Clicked {self.clicks} times")


if __name__ == "__main__":
    Hello().run()
