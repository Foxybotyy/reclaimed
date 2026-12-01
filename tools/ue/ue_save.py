"""Saving, part 1 (part 2 is bp/save_game.py): creates BP_ReclaimedSave and adds a NEW GAME button under the menu's main button,
styled like it. usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
SAVE = "/Game/Reclaimed/Blueprints/BP_ReclaimedSave"
MENU = "/Game/Reclaimed/UI/WBP_Menu"
if not eal.does_asset_exist(SAVE):
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.SaveGame)
    unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_ReclaimedSave", "/Game/Reclaimed/Blueprints", unreal.Blueprint, f)
    eal.save_asset(SAVE, only_if_is_dirty=False)


def w(name):
    return unreal.find_object(None, "%s.WBP_Menu:WidgetTree.%s" % (MENU, name))


bp = eal.load_asset(MENU)
unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(bp)
play, txt = w("BtnPlay"), w("TxtPlay")
new, ntxt = w("BtnNew"), w("TxtNew")
if new is None:
    print("BtnNew missing: add it with bp/save_game.py's widget step first")
else:
    new.set_editor_property("widget_style", play.get_editor_property("widget_style"))
    ntxt.set_editor_property("font", txt.get_editor_property("font"))
    ntxt.set_editor_property("color_and_opacity", txt.get_editor_property("color_and_opacity"))
    ntxt.set_editor_property("justification", txt.get_editor_property("justification"))
    ntxt.set_editor_property("text", "NEW GAME")
    ps, ns = play.get_editor_property("slot"), new.get_editor_property("slot")
    for k in ("padding", "horizontal_alignment", "vertical_alignment", "size"):
        ns.set_editor_property(k, ps.get_editor_property(k))
    ns.set_editor_property("padding", unreal.Margin(0, 6, 0, 6))
    bs = play.get_editor_property("slot")
    print("slot", bs.get_class().get_name())
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_asset(MENU, only_if_is_dirty=False)
    print("menu ok")
