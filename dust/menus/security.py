from .. import modules, ui


def security_menu() -> None:

    commands = {
        "export": ("Export Key Info", modules.export_key),
        "load": ("Load Key Info", modules.import_key),
    }

    ui.run_menu("Security Keys (+1)", commands)
