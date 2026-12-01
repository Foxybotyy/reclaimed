"""The home screen, roster and menu widgets take keyboard focus (SetInputModeUIOnly focuses them; non-focusable widgets logged
"Attempting to focus Non-Focusable widget" at every start). usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
for p in ("/Game/Reclaimed/UI/WBP_Home", "/Game/Reclaimed/UI/WBP_Survivors", "/Game/Reclaimed/UI/WBP_Menu"):
    if not eal.does_asset_exist(p):
        continue
    cdo = unreal.get_default_object(eal.load_blueprint_class(p))
    cdo.set_editor_property("is_focusable", True)
    print("focusable", p.split("/")[-1], cdo.get_editor_property("is_focusable"), eal.save_asset(p, False), flush=True)
