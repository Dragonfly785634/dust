"""Asking the user for input."""

import questionary

from .display import warn


class End_Program(Exception):
    """The user pressed Ctrl-C or chose to stop."""


Choice = questionary.Choice
Separator = questionary.Separator


def _need(answer):
    if answer is None:
        raise End_Program()
    return answer


def confirm(message: str, default: bool = True) -> bool:
    return _need(questionary.confirm(message, default=default).ask())


def text(message: str, default: str = "", validate=None) -> str:
    return _need(questionary.text(message, default=default, validate=validate).ask())


def password(message: str) -> str:
    return _need(questionary.password(message).ask())


def new_password() -> str:
    while True:
        p1 = password("Create a password for the supervision key (min 8 characters):")
        if len(p1) < 8:
            warn("Too short.")
            continue
        if password("Type it again:") == p1:
            return p1
        warn("Those didn't match. Try again.")


def select(message: str, choices, default=None):
    return _need(questionary.select(message, choices=choices, default=default, instruction=" ").ask())


def checkbox(message: str, choices):
    return _need(questionary.checkbox(message, choices=choices, instruction=" ").ask())


def checkbox_search(message: str, choices):
    """A checkbox for long lists: typing filters it. Ticks are kept while the filter changes."""
    return _need(questionary.checkbox(
        message, choices=choices, use_search_filter=True, use_jk_keys=False,
        instruction="(space ticks an app, tick as many as you like, type to filter, enter when done)",
    ).ask())


def pause(message: str = "Press Enter when ready") -> None:
    _need(questionary.press_any_key_to_continue(message + " …").ask())
