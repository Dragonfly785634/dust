from .. import __version__, ui
from .restrictions import restrictions_menu
from .security import security_menu
from .system import system_menu
from .testing import testing_menu


def base_menu() -> None:

    commands = {
        "restrictions": ("iphone Restrictions", restrictions_menu),
        "keys": ("Security Keys", security_menu),
        "info": ("System Info", system_menu),
        "testing": ("Testing Interface", testing_menu),
    }

    ui.header(f"Dust {__version__}")
    ui.run_menu("Main Menu (Base)", commands, root=True)
