"""Printing to the terminal."""

import sys
import time


# Checks if output is going to real terminal window
_TTY = sys.stdout.isatty()


def colored(code: str, text: str) -> str:
    """
    Decide whether to color the output.
    In a terminal (TTY) the color is added
    Outside / Anywhere else of a terminal only plain text is displayed
    :param code: The color code used for color output
    :param text: The text
    :return: Formatted Text with color
    """

    if _TTY:
        return f"\033[{code}m{text}\033[0m"
    else:
        return text


def header(text: str) -> None:
    print("\n" + colored("1;36", f"━━ {text} "))


def info(text: str) -> None:
    print(f"  {text}")


def ok(text: str) -> None:
    print(colored("32", f"  ✔ {text}"))


def warn(text: str) -> None:
    print(colored("33", f"  ! {text}"))


def danger(text: str) -> None:
    """A warning about something that can't be undone."""
    print(colored("1;31", f"  ! {text}"))


def error(text: str) -> None:
    print(colored("31", f"  ✖ {text}"))


def print_diagonal(text: str, delay: float = 0.02) -> int:
    """Print a block of text that sweeps in diagonally from the top-left corner
    to the bottom-right corner, using ANSI cursor movements.

    Each step draws one diagonal: every character whose row + column equals the
    step number, so the text fills in like a wave from corner to corner.
    """
    lines = text.splitlines()
    out = sys.stdout

    # Not a terminal (output piped or saved to a file): just print the text.
    if not out.isatty() or not lines:
        print(text)
        return 1

    rows = len(lines)
    width = max(len(line) for line in lines)

    # 1. Reserve the space: print empty lines so the block can't make the
    #    terminal scroll mid-animation, then move back up to the first line.
    out.write("\n" * rows)
    out.write(f"\033[{rows}A\r")
    out.write("\033[?25l")  # hide the cursor while drawing
    cur_r, cur_c = 0, 0     # where the cursor is now, relative to the block's corner

    def move_to(r: int, c: int) -> None:
        nonlocal cur_r, cur_c
        if r > cur_r:
            out.write(f"\033[{r - cur_r}B")   # down
        elif r < cur_r:
            out.write(f"\033[{cur_r - r}A")   # up
        out.write("\r")                       # start of the line
        if c:
            out.write(f"\033[{c}C")           # right c columns
        cur_r, cur_c = r, c

    try:
        # 2. Draw each diagonal d = row + col, from 0 to the far corner.
        for d in range(rows + width - 1):
            for r in range(rows):
                c = d - r
                if 0 <= c < len(lines[r]) and lines[r][c] != " ":
                    move_to(r, c)
                    out.write(lines[r][c])
                    cur_c += 1
            out.flush()
            time.sleep(delay)
    finally:
        # 3. Put the cursor on the line below the block and show it again.
        move_to(rows, 0)
        out.write("\033[?25h")
        out.flush()

    return 0
