"""How the user interface works. What the menus contain is in dust/menus."""

from .display import colored, danger, error, header, info, ok, print_diagonal, warn
from .menu import Command, Commands, run_menu
from .prompts import (
    Choice,
    End_Program,
    Separator,
    checkbox,
    checkbox_search,
    confirm,
    new_password,
    password,
    pause,
    select,
    text,
)
