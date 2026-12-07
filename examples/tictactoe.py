#!/usr/bin/env python3
"""Tic-tac-toe: menus and shortcuts built from one action table.

Each row of `ACTIONS` names its menu, label, shortcut, and how to run, check
and enable it. The menu bar and the shortcut check both read the table, so
a menu item and its key cannot drift apart. Rows with no menu are shortcut
only: keys 1 to 9 play a square.

    python examples/tictactoe.py [--png PATH]
"""

from __future__ import annotations

import argparse
import functools
from collections.abc import Callable
from dataclasses import dataclass

from pymui import Color, Key, Option, Rect, widgets
from pymui.app import COMMAND_MOD, App, shortcut_label
from pymui.widgets import MenuItem

EMPTY = "." * 9
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]  # fmt: skip
WIN_COLOR = Color(230, 80, 70)


def winning_line(board: str) -> tuple[int, int, int] | None:
    for line in LINES:
        a, b, c = (board[i] for i in line)
        if a != "." and a == b == c:
            return line
    return None


@functools.cache
def best_move(board: str, me: str) -> tuple[int, int]:
    """(score, square) for `me` to move, by full minimax. Sooner wins score higher."""
    other = "O" if me == "X" else "X"
    free = [i for i, c in enumerate(board) if c == "."]
    best = (-99, -1)
    for i in free:
        after = board[:i] + me + board[i + 1 :]
        if winning_line(after):
            score = len(free)
        elif len(free) == 1:
            score = 0
        else:
            score = -best_move(after, other)[0]
        if score > best[0]:
            best = (score, i)
    return best


