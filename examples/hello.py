#!/usr/bin/env python3
"""The smallest app: a window, a few controls and a counter.

    python examples/hello.py [--theme NAME] [--png PATH]
"""

import argparse

from pymui import Option, themes, widgets
from pymui.app import App


class Hello(App):
    def __init__(self, theme=themes.DARK):
        super().__init__("Hello", 420, 100, idle_timeout=1.0, theme=theme)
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


def main():
    parser = argparse.ArgumentParser(description="The smallest pymui app.")
    parser.add_argument("--theme", choices=themes.THEMES, default="dark")
    parser.add_argument("--png", help="save one frame to this PNG file and quit")
    args = parser.parse_args()
    Hello(themes.THEMES[args.theme]).run(png=args.png)


if __name__ == "__main__":
    main()
