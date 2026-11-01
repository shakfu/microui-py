"""Focus loss, popup limits, keyboard navigation, modal, tooltip, and wake."""

import threading

import pymui
from pymui import Event, EventType, Key, Mouse, Option, TextCommand, testing, widgets
from pymui.app import App


def window(body, h=300):
    def ui(ctx):
        with ctx.window("W", 0, 0, 300, h, Option.NOTITLE) as w:
            if w.is_open:
                body(ctx)
    return ui


def text_pos(ctx, text):
    hits = [c.pos for c in testing.commands(ctx) if isinstance(c, TextCommand) and c.text == text]
    assert hits, f"{text!r} not drawn"
    return hits[-1]


def click_text(ctx, ui, text):
    pos = text_pos(ctx, text)
    testing.click(ctx, ui, pos.x + 2, pos.y + 2)


# Focus loss

def test_focus_loss_releases_keys_and_buttons():
    app = App()
    app.handle_event(Event(EventType.KEYDOWN, key=Key.SHIFT))
    app.handle_event(Event(EventType.MOUSEDOWN, x=5, y=5, button=Mouse.LEFT))
    app.handle_event(Event(EventType.FOCUS_LOST))
    assert app.ctx.key_down == 0
    assert app.ctx.mouse_down == 0


# Popups

def combo_ui(state, items, pad=220):
    def body(ctx):
        ctx.layout_row([-1], pad)
        ctx.layout_next()
        ctx.layout_row([120], 0)
        _, state["i"] = widgets.combo(ctx, "c", items, state["i"])
    return window(body)


def open_combo(ctx, ui, label):
    testing.run_frame(ctx, ui)
    click_text(ctx, ui, label)
    for _ in range(3):
        testing.run_frame(ctx, ui)


def test_escape_closes_popup_and_is_consumed():
    ctx = pymui.Context()
    seen = []
    state = {"i": 0}
    inner = combo_ui(state, ["A1", "B2"], pad=10)

    def ui(ctx):
        inner(ctx)
        seen.append(ctx.key_pressed & Key.ESCAPE)

    open_combo(ctx, ui, "A1")
    assert "B2" in testing.drawn_text(ctx)
    seen.clear()
    testing.press(ctx, ui, Key.ESCAPE)
    assert "B2" not in testing.drawn_text(ctx)
    assert not any(seen)
    testing.press(ctx, ui, Key.ESCAPE)  # no popup open: visible to the application
    assert any(seen)


def test_popup_stays_inside_viewport_and_scrolls():
    ctx = pymui.Context()
    ctx.set_viewport(300, 300)
    items = [f"item{i}" for i in range(40)]
    ui = combo_ui({"i": 0}, items)
    open_combo(ctx, ui, "item0")
    tops = [c.pos.y for c in testing.commands(ctx)
            if isinstance(c, TextCommand) and c.text == "item5"]
    assert tops and all(0 <= y < 300 for y in tops)
    # Scrolling reaches the last item.
    pos = text_pos(ctx, "item5")
    ctx.input_mousemove(pos.x, pos.y)
    testing.run_frame(ctx, ui)
    for _ in range(40):
        ctx.input_scroll(0, 300)
        testing.run_frame(ctx, ui)
    assert 0 <= text_pos(ctx, "item39").y < 300


def test_short_popup_is_shifted_on_screen_without_scrollbar():
    ctx = pymui.Context()
    ctx.set_viewport(300, 260)
    items = [f"item{i}" for i in range(4)]
    ui = combo_ui({"i": 0}, items)
    open_combo(ctx, ui, "item0")
    assert text_pos(ctx, "item3").y < 260


def test_no_viewport_keeps_popup_unclamped():
    ctx = pymui.Context()
    items = [f"item{i}" for i in range(40)]
    ui = combo_ui({"i": 0}, items)
    open_combo(ctx, ui, "item0")
    assert text_pos(ctx, "item39").y > 300


# Keyboard navigation

class Form:
    def __init__(self):
        self.hits = []
        self.check = 0
        self.value = 5.0
        self.number = 1.0
        self.text = ""

    def __call__(self, ctx):
        with ctx.window("W", 0, 0, 300, 300, Option.NOTITLE):
            ctx.layout_row([-1], 0)
            if ctx.button("Go"):
                self.hits.append("go")
            _, self.check = ctx.checkbox("Check", self.check)
            _, self.value = ctx.slider(self.value, 0, 10, 1, key="s")
            _, self.number = ctx.number(self.number, 2, key="n")
            _, self.text = ctx.textbox(self.text, key="t")
            if ctx.header("Head"):
                self.hits.append("open")


def tab(ctx, ui, n=1):
    for _ in range(n):
        testing.press(ctx, ui, Key.TAB)


