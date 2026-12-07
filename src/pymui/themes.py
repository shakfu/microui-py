"""Color themes: microui style colors plus the window background.

    from pymui import themes

    themes.LIGHT.apply(ctx)     # style colors only
    app.theme = themes.LIGHT    # style colors and App.bg

A theme sets every `ColorIndex`. Derive one with `dataclasses.replace` or
`Theme.from_context`. Applying a theme between frames keeps a frame from
mixing old and new colors.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .pymui import Color, ColorIndex, Context

_RGBA = tuple[int, int, int, int]

# Every style slot, in ColorIndex order.
SLOTS = (
    ColorIndex.TEXT,
    ColorIndex.BORDER,
    ColorIndex.WINDOWBG,
    ColorIndex.TITLEBG,
    ColorIndex.TITLETEXT,
    ColorIndex.PANELBG,
    ColorIndex.BUTTON,
    ColorIndex.BUTTONHOVER,
    ColorIndex.BUTTONFOCUS,
    ColorIndex.BASE,
    ColorIndex.BASEHOVER,
    ColorIndex.BASEFOCUS,
    ColorIndex.SCROLLBASE,
    ColorIndex.SCROLLTHUMB,
)


@dataclass(frozen=True)
class Theme:
    """Style colors keyed by `ColorIndex`, as (r, g, b, a), and the background.

    `dark` tells applications which palette their own colors should use.
    """

    name: str
    colors: Mapping[int, _RGBA]
    background: _RGBA
    dark: bool

    def __post_init__(self) -> None:
        missing = [i for i in SLOTS if i not in self.colors]
        if missing:
            raise ValueError(f"theme {self.name!r} lacks ColorIndex values {missing}")

    def color(self, index: int) -> Color:
        return Color(*self.colors[index])

    @property
    def bg(self) -> Color:
        return Color(*self.background)

    def apply(self, ctx: Context) -> None:
        """Set every style color of `ctx`."""
        style = ctx.style
        for i in SLOTS:
            style.set_color(i, Color(*self.colors[i]))

    @classmethod
    def from_context(
        cls, ctx: Context, name: str, background: Color, dark: bool
    ) -> Theme:
        """Capture `ctx`'s current style colors."""
        style = ctx.style
        colors = {}
        for i in SLOTS:
            c = style.get_color(i)
            colors[i] = (c.r, c.g, c.b, c.a)
        bg = (background.r, background.g, background.b, background.a)
        return cls(name, colors, bg, dark)


def _theme(name: str, dark: bool, background: _RGBA, *colors: _RGBA) -> Theme:
    return Theme(name, dict(zip(SLOTS, colors, strict=True)), background, dark)


# microui's default style over App's default background, except BUTTONFOCUS:
# text on microui's 115 grey is 3.8:1, under WCAG AA's 4.5:1. Hover moves
# down with it to stay distinct.
DARK = _theme(
    "dark", True, (90, 95, 100, 255),
    (230, 230, 230, 255),  # TEXT
    (25, 25, 25, 255),     # BORDER
    (50, 50, 50, 255),     # WINDOWBG
    (25, 25, 25, 255),     # TITLEBG
    (240, 240, 240, 255),  # TITLETEXT
    (0, 0, 0, 0),          # PANELBG
    (75, 75, 75, 255),     # BUTTON
    (87, 87, 87, 255),     # BUTTONHOVER (microui: 95)
    (100, 100, 100, 255),  # BUTTONFOCUS (microui: 115)
    (30, 30, 30, 255),     # BASE
    (35, 35, 35, 255),     # BASEHOVER
    (40, 40, 40, 255),     # BASEFOCUS
    (43, 43, 43, 255),     # SCROLLBASE
    (30, 30, 30, 255),     # SCROLLTHUMB
)  # fmt: skip

LIGHT = _theme(
    "light", False, (232, 234, 237, 255),
    (25, 25, 25, 255),     # TEXT
    (165, 168, 172, 255),  # BORDER
    (246, 246, 246, 255),  # WINDOWBG
    (214, 217, 222, 255),  # TITLEBG
    (20, 20, 20, 255),     # TITLETEXT
    (0, 0, 0, 0),          # PANELBG
    (220, 222, 226, 255),  # BUTTON
    (204, 208, 214, 255),  # BUTTONHOVER
    (184, 190, 198, 255),  # BUTTONFOCUS
    (255, 255, 255, 255),  # BASE
    (250, 250, 252, 255),  # BASEHOVER
    (255, 255, 255, 255),  # BASEFOCUS
    (225, 227, 230, 255),  # SCROLLBASE
    (170, 174, 180, 255),  # SCROLLTHUMB
)  # fmt: skip

