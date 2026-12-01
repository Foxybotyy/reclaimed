"""Home screen and Survivors screen, part 3: layout and styling of WBP_Home / WBP_Survivors (widget trees: bp/home_widgets.py,
logic: bp/home.py). Same look as the HUD (ue_hud_style.py): rounded dark-glass panels, off-white text, one amber accent; gradient
shades (ue_export/ui/grad_*.png) keep text readable over the live city. 1920 x 1080 layout, anchored to the screen edges.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import os

import unreal

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
eal = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
UI = "/Game/Reclaimed/UI"
ROBOTO = unreal.load_object(None, "/Engine/EngineFonts/Roboto.Roboto")
TEXT = unreal.LinearColor(0.93, 0.92, 0.88, 1.0)
DIM = unreal.LinearColor(0.93, 0.92, 0.88, 0.62)
FAINT = unreal.LinearColor(0.93, 0.92, 0.88, 0.38)
AMBER = unreal.LinearColor(1.0, 0.6, 0.16, 1.0)
DARK = unreal.LinearColor(0.035, 0.03, 0.025, 1.0)
GLASS = unreal.LinearColor(0.012, 0.014, 0.018, 0.66)
GLASS_HI = unreal.LinearColor(0.05, 0.05, 0.055, 0.8)
HEROES = ["blond_fighter", "black_fighter", "anime_girl", "man_fighter", "hero6", "desert_survivalist"]
NAMES = ["WREN", "NIA", "JUNO", "COLE", "MARA", "SAHAR"]
HELP = ("WASD  move          SHIFT  sprint          SPACE  jump / climb / vault          C  crouch\n"
        "E  interact / search          LEFT CLICK  strike / fire          G  change weapon          X  reload\n"
        "ALT  roll          V  first / third person          F  flashlight          I  backpack          1-9  use / craft\n"
        "B  set up base          M  map          TAB / ESC  pause and settings\n\n"
        "Find fuel for the relay generator on the canal bridge, repair the radio mast and send the signal.\n"
        "The game saves by itself at every story step, at each fuel can, about once a minute and when you quit.")


def texture(name, file):
    path = "%s/%s" % (UI, name)
    t = unreal.AssetImportTask()
    t.filename = os.path.join(ROOT, "ue_export", "ui", file)
    t.destination_path = UI
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.save = False
    AT.import_asset_tasks([t])
    tx = eal.load_asset(path)
    tx.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tx.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tx.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tx.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    eal.save_asset(path, only_if_is_dirty=False)
    return tx


GRAD_H, GRAD_V = texture("T_UI_GradH", "grad_h.png"), texture("T_UI_GradV", "grad_v.png")


def rounded(color, radius, outline=None, width=1.0):
    b = unreal.SlateBrush()
    b.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX)
    b.set_editor_property("tint_color", unreal.SlateColor(specified_color=color))
    o = b.get_editor_property("outline_settings")
    o.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
    o.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
    o.set_editor_property("use_brush_transparency", True)
    o.set_editor_property("color", unreal.SlateColor(specified_color=outline or unreal.LinearColor(0, 0, 0, 0)))
    o.set_editor_property("width", width if outline else 0.0)
    b.set_editor_property("outline_settings", o)
    return b


def image_brush(tex, size, tint=unreal.LinearColor(1, 1, 1, 1)):
    b = unreal.SlateBrush()
    b.set_editor_property("resource_object", tex)
    v = unreal.DeprecateSlateVector2D()  # the brush's size type has no constructor in Python: set it from text
    v.import_text("(X=%f,Y=%f)" % size)
    b.set_editor_property("image_size", v)
    b.set_editor_property("tint_color", unreal.SlateColor(specified_color=tint))
    return b


class Tree:
    def __init__(self, asset):
        self.asset = asset
        self.bp = eal.load_asset("%s/%s" % (UI, asset))
        unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(self.bp)

    def w(self, name):
        o = unreal.find_object(None, "%s/%s.%s:WidgetTree.%s" % (UI, self.asset, self.asset, name))
        if o is None:
            raise RuntimeError("no widget %s in %s" % (name, self.asset))
        return o

    def place(self, name, x, y, wd=0.0, ht=0.0, anchor=(0, 0), anchor_max=None, align=(0, 0), auto=False, z=1):
        s = self.w(name).get_editor_property("slot")
        ld = s.get_editor_property("layout_data")
        ld.set_editor_property("offsets", unreal.Margin(x, y, wd, ht))
        a = unreal.Anchors()
        a.set_editor_property("minimum", unreal.Vector2D(*anchor))
        a.set_editor_property("maximum", unreal.Vector2D(*(anchor_max or anchor)))
        ld.set_editor_property("anchors", a)
        ld.set_editor_property("alignment", unreal.Vector2D(*align))
        s.set_editor_property("layout_data", ld)
        s.set_editor_property("auto_size", auto)
        s.set_editor_property("z_order", z)

    def text(self, name, s, size, face="Bold", color=TEXT, spacing=0, wrap=0.0, just=None, shadow=True):
        t = self.w(name)
        f = unreal.SlateFontInfo()
        f.set_editor_property("font_object", ROBOTO)
        f.set_editor_property("typeface_font_name", face)
        f.set_editor_property("size", size)
        f.set_editor_property("letter_spacing", spacing)
        t.set_editor_property("font", f)
        t.set_editor_property("text", s)
        t.set_editor_property("color_and_opacity", unreal.SlateColor(specified_color=color))
        if shadow:
            t.set_editor_property("shadow_offset", unreal.Vector2D(1, 1))
            t.set_editor_property("shadow_color_and_opacity", unreal.LinearColor(0, 0, 0, 0.55))
        if wrap:
            t.set_editor_property("auto_wrap_text", False)
            t.set_editor_property("wrap_text_at", wrap)
        if just:
            t.set_editor_property("justification", just)

    def panel(self, name, color=GLASS, pad=(20, 18, 20, 18), radius=10.0, outline=unreal.LinearColor(1, 1, 1, 0.07)):
        p = self.w(name)
        p.set_editor_property("background", rounded(unreal.LinearColor(1, 1, 1, 1), radius, outline))
        p.set_editor_property("brush_color", color)
        p.set_editor_property("padding", unreal.Margin(*pad))

    def button(self, name, normal=GLASS, hovered=GLASS_HI, pressed=None, outline_hover=AMBER, radius=8.0, pad=(18, 12, 18, 12)):
        b = self.w(name)
        st = b.get_editor_property("widget_style")
        st.set_editor_property("normal", rounded(normal, radius, unreal.LinearColor(1, 1, 1, 0.08)))
        st.set_editor_property("hovered", rounded(hovered, radius, outline_hover, 1.5))
        st.set_editor_property("pressed", rounded(pressed or hovered, radius, outline_hover, 2.0))
        st.set_editor_property("disabled", rounded(unreal.LinearColor(0.02, 0.02, 0.02, 0.4), radius))
        st.set_editor_property("normal_padding", unreal.Margin(*pad))
        st.set_editor_property("pressed_padding", unreal.Margin(pad[0], pad[1] + 1, pad[2], pad[3] - 1))
        b.set_editor_property("widget_style", st)
        b.set_editor_property("background_color", unreal.LinearColor(1, 1, 1, 1))
        b.set_editor_property("is_focusable", False)

    def child_slot(self, name, pad=(0, 0, 0, 0), h=None, v=None, fill=False):
        s = self.w(name).get_editor_property("slot")
        s.set_editor_property("padding", unreal.Margin(*pad))
        if h is not None:
            s.set_editor_property("horizontal_alignment", h)
        if v is not None:
            s.set_editor_property("vertical_alignment", v)
        if fill:
            sz = unreal.SlateChildSize()
            sz.set_editor_property("size_rule", unreal.SlateSizeRule.FILL)
            s.set_editor_property("size", sz)

    def shade(self, name, tex, anchor, anchor_max, x, y, wd, ht, align, flip=None, alpha=0.82):
        img = self.w(name)
        img.set_editor_property("brush", image_brush(tex, (4, 4), unreal.LinearColor(0, 0, 0, alpha)))
        img.set_editor_property("visibility", unreal.SlateVisibility.HIT_TEST_INVISIBLE)
        if flip:
            tr = unreal.WidgetTransform()
            tr.set_editor_property("scale", unreal.Vector2D(*flip))
            img.set_editor_property("render_transform", tr)
            img.set_editor_property("render_transform_pivot", unreal.Vector2D(0.5, 0.5))
        self.place(name, x, y, wd, ht, anchor, anchor_max, align, z=0)

    def done(self):
        unreal.BlueprintEditorLibrary.compile_blueprint(self.bp)
        eal.save_asset("%s/%s" % (UI, self.asset), only_if_is_dirty=False)


HL, HC, HR, HF = (unreal.HorizontalAlignment.H_ALIGN_LEFT, unreal.HorizontalAlignment.H_ALIGN_CENTER, unreal.HorizontalAlignment.H_ALIGN_RIGHT,
                  unreal.HorizontalAlignment.H_ALIGN_FILL)
VT, VC, VB, VF = (unreal.VerticalAlignment.V_ALIGN_TOP, unreal.VerticalAlignment.V_ALIGN_CENTER, unreal.VerticalAlignment.V_ALIGN_BOTTOM,
                  unreal.VerticalAlignment.V_ALIGN_FILL)
COLLAPSED = unreal.SlateVisibility.COLLAPSED

# ---------------------------------------------------------------- home
h = Tree("WBP_Home")
h.shade("ShadeL", GRAD_H, (0, 0), (0, 1), 0, 0, 760, 0, (0, 0))
h.shade("ShadeR", GRAD_H, (1, 0), (1, 1), 0, 0, 700, 0, (1, 0), flip=(-1, 1))
h.shade("ShadeB", GRAD_V, (0, 1), (1, 1), 0, 0, 0, 330, (0, 1))
h.shade("ShadeT", GRAD_V, (0, 0), (1, 0), 0, 0, 0, 190, (0, 0), flip=(1, -1), alpha=0.7)
h.text("Title", "RECLAIMED", 52, "Bold", TEXT, 520)
h.place("Title", 64, 40, auto=True, z=2)
h.text("TitleSub", "THE CITY IS WAITING", 14, "Bold", AMBER, 420)
h.place("TitleSub", 68, 112, auto=True, z=2)
for chip, txt, s in (("ChipScrap", "TxtScrap", "SCRAP   0"), ("ChipFuel", "TxtFuel", "FUEL   0 / 4"), ("ChipTime", "TxtTime", "SURVIVED   0:00")):
    h.panel(chip, pad=(18, 9, 18, 9), radius=8.0)
    h.child_slot(chip, pad=(10, 0, 0, 0))
    h.text(txt, s, 15, "Bold", TEXT, 180)
h.place("TopBar", -64, 52, anchor=(1, 0), align=(1, 0), auto=True, z=2)
# left column
h.place("LeftCol", 64, 190, 390, 0, auto=True, z=2)
for card in ("CardSurv", "CardProg"):
    h.panel(card)
    h.child_slot(card, pad=(0, 0, 0, 12), h=HF)
h.text("TxtSurvTag", "SURVIVOR", 12, "Bold", AMBER, 300)
h.text("TxtSurvName", "WREN CALLOWAY", 26, "Bold", TEXT, 100)
h.text("TxtSurvBio", "", 15, "Regular", DIM, 0, wrap=340.0)
h.child_slot("TxtSurvName", pad=(0, 4, 0, 6))
h.text("TxtProgTag", "PROGRESS", 12, "Bold", AMBER, 300)
h.text("TxtProg1", "New survivor", 16, "Regular", TEXT)
h.text("TxtProg2", "", 16, "Regular", DIM)
h.text("TxtProg3", "", 16, "Regular", DIM)
h.child_slot("TxtProg1", pad=(0, 6, 0, 2))
for btn, txt, s in (("BtnSurvivors", "TxtBSurvivors", "SURVIVORS"), ("BtnSettings", "TxtBSettings", "SETTINGS"), ("BtnHelp", "TxtBHelp", "HOW TO PLAY")):
    h.button(btn)
    h.child_slot(btn, pad=(0, 0, 0, 8), h=HF)
    h.text(txt, s, 17, "Bold", TEXT, 220)
    h.child_slot(txt, h=HL, v=VC)
# right column: game modes
h.place("ModeCol", -64, 190, 420, 0, anchor=(1, 0), align=(1, 0), auto=True, z=2)
h.text("TxtModes", "GAME MODES", 12, "Bold", AMBER, 300)
h.child_slot("TxtModes", pad=(4, 0, 0, 10), h=HR)
for btn, vb, t1, t2, s1, s2, on in (("BtnStory", "VStory", "TxtStory", "TxtStorySub", "STORY", "Find fuel, fix the mast, send the signal", True),
                                    ("BtnFree", "VFree", "TxtFree", "TxtFreeSub", "FREE ROAM", "The whole city, no objective, no saves", True),
                                    ("BtnHorde", "VHorde", "TxtHorde", "TxtHordeSub", "HORDE SURVIVAL", "Endless waves of the dead, all night", True),
                                    ("BtnNight", "VNight", "TxtNight", "TxtNightSub", "NIGHT HUNT", "Reach the extraction before dawn", True)):
    h.button(btn, pad=(22, 14, 22, 14), radius=10.0)
    h.child_slot(btn, pad=(0, 0, 0, 10), h=HF)
    h.child_slot(vb, h=HR, v=VC)
    h.text(t1, s1, 24, "Bold", TEXT if on else FAINT, 160, just=unreal.TextJustify.RIGHT)
    h.text(t2, s2, 14, "Regular" if on else "Bold", DIM if on else unreal.LinearColor(1.0, 0.6, 0.16, 0.6), 0 if on else 260,
           just=unreal.TextJustify.RIGHT)
    h.child_slot(t1, h=HR)
    h.child_slot(t2, h=HR)
h.button("BtnNewStory", normal=unreal.LinearColor(0, 0, 0, 0), hovered=unreal.LinearColor(0, 0, 0, 0.25), pad=(8, 4, 8, 4))
h.child_slot("BtnNewStory", pad=(0, 2, 0, 0), h=HR)
h.text("TxtNewStory", "START A NEW STORY", 13, "Bold", DIM, 220)
# play / quit / note
h.button("BtnPlay", normal=AMBER, hovered=unreal.LinearColor(1.0, 0.7, 0.3, 1.0), pressed=unreal.LinearColor(0.85, 0.5, 0.12, 1.0),
         outline_hover=unreal.LinearColor(1, 1, 1, 0.6), radius=12.0, pad=(30, 14, 30, 14))
h.place("BtnPlay", -64, -56, 420, 104, anchor=(1, 1), align=(1, 1), z=3)
h.child_slot("VPlay", h=HC, v=VC)
h.text("TxtPlayBig", "PLAY", 40, "Bold", DARK, 900, just=unreal.TextJustify.CENTER, shadow=False)
h.text("TxtPlayMode", "STORY", 14, "Bold", unreal.LinearColor(0.035, 0.03, 0.025, 0.75), 300, just=unreal.TextJustify.CENTER, shadow=False)
h.child_slot("TxtPlayBig", h=HC)
h.child_slot("TxtPlayMode", h=HC)
h.button("BtnQuit", pad=(24, 12, 24, 12))
h.place("BtnQuit", 64, -56, 180, 54, anchor=(0, 1), align=(0, 1), z=3)
h.text("TxtQuit", "QUIT", 17, "Bold", DIM, 260)
h.child_slot("TxtQuit", h=HC, v=VC)
h.text("TxtNote", "", 15, "Bold", AMBER, 120, just=unreal.TextJustify.RIGHT)
h.place("TxtNote", -64, -176, auto=True, anchor=(1, 1), align=(1, 1), z=3)
# help and confirm
h.panel("HelpPanel", color=unreal.LinearColor(0.008, 0.01, 0.012, 0.93), pad=(40, 34, 40, 30), radius=14.0)
h.place("HelpPanel", 0, 0, 1180, 0, anchor=(0.5, 0.5), align=(0.5, 0.5), auto=True, z=10)
h.w("HelpPanel").set_editor_property("visibility", COLLAPSED)
h.text("TxtHelpTitle", "HOW TO PLAY", 26, "Bold", TEXT, 300)
h.text("TxtHelpBody", HELP, 17, "Regular", DIM)
h.child_slot("TxtHelpBody", pad=(0, 16, 0, 24))
h.button("BtnHelpClose", pad=(26, 10, 26, 10))
h.child_slot("BtnHelpClose", h=HR)
h.text("TxtHelpClose", "CLOSE", 16, "Bold", TEXT, 260)
h.panel("ConfirmPanel", color=unreal.LinearColor(0.008, 0.01, 0.012, 0.95), pad=(36, 30, 36, 26), radius=14.0)
h.place("ConfirmPanel", 0, 0, 640, 0, anchor=(0.5, 0.5), align=(0.5, 0.5), auto=True, z=11)
h.w("ConfirmPanel").set_editor_property("visibility", COLLAPSED)
h.text("TxtConfirm", "Start a new story?\nYour saved progress will be lost.", 20, "Bold", TEXT, 60)
h.child_slot("TxtConfirm", pad=(0, 0, 0, 22))
h.child_slot("HConf", h=HR)
h.button("BtnYes", normal=AMBER, hovered=unreal.LinearColor(1.0, 0.7, 0.3, 1.0), outline_hover=unreal.LinearColor(1, 1, 1, 0.6), pad=(24, 10, 24, 10))
h.child_slot("BtnYes", pad=(0, 0, 12, 0))
h.text("TxtYes", "START OVER", 16, "Bold", DARK, 200, shadow=False)
h.button("BtnNo", pad=(24, 10, 24, 10))
h.text("TxtNo", "CANCEL", 16, "Bold", TEXT, 200)
h.done()
print("home styled")

# ---------------------------------------------------------------- survivors
s = Tree("WBP_Survivors")
s.shade("ShadeB", GRAD_V, (0, 1), (1, 1), 0, 0, 0, 460, (0, 1), alpha=0.88)
s.shade("ShadeL", GRAD_H, (0, 0), (0, 1), 0, 0, 820, 0, (0, 0))
s.text("TxtHeader", "SURVIVORS", 52, "Bold", TEXT, 520)
s.place("TxtHeader", 64, 40, auto=True, z=2)
s.text("TxtHeaderSub", "CHOOSE WHO YOU PLAY AS", 14, "Bold", AMBER, 420)
s.place("TxtHeaderSub", 68, 112, auto=True, z=2)
s.place("Detail", 64, 200, 560, 0, auto=True, z=2)
s.text("TxtName", "WREN CALLOWAY", 40, "Bold", TEXT, 140)
s.text("TxtBio", "", 19, "Regular", DIM, 0, wrap=520.0)
s.child_slot("TxtBio", pad=(0, 10, 0, 14))
s.text("TxtSelTag", "", 14, "Bold", AMBER, 300)
s.place("Cards", 0, -176, auto=True, anchor=(0.5, 1), align=(0.5, 1), z=2)
for k, mid in enumerate(HEROES):
    s.button("Card%d" % k, normal=unreal.LinearColor(0.02, 0.02, 0.025, 0.55), hovered=unreal.LinearColor(0.06, 0.06, 0.06, 0.7), radius=10.0, pad=(0, 0, 0, 0))
    s.child_slot("Card%d" % k, pad=(7, 0, 7, 0))
    img = s.w("ImgP%d" % k)
    img.set_editor_property("brush", image_brush(eal.load_asset("/Game/Reclaimed/Heroes/%s/T_%s_Portrait" % (mid, mid)), (168, 210)))
    s.child_slot("ImgP%d" % k, h=HC, v=VC)
    s.panel("Strip%d" % k, color=unreal.LinearColor(0.01, 0.01, 0.012, 0.72), pad=(0, 6, 0, 6), radius=0.0, outline=None)
    s.child_slot("Strip%d" % k, h=HF, v=VB)
    s.text("TxtC%d" % k, NAMES[k], 14, "Bold", TEXT, 300, just=unreal.TextJustify.CENTER)
    s.w("Strip%d" % k).set_editor_property("horizontal_alignment", HC)
    sel = s.w("Sel%d" % k)
    bar = rounded(AMBER, 2.0)
    v = unreal.DeprecateSlateVector2D()
    v.import_text("(X=168.0,Y=5.0)")
    bar.set_editor_property("image_size", v)
    sel.set_editor_property("brush", bar)
    s.child_slot("Sel%d" % k, pad=(0, 0, 0, 0), h=HF, v=VT)
    sel.set_editor_property("visibility", unreal.SlateVisibility.HIDDEN if k else unreal.SlateVisibility.HIT_TEST_INVISIBLE)
s.button("BtnSelect", normal=AMBER, hovered=unreal.LinearColor(1.0, 0.7, 0.3, 1.0), pressed=unreal.LinearColor(0.85, 0.5, 0.12, 1.0),
         outline_hover=unreal.LinearColor(1, 1, 1, 0.6), radius=12.0)
s.place("BtnSelect", -64, -56, 320, 84, anchor=(1, 1), align=(1, 1), z=3)
s.text("TxtSelect", "SELECT", 30, "Bold", DARK, 700, shadow=False)
s.child_slot("TxtSelect", h=HC, v=VC)
s.button("BtnBack", pad=(24, 12, 24, 12))
s.place("BtnBack", 64, -56, 180, 54, anchor=(0, 1), align=(0, 1), z=3)
s.text("TxtBack", "BACK", 17, "Bold", DIM, 260)
s.child_slot("TxtBack", h=HC, v=VC)
s.done()
print("survivors styled")