def test_return_and_space_activate_button():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    tab(ctx, form)
    assert ctx.nav_focus != 0
    testing.press(ctx, form, Key.RETURN)
    testing.press(ctx, form, Key.SPACE)
    assert form.hits == ["go", "go"]


def test_tab_reaches_each_control_in_order_and_wraps():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    seen = []
    for _ in range(6):
        tab(ctx, form)
        seen.append(ctx.focus or ctx.nav_focus)
    assert len(set(seen)) == 6
    tab(ctx, form)
    assert ctx.nav_focus == seen[0]


def test_checkbox_toggles_from_keyboard():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    tab(ctx, form, 2)
    testing.press(ctx, form, Key.SPACE)
    assert form.check == 1


def test_arrows_adjust_slider_and_number():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    tab(ctx, form, 3)
    testing.press(ctx, form, Key.RIGHT)
    assert form.value == 6
    for _ in range(20):
        testing.press(ctx, form, Key.RIGHT)
    assert form.value == 10
    tab(ctx, form)
    testing.press(ctx, form, Key.LEFT)
    assert form.number == -1


def test_tab_into_textbox_takes_typing():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    tab(ctx, form, 5)
    assert ctx.nav_focus == 0 and ctx.focus != 0
    testing.type_text(ctx, form, "a b")
    testing.run_frame(ctx, form)
    assert form.text == "a b"


def test_header_toggles_from_keyboard():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    tab(ctx, form, 6)
    testing.press(ctx, form, Key.RETURN)
    testing.run_frame(ctx, form)
    assert "open" in form.hits


def test_mouse_click_clears_keyboard_focus():
    ctx, form = pymui.Context(), Form()
    testing.run_frame(ctx, form)
    tab(ctx, form)
    testing.click(ctx, form, 290, 290)
    assert ctx.nav_focus == 0


def test_focus_ring_only_on_focused_control():
    ctx, form = pymui.Context(), Form()
    before = len(testing.run_frame(ctx, form))
    tab(ctx, form)
    assert len(testing.run_frame(ctx, form)) == before + 4


def test_removed_control_loses_keyboard_focus():
    ctx = pymui.Context()
    show = [True]

    def ui(ctx):
        with ctx.window("W", 0, 0, 300, 300):
            ctx.layout_row([-1], 0)
            if show[0]:
                ctx.button("A")

    testing.run_frame(ctx, ui)
    tab(ctx, ui)
    assert ctx.nav_focus != 0
    show[0] = False
    testing.run_frame(ctx, ui)
    assert ctx.nav_focus == 0


def test_tab_scrolls_control_into_view():
    ctx = pymui.Context()

    def ui(ctx):
        with ctx.window("W", 0, 0, 200, 100, Option.NOTITLE):
            ctx.layout_row([-1], 0)
            for i in range(30):
                ctx.button(f"b{i}")

    testing.run_frame(ctx, ui)
    ctx.input_keydown(Key.SHIFT)
    tab(ctx, ui)
    ctx.input_keyup(Key.SHIFT)
    for _ in range(3):
        testing.run_frame(ctx, ui)
    assert 0 <= text_pos(ctx, "b29").y < 100


def test_listbox_is_one_stop_with_arrow_selection():
    ctx = pymui.Context()
    state = {"sel": 0}
    items = [f"i{n}" for n in range(30)]

    def body(ctx):
        _, state["sel"] = widgets.listbox(ctx, "l", items, state["sel"], height=80)

    ui = window(body)
    testing.run_frame(ctx, ui)
    tab(ctx, ui)
    first = ctx.nav_focus
    tab(ctx, ui)
    assert ctx.nav_focus == first
    for _ in range(25):
        testing.press(ctx, ui, Key.DOWN)
    assert state["sel"] == 25
    testing.run_frame(ctx, ui)
    assert text_pos(ctx, "i25").y < 100
    testing.press(ctx, ui, Key.UP)
    assert state["sel"] == 24


def test_combo_from_keyboard_and_focus_returns():
    ctx = pymui.Context()
    state = {"i": 0}
    ui = combo_ui(state, ["A1", "B2", "C3"], pad=10)
    testing.run_frame(ctx, ui)
    tab(ctx, ui)
    button = ctx.nav_focus
    testing.press(ctx, ui, Key.RETURN)
    testing.run_frame(ctx, ui)
    assert "C3" in testing.drawn_text(ctx)
    testing.press(ctx, ui, Key.DOWN)
    testing.press(ctx, ui, Key.DOWN)
    testing.press(ctx, ui, Key.RETURN)
    testing.run_frame(ctx, ui)
    assert state["i"] == 1
    assert "C3" not in testing.drawn_text(ctx)
    assert ctx.nav_focus == button


