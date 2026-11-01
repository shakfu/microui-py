#!/usr/bin/env python3
"""Todo list saved to a JSON file. Usage: todo.py [--file PATH] [--font TTF]"""

import argparse
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from itertools import count
from pathlib import Path

import pymui
from pymui import Icon, Key, Option, Result, renderer_get_text_width, widgets
from pymui.app import App

DEFAULT_FILE = Path.home() / ".pymui-todo.json"
MAX_TEXT = 256  # bytes, including the terminator
FILTERS = ["All", "Active", "Done"]

_ids = count(1)


@dataclass
class Task:
    text: str
    done: bool = False
    id: int = 0  # widget key; not saved

    def __post_init__(self):
        self.id = next(_ids)


def load_tasks(path):
    """Read tasks from `path`; a missing file is an empty list.

    Raises:
        ValueError: If the file is not a valid task list.
        OSError: If the file exists but cannot be read.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(data, list):
        raise ValueError("expected a JSON list")
    tasks = []
    for item in data:
        if not (isinstance(item, dict) and isinstance(item.get("text"), str)
                and isinstance(item.get("done"), bool)):
            raise ValueError(f"bad task: {item!r}")
        tasks.append(Task(item["text"], item["done"]))
    return tasks


def save_tasks(path, tasks):
    """Replace `path` atomically, so a failed write keeps the previous file."""
    path = Path(path)
    data = [{"text": t.text, "done": t.done} for t in tasks]
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


class TodoApp(App):
    def __init__(self, path=DEFAULT_FILE):
        super().__init__("Todo", 420, 520, idle_timeout=1.0)
        self.path = Path(path)
        self.tasks = load_tasks(self.path)
        self.draft = ""
        self.filter = 0
        self.focus_entry = True
        self.confirm_clear = False
        self.save_error = ""

    def save(self):
        """Save, keeping any failure on screen until a later save succeeds."""
        try:
            save_tasks(self.path, self.tasks)
            self.save_error = ""
        except OSError as e:
            self.save_error = f"Not saved: {e.strerror or e}"

    def visible(self):
        if self.filter == 0:
            return list(self.tasks)
        return [t for t in self.tasks if t.done == (self.filter == 2)]

    def add_draft(self):
        text = self.draft.strip()
        self.draft = ""
        if text:
            self.tasks.append(Task(text))
            self.save()

    def frame(self, ctx):
        with widgets.root_window(ctx):
            self.entry(ctx)
            self.filter = widgets.tabs(ctx, "filter", FILTERS, self.filter)
            self.task_list(ctx)
            self.footer(ctx)
        if self.confirm_clear:
            self.clear_dialog(ctx)

    def entry(self, ctx):
        ctx.layout_row([-70, -1], 0)
        res, self.draft = ctx.textbox(self.draft, MAX_TEXT, key="new")
        clicked = ctx.button("Add", opt=Option.ALIGNCENTER)
        if res & Result.SUBMIT or clicked:
            self.add_draft()
            self.focus_entry = True
        if self.focus_entry:
            ctx.set_focus(ctx.get_id("new"))
            self.focus_entry = False

    def task_list(self, ctx):
        ctx.layout_row([-1], -30)
        with ctx.panel("tasks"):
            tasks = self.visible()
            if not tasks:
                ctx.layout_row([-1], 0)
                ctx.label("Nothing here.")
            for task in tasks:
                self.task_row(ctx, task)

    def task_row(self, ctx, task):
        ctx.layout_row([-30, -1], 0)
        res, done = ctx.checkbox(task.text, task.done, key=f"done{task.id}")
        rect = ctx.last_rect
        if renderer_get_text_width(task.text) > rect.w - rect.h:
            widgets.tooltip(ctx, task.text)  # the label is clipped
        if res:
            task.done = bool(done)
            self.save()
        if ctx.button("", Icon.CLOSE, key=f"del{task.id}"):
            self.tasks.remove(task)
            self.save()

    def footer(self, ctx):
        done = sum(t.done for t in self.tasks)
        ctx.layout_row([-100, -1], 0)
        ctx.label(self.save_error or f"{len(self.tasks) - done} active, {done} done")
        if done and ctx.button("Clear done", opt=Option.ALIGNCENTER):
            self.confirm_clear = True

    def clear_dialog(self, ctx):
        done = sum(t.done for t in self.tasks)
        with widgets.modal(ctx, "Clear done", 280, 100):
            ctx.layout_row([-1], 0)
            ctx.label(f"Delete {done} finished task(s)?")
            ctx.layout_row([120, -1], 0)
            if ctx.button("Delete", opt=Option.ALIGNCENTER):
                self.tasks = [t for t in self.tasks if not t.done]
                self.save()
                self.confirm_clear = False
            if ctx.button("Cancel", opt=Option.ALIGNCENTER) or ctx.key_pressed & Key.ESCAPE:
                self.confirm_clear = False


def main():
    parser = argparse.ArgumentParser(description="Todo list saved to a JSON file.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="task file")
    parser.add_argument("--font", help="TrueType font; the built-in font is ASCII only")
    args = parser.parse_args()
    try:
        app = TodoApp(args.file)
    except (ValueError, OSError) as e:
        # Stop rather than start empty: the next save would overwrite the file.
        sys.exit(f"Cannot load {args.file}: {e}")
    if args.font:
        pymui.load_font(args.font, 16)
    app.run()


if __name__ == "__main__":
    main()
