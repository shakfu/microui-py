"""Context.overflowed: NOSCROLL containers whose content is clipped."""

import pytest

import pymui
from pymui import Option


def rows(ctx, n):
    ctx.layout_row([-1], 0)
    for i in range(n):
        ctx.label(f"row {i}")


def run(ctx, ui, frames=2):
    for _ in range(frames):
        with ctx:
            ui(ctx)
    return ctx.overflowed


def panel_ui(height, opt, n=3):
    def ui(ctx):
        with ctx.window("W", 0, 0, 300, 300, Option.NOTITLE):
            ctx.layout_row([150], height)
            with ctx.panel("p", opt):
                rows(ctx, n)
    return ui


def test_short_noscroll_panel_is_reported():
    assert run(pymui.Context(), panel_ui(54, Option.NOSCROLL)) == ["p"]


def test_panel_that_fits_is_not_reported():
    assert run(pymui.Context(), panel_ui(80, Option.NOSCROLL)) == []


def test_scrolling_panel_is_not_reported():
    assert run(pymui.Context(), panel_ui(54, 0)) == []


def test_too_wide_row_is_reported():
    def ui(ctx):
        with ctx.window("W", 0, 0, 300, 300, Option.NOTITLE):
            ctx.layout_row([100], 60)
            with ctx.panel("p", Option.NOSCROLL):
                ctx.layout_row([200], 0)
                ctx.label("wide")
    assert run(pymui.Context(), ui) == ["p"]


def test_noscroll_window_reported_autosize_skipped():
    def ui(ctx):
        with ctx.window("Short", 0, 0, 200, 40, Option.NOSCROLL | Option.NOTITLE):
            rows(ctx, 5)
        with ctx.window("Auto", 0, 100, 200, 40, Option.NOSCROLL | Option.AUTOSIZE):
            rows(ctx, 5)
    assert run(pymui.Context(), ui) == ["Short"]


def test_resets_each_frame_and_on_abort():
    ctx = pymui.Context()
    assert run(ctx, panel_ui(54, Option.NOSCROLL)) == ["p"]
    assert run(ctx, panel_ui(80, Option.NOSCROLL), frames=1) == []
    ctx.begin()
    with ctx.window("W", 0, 0, 300, 300):
        pass
    ctx.begin_window("X", pymui.Rect(0, 0, 50, 50))
    ctx.abort_frame()
    assert run(ctx, panel_ui(80, Option.NOSCROLL), frames=1) == []


def test_mismatched_end_still_raises():
    ctx = pymui.Context()
    ctx.begin()
    ctx.begin_window("W", pymui.Rect(0, 0, 100, 100))
    with pytest.raises(RuntimeError):
        ctx.end_panel()
    ctx.abort_frame()