MIDNIGHT = _theme(
    "midnight", True, (16, 20, 34, 255),
    (220, 226, 240, 255),  # TEXT
    (8, 10, 18, 255),      # BORDER
    (28, 34, 54, 255),     # WINDOWBG
    (40, 60, 110, 255),    # TITLEBG
    (235, 240, 255, 255),  # TITLETEXT
    (0, 0, 0, 0),          # PANELBG
    (44, 54, 86, 255),     # BUTTON
    (56, 72, 118, 255),    # BUTTONHOVER
    (62, 96, 170, 255),    # BUTTONFOCUS
    (18, 22, 38, 255),     # BASE
    (24, 30, 50, 255),     # BASEHOVER
    (30, 38, 64, 255),     # BASEFOCUS
    (22, 28, 46, 255),     # SCROLLBASE
    (70, 96, 160, 255),    # SCROLLTHUMB
)  # fmt: skip

FOREST = _theme(
    "forest", True, (20, 30, 24, 255),
    (225, 235, 220, 255),  # TEXT
    (10, 16, 12, 255),     # BORDER
    (32, 46, 36, 255),     # WINDOWBG
    (52, 84, 56, 255),     # TITLEBG
    (240, 248, 235, 255),  # TITLETEXT
    (0, 0, 0, 0),          # PANELBG
    (50, 72, 54, 255),     # BUTTON
    (62, 90, 66, 255),     # BUTTONHOVER
    (74, 112, 66, 255),    # BUTTONFOCUS
    (22, 32, 25, 255),     # BASE
    (28, 40, 31, 255),     # BASEHOVER
    (34, 48, 37, 255),     # BASEFOCUS
    (26, 38, 29, 255),     # SCROLLBASE
    (90, 130, 80, 255),    # SCROLLTHUMB
)  # fmt: skip

SEPIA = _theme(
    "sepia", False, (222, 210, 186, 255),
    (60, 40, 24, 255),     # TEXT
    (160, 130, 95, 255),   # BORDER
    (246, 238, 220, 255),  # WINDOWBG
    (196, 166, 124, 255),  # TITLEBG
    (40, 26, 14, 255),     # TITLETEXT
    (0, 0, 0, 0),          # PANELBG
    (232, 218, 190, 255),  # BUTTON
    (222, 204, 170, 255),  # BUTTONHOVER
    (206, 182, 140, 255),  # BUTTONFOCUS
    (253, 249, 240, 255),  # BASE
    (250, 244, 230, 255),  # BASEHOVER
    (255, 252, 245, 255),  # BASEFOCUS
    (232, 220, 198, 255),  # SCROLLBASE
    (176, 148, 110, 255),  # SCROLLTHUMB
)  # fmt: skip

# White on black with yellow titles; focus is blue so white text stays legible.
HIGH_CONTRAST = _theme(
    "contrast", True, (0, 0, 0, 255),
    (255, 255, 255, 255),  # TEXT
    (255, 255, 255, 255),  # BORDER
    (0, 0, 0, 255),        # WINDOWBG
    (255, 210, 0, 255),    # TITLEBG
    (0, 0, 0, 255),        # TITLETEXT
    (0, 0, 0, 0),          # PANELBG
    (30, 30, 30, 255),     # BUTTON
    (60, 60, 60, 255),     # BUTTONHOVER
    (0, 80, 180, 255),     # BUTTONFOCUS
    (0, 0, 0, 255),        # BASE
    (20, 20, 20, 255),     # BASEHOVER
    (0, 40, 90, 255),      # BASEFOCUS
    (40, 40, 40, 255),     # SCROLLBASE
    (255, 210, 0, 255),    # SCROLLTHUMB
)  # fmt: skip

THEMES = {t.name: t for t in (DARK, LIGHT, MIDNIGHT, FOREST, SEPIA, HIGH_CONTRAST)}
