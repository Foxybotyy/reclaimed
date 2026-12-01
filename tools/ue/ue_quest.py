"""The story's world side (logic: bp/story.py): imports ue_export/quest/*.glb, places the props (hidden until their step, each with a small
glint), the mast's warning light, extra zombies at the Scrapyard, the flats and the tower, the muzzle flash actor; styles the crosshair and hides
the stamina bar in WBP_HUD. Everything is tagged g:quest and replaced on re-runs. usage: python tools/ue/uerun.py <absolute path to this file>"""
import importlib
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", "..", "ue_export", "quest"))
DST = "/Game/Reclaimed/Quest"
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
TAG = "g:quest"
HUD = "/Game/Reclaimed/UI/WBP_HUD"

les.save_current_level()
les.load_level("/Engine/Maps/Entry")
g = U.Graph(U.MAT + "/M_MuzzleFlash", blend=unreal.BlendMode.BLEND_ADDITIVE, shading=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
c = g.custom(U.hlsl("flash"), [("UV", g.uv(0), ""), ("T", g.node(unreal.MaterialExpressionTime), ""), ("Glow", g.scalar("Glow", 40.0), "")], U.F3)
g.out(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
g.finish()
les.load_level("/Game/Reclaimed/Maps/City")

world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)

task = []
for name in ("q_amp", "q_battery", "q_cable", "q_mast", "q_flash"):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", os.path.join(SRC, name + ".glb"))
    t.set_editor_property("destination_path", DST)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", True)
    task.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(task)


def mesh_of(i):
    return next(eal.load_asset(p) for p in task[i].get_editor_property("imported_object_paths") if isinstance(eal.load_asset(p), unreal.StaticMesh))


def add_component(actor, cls):
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams()
    params.set_editor_property("parent_handle", handles[0])
    params.set_editor_property("new_class", cls)
    handle, reason = sds.add_new_subobject(params)
    return SDL.get_object(SDL.get_data(handle))


SPOTS_ACTOR = [a for a in eas.get_all_level_actors() if "lootspots" in [str(t) for t in a.tags]]  # query-only boxes round the loot


def ground(x, y, z=300.0, free=False):
    """the floor under (x, y) below z; with free, None when the point is inside something (furniture, a wall)"""
    r = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, z), unreal.Vector(x, y, z - 900.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, SPOTS_ACTOR, unreal.DrawDebugTrace.NONE, True)
    if r is None:
        return None if free else z - 300.0
    t = r.to_tuple()
    if free and (t[1] or z - t[4].z > 160.0):
        return None
    return t[4].z


def free_spot(x, y, z):
    """the nearest open floor to (x, y), searched outwards in 30 cm rings"""
    for ring in range(0, 8):
        for k in range(max(1, ring * 6)):
            a = 6.2832 * k / max(1, ring * 6)
            px, py = x + ring * 30.0 * __import__("math").cos(a), y + ring * 30.0 * __import__("math").sin(a)
            h = ground(px, py, z, free=True)
            if h is not None:
                return px, py, h
    return x, y, ground(x, y, z)


def light(actor, offset, color, cand, radius):
    p = add_component(actor, unreal.PointLightComponent)
    p.set_relative_location(unreal.Vector(*offset), False, False)
    p.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    p.set_editor_property("intensity", cand)
    p.set_editor_property("attenuation_radius", radius)
    p.set_editor_property("light_color", color)
    p.set_editor_property("cast_shadows", False)
    p.set_editor_property("volumetric_scattering_intensity", 0.0)
    return p


def prop(i, x, y, z, tag, yaw=0.0):
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw))
    a.tags = ["reclaimed", TAG, tag]
    a.set_actor_label(tag)
    a.set_folder_path("Gameplay/Quest")
    m = a.static_mesh_component
    m.set_mobility(unreal.ComponentMobility.MOVABLE)
    m.set_static_mesh(mesh_of(i))
    m.set_collision_profile_name("NoCollision")
    a.set_actor_hidden_in_game(True)
    return a


SPOTS = [(0, 21500, -17200, 150, "qamp"), (1, -27500, 31800, 150, "qbatt"), (2, -37080, -10520, 150, "qcable")]
for i, x, y, z0, tag in SPOTS:
    x, y, z = free_spot(x, y, z0)
    a = prop(i, x, y, z, tag)
    light(a, (0, 0, 70), unreal.Color(255, 205, 140, 255), 12.0, 350.0)
    print(tag, round(x), round(y), round(z))
