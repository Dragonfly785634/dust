from .. import APP_DESCRIPTION, modules, ui


def system_menu() -> None:

    commands = {
        "logs": ("View Logs", modules.view_logs),
        "health": ("App Health", modules.app_health),
        "app": ("App Description", lambda: ui.print_diagonal(APP_DESCRIPTION)),
    }

    ui.run_menu("System Info (+1)", commands)
