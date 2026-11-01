"""Run the examples headless so they keep working as the API changes."""

import importlib.util
import json
import os
from pathlib import Path

import pytest

import pymui
from pymui import testing

EXAMPLES = Path(__file__).parent.parent / "examples"


def load(name):
    spec = importlib.util.spec_from_file_location(name, EXAMPLES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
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
