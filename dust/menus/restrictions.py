from .. import modules, ui


def restrictions_menu() -> None:

    commands = {
        "set": ("Set Restrictions", modules.set_restrictions),
        "block_list": ("Add Apps to Block List", modules.append_block_list),
        "update": ("Update Restrictions", modules.update_restrictions),
        "view": ("View Current Restrictions", modules.view_restrictions),
    }

    ui.run_menu("iphone Restrictions (+1)", commands)
