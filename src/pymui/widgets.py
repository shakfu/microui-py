"""Composite widgets built from the public `Context` API.

microui has no list, tab, dropdown or menu controls. These compose them from
`layout_next`, `update_control`, popups and drawing calls, so they behave
like microui widgets: call them every frame and keep the returned state.

    from pymui import widgets

    changed, choice = widgets.combo(ctx, "size", ["S", "M", "L"], choice)
    tab = widgets.tabs(ctx, "main", ["General", "Advanced"], tab)
    widgets.progress_bar(ctx, done / total)

`root_window` and `modal` need `ctx.viewport`, which `App` sets.

`name` arguments are ID keys and popup/panel names; they must be unique
within the enclosing window.
"""

from __future__ import annotations

from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

from .pymui import (
    Color,
    ColorIndex,
    Context,
    Icon,
    Key,
    Mouse,
    Option,
    Rect,
    clamp,
    renderer_get_text_height,
    renderer_get_text_width,
)


def _item(
    ctx: Context,
    label: str,
    key: str,
    selected: bool = False,
    framed: bool = False,
    center: bool = False,
    stop: bool = True,
) -> tuple[bool, Rect]:
    """Clickable cell; return (clicked, rect). Mirrors mu_button_ex's input logic.

    `stop` makes it a Tab stop that Return and Space activate.
    """
    r = ctx.layout_next()
    wid = ctx.get_id(key)
    ctx.update_control(wid, r)
    clicked = bool(ctx.mouse_pressed == Mouse.LEFT and ctx.focus == wid)
    style = ctx.style
    if selected:
        ctx.draw_rect(r, style.get_color(ColorIndex.BUTTONFOCUS))
    elif framed:
        ctx.draw_control_frame(wid, r, ColorIndex.BUTTON)
    elif ctx.hover == wid:
        ctx.draw_rect(r, style.get_color(ColorIndex.BUTTONHOVER))
    ctx.draw_control_text(
        label, r, ColorIndex.TEXT, Option.ALIGNCENTER if center else 0
    )
    if stop and ctx.nav_stop(wid, r):
        clicked = True
    return clicked, r


def _text_w(ctx: Context, items: Sequence[str]) -> int:
    pad = ctx.style.padding
    return max((renderer_get_text_width(s) for s in items), default=0) + 2 * pad + 2


def _close_current(ctx: Context) -> None:
    cnt = ctx.get_current_container()
    if cnt is not None:
        cnt.open = False


def _open_below(ctx: Context, name: str, r: Rect) -> None:
    """Open popup `name` under `r` instead of at the mouse."""
    ctx.open_popup(name)
    ctx.get_container(name).rect = Rect(r.x, r.y + r.h, max(r.w, 1), 1)


def progress_bar(
    ctx: Context,
    value: float,
    low: float = 0.0,
    high: float = 1.0,
    text: str | None = None,
) -> None:
    """Draw a bar filled to `value` in [low, high], labelled with `text` or a percentage."""
    r = ctx.layout_next()
    style = ctx.style
    frac = clamp((value - low) / (high - low), 0.0, 1.0) if high != low else 0.0
    ctx.draw_rect(r, style.get_color(ColorIndex.BASE))
    ctx.draw_rect(
        Rect(r.x, r.y, int(r.w * frac), r.h), style.get_color(ColorIndex.BUTTONFOCUS)
    )
    if style.get_color(ColorIndex.BORDER).a:
        ctx.draw_box(r, style.get_color(ColorIndex.BORDER))
    ctx.draw_control_text(
        f"{frac:.0%}" if text is None else text, r, ColorIndex.TEXT, Option.ALIGNCENTER
    )


def listbox(
    ctx: Context, name: str, items: Sequence[str], selected: int, height: int = 100
) -> tuple[bool, int]:
    """Scrollable single-selection list; return (changed, selected).

    One Tab stop; Up and Down move the selection.
    """
    changed = moved = False
    ctx.layout_row([-1], height)
    with ctx.panel(name):
        wid = ctx.get_id(f"{name}#list")
        if ctx.nav_focus == wid:
            step = bool(ctx.key_pressed & Key.DOWN) - bool(ctx.key_pressed & Key.UP)
            target = int(clamp(selected + step, 0, len(items) - 1))
            if step and target != selected:
                selected, changed, moved = target, True, True
        ctx.layout_row([-1], 0)
        for i, item in enumerate(items):
            clicked, r = _item(
                ctx, str(item), f"{name}#{i}", selected=i == selected, stop=False
            )
            if clicked:
                selected, changed = i, True
            elif moved and i == selected:
                ctx.scroll_into_view(r)
        panel = ctx.get_current_container()
        assert panel is not None  # inside ctx.panel(name)
        ctx.nav_stop(wid, panel.body)
    return changed, selected


