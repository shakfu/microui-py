"""Run the examples headless so they keep working as the API changes."""

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

import pymui
from pymui import testing

EXAMPLES = Path(__file__).parent.parent / "examples"


def load(name):
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look up their module here
    spec.loader.exec_module(module)
    return module


def run_frames(app, n):
    for _ in range(n):
        with app.ctx:
            app.frame(app.ctx)
    assert not app.ctx.in_frame


@pytest.fixture(autouse=True)
def builtin_font():
    yield
    pymui.reset_font()


def test_demo_runs():
    app = load("demo").Demo()
    run_frames(app, 5)
    app.write_log("hello")
    run_frames(app, 2)


def test_showcase_runs():
    app = load("showcase").Showcase()
    app.show_extra = app.auto_toggle = True
    run_frames(app, 10)


EXPECTED = {
    "Duplicate ID": "DuplicateIDError",
    "Mismatched end": "RuntimeError",
    "Bad format": "ValueError",
    "Bad color": "ValueError",
    "Deep nesting": "RuntimeError",
    "Raise in tree node": "ValueError",
    "Widget outside window": "RuntimeError",
}


@pytest.mark.parametrize("case", list(EXPECTED))
def test_showcase_safety_case(case):
    app = load("showcase").Showcase()
    assert set(app.CASES) == set(EXPECTED)
    run_frames(app, 2)
    app.pending_case = case
    run_frames(app, 2)  # "outside window" runs one frame later
    assert app.log[-1].startswith(EXPECTED[case] + ":"), app.log
    run_frames(app, 2)  # the frame after an error is normal


def test_showcase_font_toggle():
    app = load("showcase").Showcase()
    if app.font_path is None:
        pytest.skip("no TrueType font found")
    app.use_font = True
    pymui.load_font(app.font_path, app.font_size)
    run_frames(app, 3)
    assert pymui.font_loaded()


# examples/todo.py

def label_pos(app, text):
    hits = [c.pos for c in testing.commands(app.ctx)
            if isinstance(c, pymui.TextCommand) and c.text == text]
    assert hits, f"{text!r} not drawn"
    return hits[-1]


def click_label(app, text):
    pos = label_pos(app, text)
    testing.click(app.ctx, app.frame, pos.x + 2, pos.y + 2)
    testing.run_frame(app.ctx, app.frame)


@pytest.fixture
def todo(tmp_path):
    app = load("todo").TodoApp(tmp_path / "tasks.json")
    testing.run_frame(app.ctx, app.frame)
    testing.run_frame(app.ctx, app.frame)
    return app


def add(app, text):
    testing.type_text(app.ctx, app.frame, text)
    testing.press(app.ctx, app.frame, pymui.Key.RETURN)
    testing.run_frame(app.ctx, app.frame)


def saved(app):
    return json.loads(app.path.read_text(encoding="utf-8"))


def test_todo_add_keeps_entry_focus_and_saves(todo):
    add(todo, "one")
    add(todo, "two")  # typed without clicking the entry again
    add(todo, "   ")
    assert saved(todo) == [{"text": "one", "done": False}, {"text": "two", "done": False}]
    assert todo.draft == ""


def test_todo_toggle_filter_and_reload(todo):
    add(todo, "one")
    add(todo, "two")
    click_label(todo, "one")
    assert saved(todo)[0]["done"] is True
    click_label(todo, "Active")
    assert "one" not in testing.drawn_text(todo.ctx)
    assert "two" in testing.drawn_text(todo.ctx)
    assert "1 active, 1 done" in testing.drawn_text(todo.ctx)
    again = load("todo").TodoApp(todo.path)
    assert [(t.text, t.done) for t in again.tasks] == [("one", True), ("two", False)]


def test_todo_duplicate_text_is_allowed(todo):
    add(todo, "same")
    add(todo, "same")
    assert len(todo.tasks) == 2


