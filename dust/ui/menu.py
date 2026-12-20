"""The menu engine: every Dust menu runs through run_menu()."""

from collections.abc import Callable
from typing import Any

from .display import warn
from .prompts import Choice, select

# name -> (label, action). An action of None means "not available yet".
Command = tuple[str, Callable[[], Any] | None]
Commands = dict[str, Command]

# Reserved for the Back / Exit entry; don't use it as a command name.
_RETURN = "__return__"


def run_menu(title: str, commands: Commands, *, root: bool = False) -> None:
    """Show a menu until the user picks Back (or Exit, for the root menu).

    A submenu is just an action that calls run_menu() itself.
    """
    choices = [Choice(label, name) for name, (label, _) in commands.items()]
    choices.append(Choice("Exit" if root else "Back", _RETURN))

    while True:
        user_input = select(title, choices)

        if user_input == _RETURN:
            return

        _, action = commands[user_input]

        if action is None:
            warn("Not available yet.")
            continue

        action()