class TicTacToe(App):
    def __init__(self) -> None:
        super().__init__("Tic-tac-toe", 300, 380, idle_timeout=1.0)
        self.board = EMPTY
        self.history: list[int] = []
        self.vs_computer = True
        self.computer_first = False
        self.help_open = False
        self.score = {"X": 0, "O": 0, "draw": 0}

    # -- game state ------------------------------------------------------

    @property
    def turn(self) -> str:
        return "X" if len(self.history) % 2 == 0 else "O"

    @property
    def computer(self) -> str | None:
        if not self.vs_computer:
            return None
        return "X" if self.computer_first else "O"

    @property
    def over(self) -> bool:
        return winning_line(self.board) is not None or "." not in self.board

    @property
    def status(self) -> str:
        if line := winning_line(self.board):
            return f"{self.board[line[0]]} wins"
        if self.over:
            return "Draw"
        who = " (computer)" if self.turn == self.computer else ""
        return f"{self.turn} to move{who}"

    def can_play(self, i: int) -> bool:
        return not self.over and self.board[i] == "." and self.turn != self.computer

    def play(self, i: int) -> None:
        """Place the mover's mark on square `i`, then let the computer reply."""
        if not self.can_play(i):
            return
        self.place(i)
        self.computer_reply()

    def place(self, i: int) -> None:
        self.board = self.board[:i] + self.turn + self.board[i + 1 :]
        self.history.append(i)
        if self.over:
            line = winning_line(self.board)
            self.score[self.board[line[0]] if line else "draw"] += 1

    def computer_reply(self) -> None:
        if not self.over and self.turn == self.computer:
            self.place(best_move(self.board, self.turn)[1])

    def new_game(self) -> None:
        self.board, self.history = EMPTY, []
        self.computer_reply()

    @property
    def can_undo(self) -> bool:
        # Against the computer, undo takes back its reply as well.
        return not self.over and len(self.history) >= (2 if self.vs_computer else 1)

    def undo(self) -> None:
        for _ in range(2 if self.vs_computer else 1):
            i = self.history.pop()
            self.board = self.board[:i] + "." + self.board[i + 1 :]

    def set_mode(self, vs_computer: bool, computer_first: bool) -> None:
        self.vs_computer, self.computer_first = vs_computer, computer_first
        self.new_game()

    def reset_score(self) -> None:
        self.score = dict.fromkeys(self.score, 0)

    # -- frame -----------------------------------------------------------

    def frame(self, ctx) -> None:
        self.run_shortcuts()
        with widgets.root_window(ctx):
            self.menus(ctx)
            ctx.layout_row([-1], 0)
            ctx.label(self.status)
            self.board_view(ctx)
            s = self.score
            ctx.layout_row([-1], 0)
            ctx.label(f"X {s['X']}   O {s['O']}   Draws {s['draw']}")
            ctx.label("Against the computer" if self.vs_computer else "Two players")
        if self.help_open:
            self.help_dialog(ctx)

    def run_shortcuts(self) -> None:
        for a in ACTIONS:
            if a.key and self.shortcut(a.key, a.mod) and a.enabled(self):
                a.run(self)
                return  # one action a frame

    def menus(self, ctx) -> None:
        items: dict[str, list[MenuItem | None]] = {}
        for a in ACTIONS:
            if a.menu:
                entries = items.setdefault(a.menu, [])
                if a.separator:
                    entries.append(None)
                entries.append(a.menu_item(self))
        if chosen := widgets.menu_bar(ctx, items):
            BY_MENU[chosen].run(self)

    def board_view(self, ctx) -> None:
        vp, style = ctx.viewport, ctx.style
        cell = max(min(vp.x - 40, vp.y - 160) // 3, 20)
        board_w = 3 * cell + 2 * style.spacing
        indent = max((vp.x - board_w) // 2 - style.padding - style.spacing, 0)
        line = winning_line(self.board) or ()
        for row in range(3):
            ctx.layout_row([indent] + [cell] * 3, cell)
            ctx.layout_next()  # centres the board
            for i in range(row * 3, row * 3 + 3):
                mark = self.board[i] if self.board[i] != "." else ""
                if ctx.button(mark, opt=Option.ALIGNCENTER, key=f"sq{i}"):
                    self.play(i)
                if i in line:
                    r = ctx.last_rect
                    ctx.draw_box(r, WIN_COLOR)
                    ctx.draw_box(Rect(r.x + 1, r.y + 1, r.w - 2, r.h - 2), WIN_COLOR)

    def help_dialog(self, ctx) -> None:
        with widgets.modal(ctx, "How to play", 260):
            ctx.layout_row([-1], 0)
            ctx.text(
                "Get three in a row. Click a square, or press 1 to 9: "
                "1 is the top left square, 9 the bottom right."
            )
            ctx.layout_row([80], 0)
            if ctx.button("OK", opt=Option.ALIGNCENTER) or ctx.key_pressed & Key.ESCAPE:
                self.help_open = False


# -- the action table ----------------------------------------------------

@dataclass(frozen=True)
class Action:
    menu: str | None  # None: shortcut only, no menu item
    label: str
    run: Callable[[TicTacToe], None]
    key: str = ""  # one character; "" for no shortcut
    mod: int = 0  # Mod bits, e.g. COMMAND_MOD
    checked: Callable[[TicTacToe], bool] | None = None
    enabled: Callable[[TicTacToe], bool] = lambda g: True
    separator: bool = False  # a separator above this item

    def menu_item(self, game: TicTacToe) -> MenuItem:
        return MenuItem(
            self.label,
            shortcut=shortcut_label(self.key, self.mod) if self.key else "",
            checked=self.checked(game) if self.checked else None,
            enabled=self.enabled(game),
        )


def _square(i: int) -> Action:
    return Action(None, f"Play square {i + 1}", lambda g: g.play(i),
                  key=str(i + 1), enabled=lambda g: g.can_play(i))  # fmt: skip


# fmt: off
ACTIONS: list[Action] = [
    Action("Game", "New game", TicTacToe.new_game, "n", COMMAND_MOD),
    Action("Game", "Undo move", TicTacToe.undo, "z", COMMAND_MOD, enabled=lambda g: g.can_undo),
    Action("Game", "Quit", TicTacToe.quit, "q", COMMAND_MOD, separator=True),
    Action("Players", "Two players", lambda g: g.set_mode(False, False), checked=lambda g: not g.vs_computer),
    Action("Players", "Against the computer", lambda g: g.set_mode(True, g.computer_first), checked=lambda g: g.vs_computer),
    Action("Players", "Computer plays first", lambda g: g.set_mode(True, not g.computer_first), checked=lambda g: g.computer_first, enabled=lambda g: g.vs_computer),
    Action("Players", "Reset score", TicTacToe.reset_score, separator=True),
    Action("Help", "How to play", lambda g: setattr(g, "help_open", True)),
    *(_square(i) for i in range(9)),
]
# fmt: on
BY_MENU = {(a.menu, a.label): a for a in ACTIONS if a.menu}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--png", help="save one frame to this PNG file and quit")
    TicTacToe().run(png=parser.parse_args().png)


if __name__ == "__main__":
    main()