def test_todo_delete_button(todo):
    add(todo, "one")
    add(todo, "two")
    icons = [c for c in testing.commands(todo.ctx)
             if isinstance(c, pymui.IconCommand) and c.icon_id == pymui.Icon.CLOSE]
    r = icons[0].rect
    testing.click(todo.ctx, todo.frame, r.x + r.w // 2, r.y + r.h // 2)
    assert [t["text"] for t in saved(todo)] == ["two"]


def test_todo_clear_done_confirms_and_escape_cancels(todo):
    add(todo, "one")
    add(todo, "two")
    click_label(todo, "one")
    click_label(todo, "Clear done")
    assert "Delete" in testing.drawn_text(todo.ctx)
    testing.press(todo.ctx, todo.frame, pymui.Key.ESCAPE)
    testing.run_frame(todo.ctx, todo.frame)
    assert "Delete" not in testing.drawn_text(todo.ctx)
    assert len(saved(todo)) == 2
    click_label(todo, "Clear done")
    testing.run_frame(todo.ctx, todo.frame)
    click_label(todo, "Delete")
    assert [t["text"] for t in saved(todo)] == ["two"]
    assert "Delete" not in testing.drawn_text(todo.ctx)


@pytest.mark.parametrize("content", ["{not json", "{}", '[{"text": 1, "done": false}]', '["x"]'])
def test_todo_bad_file_is_rejected_and_kept(tmp_path, content):
    path = tmp_path / "tasks.json"
    path.write_text(content)
    with pytest.raises(ValueError):
        load("todo").TodoApp(path)
    assert path.read_text() == content


def test_todo_failed_save_shows_error_and_keeps_old_file(todo, monkeypatch):
    add(todo, "one")
    before = todo.path.read_text()
    monkeypatch.setattr(os, "replace", lambda a, b: (_ for _ in ()).throw(OSError(28, "No space left")))
    add(todo, "two")
    assert "Not saved: No space left" in testing.drawn_text(todo.ctx)
    assert todo.path.read_text() == before
    assert [p.name for p in todo.path.parent.iterdir()] == ["tasks.json"]
    monkeypatch.undo()
    add(todo, "three")
    assert not todo.save_error and len(saved(todo)) == 3


def test_todo_long_text_gets_tooltip(todo):
    long = "word " * 40
    add(todo, long)
    pos = label_pos(todo, long.strip())
    todo.ctx.input_mousemove(pos.x + 2, pos.y + 2)
    testing.run_frame(todo.ctx, todo.frame)
    testing.run_frame(todo.ctx, todo.frame)
    assert testing.drawn_text(todo.ctx).count(long.strip()) == 2


# examples/hello.py

def test_hello_counts_clicks():
    app = load("hello").Hello()
    testing.run_frame(app.ctx, app.frame)
    click_label(app, "Click me")
    click_label(app, "Click me")
    assert app.clicks == 2
    assert "Clicked 2 times" in testing.drawn_text(app.ctx)


# examples/tictactoe.py

KMOD_COMMAND = 0x0400 if sys.platform == "darwin" else 0x0040  # SDL LGUI / LCTRL


@pytest.fixture
def ttt():
    app = load("tictactoe").TicTacToe()
    testing.run_frame(app.ctx, app.frame)
    return app


def key(app, char, command=False):
    app.handle_event(testing.sdl_event("keydown", ord(char), KMOD_COMMAND if command else 0))
    testing.run_frame(app.ctx, app.frame)


def test_tictactoe_digit_plays_and_computer_replies(ttt):
    key(ttt, "5")
    assert ttt.board[4] == "X" and ttt.board.count("O") == 1
    key(ttt, "5")  # occupied: no move
    assert len(ttt.history) == 2


def test_tictactoe_command_shortcuts(ttt):
    key(ttt, "5")
    key(ttt, "z", command=True)
    assert ttt.history == []
    key(ttt, "1")
    key(ttt, "n", command=True)
    assert ttt.board == "." * 9
    key(ttt, "n")  # without the modifier: not a shortcut
    assert ttt.board == "." * 9


def test_tictactoe_menu_switches_mode_and_disables_item(ttt):
    click_label(ttt, "Players")
    click_label(ttt, "Two players")
    assert not ttt.vs_computer
    click_label(ttt, "Players")
    click_label(ttt, "Computer plays first")  # disabled in two-player mode
    assert not ttt.vs_computer and not ttt.computer_first


def test_tictactoe_menu_shows_shortcut_hints(ttt):
    from pymui.app import COMMAND_MOD, shortcut_label

    click_label(ttt, "Game")
    assert shortcut_label("n", COMMAND_MOD) in testing.drawn_text(ttt.ctx)


@pytest.mark.parametrize("name, cls, tab", [
    ("hello", "Hello", None),
    ("tictactoe", "TicTacToe", None),
    ("dashboard", "Dashboard", 0),
    ("dashboard", "Dashboard", 1),
    ("logview", "LogView", None),
])
def test_examples_do_not_clip_content(name, cls, tab):
    app = getattr(load(name), cls)()
    if tab is not None:
        app.tab = tab
    run_frames(app, 3)
    assert app.ctx.overflowed == []


def test_tictactoe_win_is_scored(ttt):
    ttt.set_mode(False, False)
    for square in "14253":
        key(ttt, square)
    assert ttt.status == "X wins" and ttt.score["X"] == 1
    assert not ttt.can_undo


def test_tictactoe_perfect_play_draws():
    m = load("tictactoe")
    board, me = m.EMPTY, "X"
    while m.winning_line(board) is None and "." in board:
        i = m.best_move(board, me)[1]
        board, me = board[:i] + me + board[i + 1 :], "O" if me == "X" else "X"
    assert m.winning_line(board) is None and "." not in board


# examples/dashboard.py

def test_dashboard_tick_appends_and_requests_redraw():
    app = load("dashboard").Dashboard()
    app._redraw = False
    before = list(app.feed)
    app.tick()
    assert list(app.feed)[:-1] == before[1:] and 0 <= app.feed[-1] <= 100
    assert app._redraw
    run_frames(app, 2)


def test_dashboard_header_sorts_orders():
    app = load("dashboard").Dashboard()
    app.tab = 1
    testing.run_frame(app.ctx, app.frame)
    click_label(app, "Orders")
    orders = [r[1] for r in app.rows]
    assert orders == sorted(orders)
    click_label(app, "Orders  ^")
    assert [r[1] for r in app.rows] == sorted(orders, reverse=True)
    assert "Orders  v" in testing.drawn_text(app.ctx)


# examples/logview.py

@pytest.fixture
def logv():
    app = load("logview").LogView(backlog=2000)
    testing.run_frame(app.ctx, app.frame)
    testing.run_frame(app.ctx, app.frame)
    return app


def test_logview_follows_the_end(logv):
    last = logv.lines[-1].text
    assert last in testing.drawn_text(logv.ctx)
    assert "2,000 of 2,000 lines shown, following" in testing.drawn_text(logv.ctx)


def test_logview_poll_reads_and_schedules(logv):
    n = len(logv.lines)
    logv._deadline = None
    logv.poll(logv._last_poll + 1.0)
    assert len(logv.lines) > n and logv._deadline is not None
    logv.paused, logv._deadline = True, None
    n = len(logv.lines)
    logv.poll(logv._last_poll + 1.0)
    assert len(logv.lines) == n and logv._deadline is None  # idles while paused


def test_logview_space_pauses_unless_typing(logv):
    key(logv, " ")
    assert logv.paused
    key(logv, " ")
    assert not logv.paused
    pos = label_pos(logv, "Filter")
    testing.click(logv.ctx, logv.frame, pos.x + 80, pos.y + 4)
    assert logv.ctx.editing
    key(logv, " ")
    testing.type_text(logv.ctx, logv.frame, "slow query")
    assert not logv.paused and logv.filter == "slow query"
    shown = [logv.lines[i].text for i in logv.shown()]
    assert shown and all("slow query" in t for t in shown)


def test_logview_level_key_and_incremental_filter(logv):
    m = load("logview")
    key(logv, "1")  # hide DEBUG
    assert not logv.shown_levels[0]
    logv.append(m.Synthetic(seed=2).lines(500))
    full = [i for i, ln in enumerate(logv.lines) if ln.level != 0]
    assert logv.shown() == full


def test_logview_clear_asks_first(logv):
    key(logv, "k", command=True)
    assert logv.confirm_clear and logv.lines
    testing.run_frame(logv.ctx, logv.frame)
    testing.press(logv.ctx, logv.frame, pymui.Key.RETURN)
    assert not logv.confirm_clear and logv.lines == [] and logv.counts == [0] * 4


def test_logview_file_tail(tmp_path):
    m = load("logview")
    path = tmp_path / "app.log"
    path.write_text("one INFO\ntwo ERR")
    tail = m.FileTail(path)
    assert [ln.text for ln in tail.read(0)] == ["one INFO"]  # partial line held back
    with path.open("a") as f:
        f.write("OR here\nthree WARN\n")
    got = tail.read(0)
    assert [(ln.text, m.LEVELS[ln.level]) for ln in got] == [("two ERROR here", "ERROR"), ("three WARN", "WARN")]
    path.write_text("new DEBUG\n")  # truncated: read from the start
    assert [ln.text for ln in tail.read(0)] == ["new DEBUG"]


def rgba(c):
    return (c.r, c.g, c.b, c.a)


def test_logview_theme_switch(logv):
    m = load("logview")
    seen = []
    for _ in pymui.themes.THEMES:
        key(logv, "t", command=True)
        seen.append(logv.theme)
        dark = m.LEVEL_COLORS[logv.theme.dark]
        assert [rgba(c) for c in logv.level_colors] == [rgba(c) for c in dark]
    assert seen[0] is pymui.themes.LIGHT and seen[-1] is pymui.themes.DARK
    assert set(map(id, seen)) == set(map(id, pymui.themes.THEMES.values()))


def test_demo_theme_buttons():
    app = load("demo").Demo()
    run_frames(app, 2)
    click_label(app, "microui")  # opens the combo
    click_label(app, "sepia")
    assert app.theme is pymui.themes.SEPIA
    assert rgba(app.bg) == pymui.themes.SEPIA.background
    click_label(app, "sepia")
    click_label(app, "microui")
    assert rgba(app.ctx.style.get_color(pymui.ColorIndex.BUTTONFOCUS)) == (115, 115, 115, 255)
