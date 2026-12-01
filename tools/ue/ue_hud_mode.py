"""Styles WBP_HUD's ModeText (bp/hud_mode.py): the second line of the bottom-right weapon box, amber, 12 pt.
usage: python tools/ue/uerun.py tools/ue/ue_hud_mode.py"""
import unreal
src = open(r"C:/Users/badfo/OneDrive/Documents/unclaimed/tools/ue/ue_hud_style.py", encoding="utf-8").read()
exec(src.split("# weapon and gas, bottom-right")[0])
WW, WH = 300, 86
place("ModeText", -WW - 12, -WH - 28 + 46, WW - 32, 22, 1.0, 1.0, z=3)
text("ModeText", 12, AMBER, 80, "Bold")
w("ModeText").set_editor_property("justification", unreal.TextJustify.LEFT)
w("ModeText").set_editor_property("text", "")
for n in ("LblGas", "ValGas", "GasBar"):
    try:
        print(n, w(n).get_editor_property("visibility"))
    except Exception as e:
        print(n, "missing")
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
print("saved", eal.save_asset(HUD, False))
