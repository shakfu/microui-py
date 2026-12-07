"""pymui.themes and App.theme."""

import dataclasses

import pytest

import pymui
from pymui import ColorIndex, themes
from pymui.app import App


def rgba(c):
    return (c.r, c.g, c.b, c.a)


def test_dark_is_microui_default_with_accessible_focus():
    fresh = pymui.Context()
    got = themes.Theme.from_context(fresh, "x", themes.DARK.bg, True)
    differs = {i for i in themes.SLOTS if got.colors[i] != themes.DARK.colors[i]}
    assert differs == {ColorIndex.BUTTONHOVER, ColorIndex.BUTTONFOCUS}
    assert rgba(App().bg) == themes.DARK.background  # App's default background


@pytest.mark.parametrize("theme", list(themes.THEMES.values()), ids=list(themes.THEMES))
def test_apply_sets_every_slot(theme):
    ctx = pymui.Context()
    theme.apply(ctx)
    for i in themes.SLOTS:
        assert rgba(ctx.style.get_color(i)) == theme.colors[i]


def _luminance(rgb):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("theme", list(themes.THEMES.values()), ids=list(themes.THEMES))
def test_text_contrast_meets_wcag_aa(theme):
    """Text is drawn on these; 4.5:1 is WCAG AA for normal text."""
    c = theme.colors
    for under in (ColorIndex.WINDOWBG, ColorIndex.BUTTON, ColorIndex.BUTTONHOVER,
                  ColorIndex.BUTTONFOCUS, ColorIndex.BASE, ColorIndex.BASEFOCUS):
        assert _contrast(c[ColorIndex.TEXT], c[under]) >= 4.5, under
    assert _contrast(c[ColorIndex.TEXT], theme.background) >= 4.5
    assert _contrast(c[ColorIndex.TITLETEXT], c[ColorIndex.TITLEBG]) >= 4.5


def test_from_context_round_trip():
    ctx = pymui.Context()
    themes.LIGHT.apply(ctx)
    got = themes.Theme.from_context(ctx, "copy", themes.LIGHT.bg, False)
    assert dict(got.colors) == dict(themes.LIGHT.colors)
    assert got.background == themes.LIGHT.background


def test_theme_needs_every_slot():
    colors = dict(themes.DARK.colors)
    del colors[ColorIndex.BORDER]
    with pytest.raises(ValueError, match="BORDER|lacks"):
        dataclasses.replace(themes.DARK, colors=colors)


def test_app_theme_sets_style_and_background():
    app = App(theme=themes.LIGHT)
    assert app.theme is themes.LIGHT
    assert rgba(app.bg) == themes.LIGHT.background
    assert rgba(app.ctx.style.get_color(ColorIndex.TEXT)) == themes.LIGHT.colors[ColorIndex.TEXT]
    app._redraw = False
    app.theme = themes.DARK
    assert rgba(app.bg) == themes.DARK.background and app._redraw


def test_explicit_bg_overrides_theme_background():
    app = App(theme=themes.LIGHT, bg=pymui.Color(1, 2, 3))
    assert rgba(app.bg) == (1, 2, 3, 255)


def test_app_without_theme_keeps_default_style():
    app = App()
    assert app.theme is None
    assert rgba(app.ctx.style.get_color(ColorIndex.TEXT)) == themes.DARK.colors[ColorIndex.TEXT]
