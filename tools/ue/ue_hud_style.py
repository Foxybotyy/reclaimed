"""Modern HUD, part 2: lays out and styles WBP_HUD (widgets from bp/hud_modern.py): rounded dark-glass panels, slim
rounded bars, numeric vitals, one amber accent. usage: python tools/ue/uerun.py tools/ue/ue_hud_style.py"""
import unreal

eal = unreal.EditorAssetLibrary
HUD = "/Game/Reclaimed/UI/WBP_HUD"
bp = eal.load_asset(HUD)
unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(bp)
TEXT = unreal.LinearColor(0.93, 0.95, 0.97, 1.0)
DIM = unreal.LinearColor(0.93, 0.95, 0.97, 0.62)
AMBER = unreal.LinearColor(1.0, 0.62, 0.14, 1.0)
GLASS = unreal.LinearColor(0.012, 0.015, 0.02, 0.62)
TRACK = unreal.LinearColor(1.0, 1.0, 1.0, 0.14)


def w(name):
    o = unreal.find_object(None, "%s.WBP_HUD:WidgetTree.%s" % (HUD, name))
    if o is None:
        raise RuntimeError("no widget " + name)
    return o


def place(name, left, top, width, height, ax=0.0, ay=0.0, alx=0.0, aly=0.0, z=2):
    s = w(name).get_editor_property("slot")
    ld = s.get_editor_property("layout_data")
    ld.set_editor_property("offsets", unreal.Margin(left, top, width, height))
    anchors = unreal.Anchors()
    anchors.set_editor_property("minimum", unreal.Vector2D(ax, ay))
    anchors.set_editor_property("maximum", unreal.Vector2D(ax, ay))
    ld.set_editor_property("anchors", anchors)
    ld.set_editor_property("alignment", unreal.Vector2D(alx, aly))
    s.set_editor_property("layout_data", ld)
    s.set_editor_property("auto_size", False)
    s.set_editor_property("z_order", z)


def rounded(color, radius, outline=None):
    b = unreal.SlateBrush()
    b.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX)
    b.set_editor_property("tint_color", unreal.SlateColor(specified_color=color))
    o = b.get_editor_property("outline_settings")
    o.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
    o.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
    o.set_editor_property("use_brush_transparency", True)
    if outline:
        o.set_editor_property("color", unreal.SlateColor(specified_color=outline))
        o.set_editor_property("width", 1.0)
    else:
        o.set_editor_property("width", 0.0)
    b.set_editor_property("outline_settings", o)
    return b


def panel(name):
    p = w(name)
    p.set_editor_property("background", rounded(unreal.LinearColor(1, 1, 1, 1), 10.0, unreal.LinearColor(1, 1, 1, 0.08)))
    p.set_editor_property("brush_color", GLASS)
    p.set_editor_property("visibility", unreal.SlateVisibility.HIT_TEST_INVISIBLE)


def text(name, size, color=TEXT, spacing=0, typeface="Regular", right=False):
    t = w(name)
    f = t.get_editor_property("font")
    f.set_editor_property("size", size)
    f.set_editor_property("letter_spacing", spacing)
    f.set_editor_property("typeface_font_name", typeface)
    t.set_editor_property("font", f)
    t.set_editor_property("color_and_opacity", unreal.SlateColor(specified_color=color))
    t.set_editor_property("shadow_offset", unreal.Vector2D(0, 1))
    t.set_editor_property("shadow_color_and_opacity", unreal.LinearColor(0, 0, 0, 0.55))
    if right:
        t.set_editor_property("justification", unreal.TextJustify.RIGHT)


def bar(name, color):
    b = w(name)
    st = b.get_editor_property("widget_style")
    st.set_editor_property("background_image", rounded(TRACK, 2.0))
    st.set_editor_property("fill_image", rounded(unreal.LinearColor(1, 1, 1, 1), 2.0))
    b.set_editor_property("widget_style", st)
    b.set_editor_property("fill_color_and_opacity", color)
    b.set_editor_property("border_padding", unreal.Vector2D(0, 0))


# vitals, bottom-left: label and value above a slim bar
VIT = [("Health", unreal.LinearColor(0.80, 0.03, 0.04, 1)), ("Hunger", unreal.LinearColor(1.0, 0.32, 0.02, 1)),
       ("Thirst", unreal.LinearColor(0.03, 0.28, 1.0, 1)), ("Battery", unreal.LinearColor(0.95, 0.75, 0.08, 1))]