ROOF = (2700.0, 8100.0)
zroof = ground(ROOF[0], ROOF[1], 13100.0)  # the open roof, above the top floor (12420)
m = prop(3, ROOF[0], ROOF[1], zroof, "qmast")
light(m, (0, 0, 120), unreal.Color(255, 205, 140, 255), 12.0, 400.0)
warn = eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(ROOF[0], ROOF[1], zroof + 500.0))
warn.tags = ["reclaimed", TAG, "qlight"]
warn.set_actor_label("qlight")
warn.set_folder_path("Gameplay/Quest")
lc = warn.get_component_by_class(unreal.PointLightComponent)
lc.set_mobility(unreal.ComponentMobility.MOVABLE)
lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
lc.set_editor_property("intensity", 0.0)
lc.set_editor_property("attenuation_radius", 3000.0)
lc.set_editor_property("light_color", unreal.Color(40, 40, 255, 255))
lc.set_editor_property("cast_shadows", False)
print("qmast roof", round(zroof))

fl = prop(4, 0, 0, -5000, "mflash")
fl.static_mesh_component.set_material(0, eal.load_asset(U.MAT + "/M_MuzzleFlash"))
fl.static_mesh_component.set_cast_shadow(False)
light(fl, (20, 0, 0), unreal.Color(120, 190, 255, 255), 60.0, 450.0)

Z = [a for a in eas.get_all_level_actors() if "zombie" in [str(t) for t in a.tags]]
rng = random.Random(9)
n = 0
for cx, cy, count in [(21500, -16500, 5), (24500, -13000, 3), (-37000, -12200, 4), (-27000, 30800, 3), (900, 8000, 3)]:
    for k in range(count):
        d = eas.duplicate_actor(Z[rng.randrange(len(Z))])
        d.tags = list(d.tags) + [TAG]
        d.set_folder_path("Gameplay/Zombies")
        x, y = cx + rng.uniform(-350, 350), cy + rng.uniform(-350, 350)
        d.set_actor_location(unreal.Vector(x, y, ground(x, y, 250.0) + 2.0), False, True)
        n += 1
print("zombies added", n)

# HUD: a dot with four ticks round it, each with a dark edge so they read against a bright sky; no stamina bar
bp = eal.load_asset(HUD)
unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(bp)


def w(name):
    o = unreal.find_object(None, "%s.WBP_HUD:WidgetTree.%s" % (HUD, name))
    if o is None:
        raise RuntimeError("no widget " + name)
    return o


def brush(radius):
    b = unreal.SlateBrush()
    b.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX)
    b.set_editor_property("tint_color", unreal.SlateColor(specified_color=unreal.LinearColor(1, 1, 1, 0.95)))
    o = b.get_editor_property("outline_settings")
    o.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
    o.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
    o.set_editor_property("use_brush_transparency", True)
    o.set_editor_property("color", unreal.SlateColor(specified_color=unreal.LinearColor(0, 0, 0, 0.8)))
    o.set_editor_property("width", 1.0)
    b.set_editor_property("outline_settings", o)
    return b


def place(name, x, y, wd, ht):
    s = w(name).get_editor_property("slot")
    ld = s.get_editor_property("layout_data")
    ld.set_editor_property("offsets", unreal.Margin(x, y, wd, ht))
    anchors = unreal.Anchors()
    anchors.set_editor_property("minimum", unreal.Vector2D(0.5, 0.5))
    anchors.set_editor_property("maximum", unreal.Vector2D(0.5, 0.5))
    ld.set_editor_property("anchors", anchors)
    ld.set_editor_property("alignment", unreal.Vector2D(0.5, 0.5))
    s.set_editor_property("layout_data", ld)
    s.set_editor_property("auto_size", False)
    s.set_editor_property("z_order", 4)
    w(name).set_editor_property("brush", brush(1.5))
    w(name).set_editor_property("visibility", unreal.SlateVisibility.HIT_TEST_INVISIBLE)
    w(name).set_editor_property("color_and_opacity", unreal.LinearColor(1, 1, 1, 1))


place("Crosshair", 0, 0, 5, 5)
place("CrossT", 0, -11, 3, 11)
place("CrossB", 0, 11, 3, 11)
place("CrossL", -11, 0, 11, 3)
place("CrossR", 11, 0, 11, 3)
w("StaminaBar").set_editor_property("visibility", unreal.SlateVisibility.COLLAPSED)
w("MapLegend").set_editor_property("text", "YOU  ▲          FUEL CAN  ●  amber          OBJECTIVE  ●  red          YOUR BASE  ●  green          M  CLOSE")
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_asset(HUD, only_if_is_dirty=False)
for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages():
    if p.get_name().startswith(DST) or "M_MuzzleFlash" in p.get_name():
        eal.save_asset(p.get_name(), only_if_is_dirty=False)
les.save_current_level()
print("quest built")