# root_window, modal, tooltip

def test_root_window_follows_viewport_and_stays_behind():
    ctx = pymui.Context()
    ctx.set_viewport(400, 300)
    hits = []

    def ui(ctx):
        with widgets.root_window(ctx):
            ctx.layout_row([-1], 0)
            ctx.button("Base")
        with ctx.window("Float", 50, 50, 100, 100):
            ctx.layout_row([-1], 0)
            if ctx.button("Top"):
                hits.append(1)

    testing.run_frame(ctx, ui)
    testing.click(ctx, ui, 390, 290)  # click the root, then the window underneath it
    pos = text_pos(ctx, "Top")
    testing.click(ctx, ui, pos.x + 2, pos.y + 2)
    assert hits == [1]
    ctx.set_viewport(800, 600)
    with ctx:
        cnt = ctx.get_container("root")
        ctx_rect = None
        with widgets.root_window(ctx):
            ctx_rect = cnt.rect
    assert (ctx_rect.w, ctx_rect.h) == (800, 600)


def test_modal_blocks_input_below_and_traps_tab():
    ctx = pymui.Context()
    ctx.set_viewport(400, 300)
    hits, show = [], [False]

    def ui(ctx):
        with ctx.window("Base", 0, 0, 400, 300, Option.NOTITLE):
            ctx.layout_row([-1], 0)
            if ctx.button("Under"):
                hits.append("under")
        if show[0]:
            with widgets.modal(ctx, "Confirm", 200, 100):
                ctx.layout_row([-1], 0)
                if ctx.button("OK"):
                    hits.append("ok")
                ctx.button("Cancel")

    testing.run_frame(ctx, ui)
    pos = text_pos(ctx, "Under")
    testing.click(ctx, ui, pos.x + 2, pos.y + 2)
    assert hits == ["under"]
    hits.clear()
    show[0] = True
    testing.run_frame(ctx, ui)
    testing.run_frame(ctx, ui)
    testing.click(ctx, ui, pos.x + 2, pos.y + 2)
    assert hits == []
    tab(ctx, ui, 3)  # OK, Cancel, wraps to OK; "Under" is not a stop
    testing.press(ctx, ui, Key.RETURN)
    assert hits == ["ok"]
    ok = text_pos(ctx, "OK")
    assert 50 <= ok.x < 300 and 100 <= ok.y < 200


def test_tooltip_shows_on_hover_only():
    ctx = pymui.Context()

    def body(ctx):
        ctx.layout_row([-1], 0)
        ctx.button("B")
        widgets.tooltip(ctx, "hint")

    ui = window(body)
    testing.run_frame(ctx, ui)
    assert "hint" not in testing.drawn_text(ctx)
    pos = text_pos(ctx, "B")
    ctx.input_mousemove(pos.x, pos.y)
    testing.run_frame(ctx, ui)
    testing.run_frame(ctx, ui)
    assert "hint" in testing.drawn_text(ctx)
    ctx.input_mousemove(290, 290)
    testing.run_frame(ctx, ui)
    testing.run_frame(ctx, ui)
    assert "hint" not in testing.drawn_text(ctx)


def test_viewport_validated():
    ctx = pymui.Context()
    try:
        ctx.set_viewport(-1, 5)
    except ValueError:
        pass
    else:
        raise AssertionError("negative viewport accepted")


# Wake

def test_redraw_wakes_only_from_a_worker_thread(monkeypatch):
    import pymui.app as app_mod

    calls = []
    monkeypatch.setattr(app_mod, "wake", lambda: calls.append(1))
    app = App()
    app.redraw()
    assert calls == []
    t = threading.Thread(target=app.redraw)
    t.start()
    t.join()
    assert calls == [1]


def test_wake_without_window_is_a_no_op():
    pymui.wake()


def test_modal_takes_focus_from_textbox_below():
    ctx = pymui.Context()
    ctx.set_viewport(400, 300)
    state = {"text": "", "show": False}

    def ui(ctx):
        with ctx.window("Base", 0, 0, 400, 300, Option.NOTITLE):
            ctx.layout_row([-1], 0)
            _, state["text"] = ctx.textbox(state["text"], key="t")
        if state["show"]:
            with widgets.modal(ctx, "Confirm", 200, 100):
                ctx.layout_row([-1], 0)
                ctx.button("OK")

    testing.run_frame(ctx, ui)
    tab(ctx, ui)
    assert ctx.focus != 0
    state["show"] = True
    testing.run_frame(ctx, ui)
    testing.type_text(ctx, ui, "x")
    testing.run_frame(ctx, ui)
    assert state["text"] == ""