def tabs(ctx: Context, name: str, labels: Sequence[str], index: int) -> int:
    """Row of equal-width tab buttons; return the selected index."""
    if not labels:
        return index
    style = ctx.style
    cnt = ctx.get_current_container()
    body_w = cnt.body.w if cnt is not None else 0
    n = len(labels)
    w = max((body_w - 2 * style.padding - (n - 1) * style.spacing) // n, 1)
    ctx.layout_row([w] * n, 0)
    for i, label in enumerate(labels):
        if _item(
            ctx,
            label,
            f"{name}#{i}",
            selected=i == index,
            framed=i != index,
            center=True,
        )[0]:
            index = i
    return index


def combo(
    ctx: Context, name: str, items: Sequence[str], index: int
) -> tuple[bool, int]:
    """Dropdown: a button showing `items[index]` that opens a list below it.

    Return (changed, index).
    """
    changed = False
    label = items[index] if 0 <= index < len(items) else ""
    clicked, r = _item(ctx, label, f"{name}#button", framed=True, center=True)
    if clicked:
        _open_below(ctx, name, r)
    with ctx.popup(name) as is_open:
        if is_open:
            ctx.layout_row([max(r.w - 2 * ctx.style.padding, _text_w(ctx, items))], 0)
            for i, item in enumerate(items):
                if _item(ctx, item, f"{name}#{i}", selected=i == index)[0]:
                    changed, index = i != index, i
                    _close_current(ctx)
    return changed, index


@dataclass(frozen=True)
class MenuItem:
    """A `menu_bar` entry. A plain string is an enabled item with no hint.

    `shortcut` is hint text drawn at the right, such as
    `app.shortcut_label("n", COMMAND_MOD)`; it does not bind the key.
    `checked` is None for an item without a check mark.
    """

    label: str
    shortcut: str = ""
    checked: bool | None = None
    enabled: bool = True


MenuEntry = str | MenuItem | None  # None draws a separator

SEPARATOR_H = 5


def menu_bar(
    ctx: Context, menus: Mapping[str, Sequence[MenuEntry]], name: str = "menu"
) -> tuple[str, str] | None:
    """Row of menu buttons with dropdowns; return (menu, label) when an item is chosen.

    Disabled items are dimmed, cannot be chosen and are not Tab stops.
    """
    titles = list(menus)
    ctx.layout_row([_text_w(ctx, [t]) for t in titles], 0)
    for title in titles:
        clicked, r = _item(ctx, title, f"{name}/{title}")
        if clicked:
            _open_below(ctx, f"{name}/{title}", r)
    chosen = None
    for title in titles:
        with ctx.popup(f"{name}/{title}") as is_open:
            if is_open:
                items = [MenuItem(e) if isinstance(e, str) else e for e in menus[title]]
                if (label := _menu(ctx, f"{name}/{title}", items)) is not None:
                    chosen = (title, label)
                    _close_current(ctx)
    return chosen


def _menu(ctx: Context, key: str, items: Sequence[MenuItem | None]) -> str | None:
    """Draw one dropdown; return the label of the chosen item, if any."""
    entries = [e for e in items if e is not None]
    pad = ctx.style.padding
    check_w = (
        renderer_get_text_height() if any(e.checked is not None for e in entries) else 0
    )
    label_w = max((renderer_get_text_width(e.label) for e in entries), default=0)
    hint_w = max((renderer_get_text_width(e.shortcut) for e in entries), default=0)
    gap = 3 * pad if hint_w else 0
    width = check_w + label_w + gap + hint_w + 2 * pad + 2
    style = ctx.style
    text = style.get_color(ColorIndex.TEXT)
    dim = Color(text.r, text.g, text.b, 100)
    chosen = None
    for entry in items:
        if entry is None:
            ctx.layout_row([width], SEPARATOR_H)
            r = ctx.layout_next()
            ctx.draw_rect(
                Rect(r.x + pad, r.y + r.h // 2, r.w - 2 * pad, 1),
                style.get_color(ColorIndex.BORDER),
            )
            continue
        ctx.layout_row([width], 0)
        if entry.enabled:
            clicked, r = _item(ctx, "", f"{key}/{entry.label}")
            if clicked:
                chosen = entry.label
            color = text
        else:
            r, color = ctx.layout_next(), dim
        y = r.y + (r.h - renderer_get_text_height()) // 2
        if entry.checked:
            ctx.draw_icon(Icon.CHECK, Rect(r.x + pad, r.y, check_w, r.h), color)
        ctx.draw_text(entry.label, ctx.vec2(r.x + pad + check_w, y), color)
        if entry.shortcut:
            hx = r.x + r.w - pad - renderer_get_text_width(entry.shortcut)
            ctx.draw_text(
                entry.shortcut, ctx.vec2(hx, y), color if entry.enabled else dim
            )
    return chosen


def _viewport(ctx: Context) -> tuple[int, int]:
    vp = ctx.viewport
    if vp.x <= 0 or vp.y <= 0:
        raise ValueError("viewport unknown; call ctx.set_viewport() or use App")
    return vp.x, vp.y


@contextmanager
def root_window(ctx: Context, name: str = "root") -> Generator[None, None, None]:
    """Window that fills the OS window, follows its size, and stays behind others."""
    w, h = _viewport(ctx)
    cnt = ctx.get_container(name)
    cnt.rect = Rect(0, 0, w, h)
    cnt.zindex = -1
    opt = Option.NOTITLE | Option.NORESIZE | Option.NOCLOSE | Option.NOFRAME
    with ctx.window(name, 0, 0, w, h, opt):
        yield


@contextmanager
def modal(
    ctx: Context,
    title: str,
    width: int,
    height: int | None = None,
    dim: Color | None = None,
) -> Generator[None, None, None]:
    """Centered dialog that blocks input to everything else and confines Tab.

    Call at the top level of the frame, after other windows, on each frame the
    dialog shows. The application decides when to stop calling it. With
    `height` None the dialog fits last frame's content, so it takes its
    height one frame after it opens.
    """
    w, h = _viewport(ctx)
    backdrop = f"{title}/backdrop"
    ctx.bring_to_front(ctx.get_container(backdrop))
    opt = (
        Option.NOTITLE
        | Option.NORESIZE
        | Option.NOCLOSE
        | Option.NOFRAME
        | Option.NOSCROLL
    )
    ctx.get_container(backdrop).rect = Rect(0, 0, w, h)
    with ctx.window(backdrop, 0, 0, w, h, opt):
        ctx.draw_rect(Rect(0, 0, w, h), dim if dim is not None else Color(0, 0, 0, 128))
    cnt = ctx.get_container(title)
    if height is None:
        style = ctx.style
        height = cnt.content_size.y + 2 * style.padding + style.title_height
    width, height = min(width, w), min(height, h)
    ctx.bring_to_front(cnt)
    cnt.rect = Rect((w - width) // 2, (h - height) // 2, width, height)
    with ctx.window(
        title, cnt.rect.x, cnt.rect.y, width, height, Option.NORESIZE | Option.NOCLOSE
    ):
        with ctx.focus_trap():
            yield


def fit_height(ctx: Context, *names: str) -> int:
    """Row height that fits the tallest of panels `names`, from last frame's content.

    Pass it to `layout_row` before the panels. A panel not yet drawn counts as
    empty, so the row settles one frame after it first appears.
    """
    pad = 2 * ctx.style.padding
    return max((ctx.get_container(n).content_size.y + pad for n in names), default=pad)


@contextmanager
def rows(ctx: Context, count: int, height: int = 0) -> Generator[range, None, None]:
    """Inside a panel, yield the indices of the visible rows among `count`.

    Lay out and draw exactly those rows, one `layout_row(widths, height)` each.
    Spacers stand in for the rest, so the panel scrolls over all `count`.
    `height` 0 means the default control height. Set the panel's `scroll`
    after this block, not before: microui clamps it only on the next frame.
    """
    cnt = ctx.get_current_container()
    if cnt is None:
        raise RuntimeError("rows() must be called inside a window or panel")
    style = ctx.style
    row_h = height or style.size.y + 2 * style.padding
    pitch = row_h + style.spacing
    top = cnt.scroll.y - style.padding
    first = min(max(top // pitch, 0), count)
    last = min(max((top + cnt.body.h) // pitch + 1, first), count)
    _skip(ctx, first, pitch)
    yield range(first, last)
    _skip(ctx, count - last, pitch)


def _skip(ctx: Context, n: int, pitch: int) -> None:
    """Advance the layout by `n` rows of `pitch` without drawing."""
    if n > 0:
        ctx.layout_row([-1], n * pitch - ctx.style.spacing)
        ctx.layout_next()


def tooltip(ctx: Context, text: str) -> None:
    """Show `text` by the mouse while it is over the last widget."""
    if not ctx.mouse_over(ctx.last_rect):
        return
    name, pos = "!tooltip", ctx.mouse_pos
    cnt = ctx.get_container(name)
    ctx.bring_to_front(cnt)
    old = cnt.rect
    cnt.rect = Rect(pos.x + 12, pos.y + 16, max(old.w, 1), max(old.h, 1))
    opt = (
        Option.NOTITLE
        | Option.NORESIZE
        | Option.NOCLOSE
        | Option.NOSCROLL
        | Option.AUTOSIZE
        | Option.NOINTERACT
    )
    with ctx.window(name, cnt.rect.x, cnt.rect.y, cnt.rect.w, cnt.rect.h, opt):
        ctx.layout_row([_text_w(ctx, [text])], 0)
        ctx.label(text)