PX, PW, PH = 28, 280, 148
place("VitalsPanel", PX, -PH - 28, PW, PH, 0.0, 1.0, z=1)
panel("VitalsPanel")
for i, (name, c) in enumerate(VIT):
    top = -PH - 28 + 12 + i * 33
    place("Lbl" + name, PX + 16, top, 140, 18, 0.0, 1.0)
    text("Lbl" + name, 10, DIM, 160, "Bold")
    place("Val" + name, PX + 16, top, PW - 32, 18, 0.0, 1.0)
    text("Val" + name, 10, TEXT, 40, "Bold", right=True)
    place(name + "Bar", PX + 16, top + 19, PW - 32, 4, 0.0, 1.0)
    bar(name + "Bar", c)

# weapon and gas, bottom-right
WW, WH = 300, 86
place("WeaponPanel", -WW - 28, -WH - 28, WW, WH, 1.0, 1.0, z=1)
panel("WeaponPanel")
place("WeaponText", -WW - 12, -WH - 28 + 11, WW - 32, 26, 1.0, 1.0)
text("WeaponText", 15, TEXT, 60, "Bold")
w("WeaponText").set_editor_property("justification", unreal.TextJustify.LEFT)
place("LblGas", -WW - 12, -WH - 28 + 44, 140, 18, 1.0, 1.0)
w("LblGas").set_editor_property("text", "ODM GAS")
text("LblGas", 10, DIM, 160, "Bold")
place("ValGas", -WW - 12, -WH - 28 + 44, WW - 32, 18, 1.0, 1.0)
text("ValGas", 10, TEXT, 40, "Bold", right=True)
place("GasBar", -WW - 12, -WH - 28 + 63, WW - 32, 4, 1.0, 1.0)
bar("GasBar", unreal.LinearColor(0.03, 0.62, 0.48, 1))

# objective, top-left: glass card with an amber edge
place("ObjectivePanel", 28, 28, 520, 92, z=-1)
panel("ObjectivePanel")
place("ObjectiveAccent", 28, 40, 3, 68, z=0)
w("ObjectiveAccent").set_editor_property("color_and_opacity", AMBER)
place("ObjectiveBox", 46, 38, 490, 76, z=0)
text("ObjectiveTitle", 10, AMBER, 240, "Bold")
text("ObjectiveText", 18, TEXT, 0, "Bold")
text("TargetText", 11, DIM, 60, "Regular")

# minimap, top-right
place("MinimapFrame", -248, 28, 220, 220, 1.0, 0.0, z=3)
place("MapHint", -248, 252, 220, 16, 1.0, 0.0, z=3)
text("MapHint", 9, DIM, 200, "Bold")
w("MapHint").set_editor_property("justification", unreal.TextJustify.CENTER)

# crosshair: always on (hooks, searching and shooting all aim with it)
place("Crosshair", 0, 0, 6, 6, 0.5, 0.5, 0.5, 0.5, z=4)
ch = w("Crosshair")
ch.set_editor_property("brush", rounded(unreal.LinearColor(1, 1, 1, 0.92), 3.0, unreal.LinearColor(0, 0, 0, 0.55)))
ch.set_editor_property("visibility", unreal.SlateVisibility.HIT_TEST_INVISIBLE)
# the values are filled in on the first tick after the menu closes; don't show "Text Block" behind it
for name in ("ValHealth", "ValHunger", "ValThirst", "ValBattery", "ValGas"):
    w(name).set_editor_property("text", "100%")
w("WeaponText").set_editor_property("text", "UNARMED")

# stamina, prompt, toast
place("StaminaBar", 0, -40, 200, 3, 0.5, 1.0, 0.5, 1.0, z=2)
bar("StaminaBar", unreal.LinearColor(0.93, 0.95, 0.97, 0.9))
text("PromptText", 15, TEXT, 30, "Bold")
text("ToastText", 15, TEXT, 20, "Regular")

# backpack and full map
inv = w("InvPanel")
inv.set_editor_property("background", rounded(unreal.LinearColor(1, 1, 1, 1), 12.0, unreal.LinearColor(1, 1, 1, 0.08)))
inv.set_editor_property("brush_color", unreal.LinearColor(0.012, 0.015, 0.02, 0.82))
text("InvText", 14, TEXT)
w("MapPanel").set_editor_property("brush_color", unreal.LinearColor(0.008, 0.01, 0.014, 0.9))
legend = "YOU  ▲          FUEL CAN  ●  amber          RELAY CAMP  ●  red          YOUR BASE  ●  green          M  CLOSE"
w("MapLegend").set_editor_property("text", legend)
text("MapLegend", 11, DIM, 120, "Bold")

unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_asset(HUD, only_if_is_dirty=False)
print("hud styled")
