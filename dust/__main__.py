import argparse
import sys

from . import __version__, ui
from .menus import base_menu
from .services import connection


def main(argv=None) -> int:

    # Creates Command Line Parser
    # Also defines --help flag message
    parser = argparse.ArgumentParser(prog="dust", description="Block apps on an iPhone")
    # --version flag command
    parser.add_argument("--version", action="version", version=f"dust {__version__}")

    # add in individual arguments
    sub = parser.add_subparsers(dest="cmd")

    args = parser.parse_args(argv)

    try:
        if args.cmd is None:
            base_menu()
    except(ui.End_Program, KeyboardInterrupt):
        print()
        ui.info("Stopped Program")
        return 1
    finally:
        # Stop the background USB attach, however Dust ends
        connection.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
