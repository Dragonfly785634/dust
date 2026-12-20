from .. import modules, ui


def testing_menu() -> None:

    commands = {
        "usb_connect": ("Connect iphone VIA USB", modules.connect_usb),
        "installed_apps": ("List Installed Apps on iphone", modules.show_installed_apps),
    }

    ui.run_menu("Testing Interface (-1)", commands)
