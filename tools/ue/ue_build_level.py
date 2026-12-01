"""Builds /Game/Reclaimed/Maps/City from the imported assets and ue_export/ placement data (runs inside the editor).

usage (through tools/ue/uerun.py):  ue_build_level.py [all|statics|instances|colliders|lighting|player]
Everything this script spawns is tagged "reclaimed" and replaced on re-run.
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT = os.path.normpath(os.path.join(HERE, "..", "..", "ue_export"))
with open(os.path.join(EXPORT, "manifest.json")) as _f:
    MAN = json.load(_f)

MAP = "/Game/Reclaimed/Maps/City"
MESH = "/Game/Reclaimed/Meshes"
TAG = "reclaimed"

eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary

SMALL_PROPS = {"trashbag", "cardbox", "manhole", "tyre", "rim", "pcrate", "crate", "cone", "barrel", "barrel2", "trashcan", "trashcan2",
               "hydrant2", "duct", "secLight"}


def log(*a):
    unreal.log("[reclaimed] " + " ".join(str(x) for x in a))
    print(*a)


def open_map():
    world = unreal.EditorLevelLibrary.get_editor_world()
    if world and world.get_path_name().startswith(MAP):
        return
    if eal.does_asset_exist(MAP):
        les.load_level(MAP)
    else:
        les.new_level(MAP, False)


def clear(group):
    for a in eas.get_all_level_actors():
        tags = [str(t) for t in a.tags]
        if TAG in tags and (group is None or ("g:" + group) in tags):
            eas.destroy_actor(a)


def spawn(cls, group, folder, loc=(0, 0, 0), rot=(0, 0, 0), label=None):
    a = eas.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(*rot))
    a.tags = [TAG, "g:" + group]
    a.set_folder_path(folder)
    if label:
        a.set_actor_label(label)
    return a


def add_component(actor, cls, name):
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams()
    params.set_editor_property("parent_handle", handles[0])
    params.set_editor_property("new_class", cls)
    handle, reason = sds.add_new_subobject(params)
    if not SDL.is_handle_valid(handle):
        raise RuntimeError("could not add component: %s" % reason)
    sds.rename_subobject(handle, unreal.Text(name))
    return SDL.get_object(SDL.get_data(handle))


# ---------------------------------------------------------------------------------------------- statics
def build_statics():
    clear("statics")
    n = 0
    for s in MAN["statics"]:
        mesh = eal.load_asset(MESH + "/Statics/" + s["mesh"])
        if mesh is None:
            log("WARN missing", s["mesh"])
            continue
        a = spawn(unreal.StaticMeshActor, "statics", "City/Architecture", label=s["mesh"])
        c = a.static_mesh_component
        c.set_mobility(unreal.ComponentMobility.STATIC)
        c.set_static_mesh(mesh)
        c.set_cast_shadow(bool(s["shadow"]))
        c.set_collision_profile_name("NoCollision")
        n += 1
    log("statics", n)


# ---------------------------------------------------------------------------------------------- instanced layers
def read_instances(name):
    with open(os.path.join(EXPORT, "instances", name + ".json")) as f:
        d = json.load(f)
    data, out = d["data"], []
    for i in range(d["n"]):
        o = i * 14
        t = unreal.Transform()
        t.translation = unreal.Vector(data[o], data[o + 1], data[o + 2])
        t.rotation = unreal.Quat(data[o + 3], data[o + 4], data[o + 5], data[o + 6])
        t.scale3d = unreal.Vector(data[o + 7], data[o + 8], data[o + 9])
        out.append((t, data[o + 10:o + 14]))
    return out


def cull_for(key, p, t):
    if "cull" in p:
        return p["cull"]
    if t.get("plant"):
        tall = (t.get("size") or [0, 1, 0])[1]
        return (9000, 12000) if tall > 0.8 else (6000, 8000)
    if key in SMALL_PROPS:
        return (14000, 16000)
    return (0, 0)


def build_instances(only=None):
    if only is None:
        clear("instances")
    total = 0
    for key, p in MAN["placements"].items():
        if only and key not in only:
            continue
        if only:
            for a in eas.get_all_level_actors():
                if ("p:" + key) in [str(x) for x in a.tags]:
                    eas.destroy_actor(a)
        t = MAN["templates"][p["template"]]
        mesh = eal.load_asset(MESH + "/Props/" + t["mesh"])
        if mesh is None:
            log("WARN missing template mesh", t["mesh"])
            continue
        folder = "City/Vegetation" if (t.get("plant") or key.startswith("trees") or key in ("grass", "vines", "ivy")) else "City/Props"
        a = spawn(unreal.Actor, "instances", folder, label="ISM_" + key)
        a.tags = [TAG, "g:instances", "p:" + key]
        # the root must be static too, or the static instance component can't attach to it at play time
        a.root_component.set_mobility(unreal.ComponentMobility.STATIC)
        comp = add_component(a, unreal.HierarchicalInstancedStaticMeshComponent, "Instances")
        comp.set_mobility(unreal.ComponentMobility.STATIC)
        comp.set_static_mesh(mesh)
        comp.set_cast_shadow(bool(t.get("shadow", True)))
        comp.set_collision_profile_name("NoCollision")
        comp.set_num_custom_data_floats(4)
        c0, c1 = cull_for(key, p, t)
        if c1:
            comp.set_cull_distances(c0, c1)
        items = read_instances(key)
        comp.add_instances([x[0] for x in items], False, True)
        last = len(items) - 1
        for i, (_, cd) in enumerate(items):
            for k in range(4):
                comp.set_custom_data_value(i, k, cd[k], i == last and k == 3)
        total += len(items)
        log("placed", key, len(items))
    log("instances", total)


# ---------------------------------------------------------------------------------------------- collision
def build_colliders():
    clear("colliders")
    cube = eal.load_asset("/Engine/BasicShapes/Cube")
    a = spawn(unreal.Actor, "colliders", "City/Collision", label="Colliders")
    a.root_component.set_mobility(unreal.ComponentMobility.STATIC)
    comp = add_component(a, unreal.InstancedStaticMeshComponent, "Boxes")
    comp.set_static_mesh(cube)
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    comp.set_collision_profile_name("BlockAll")
    comp.set_cast_shadow(False)
    comp.set_editor_property("visible", False)
    comp.set_editor_property("hidden_in_game", True)
    comp.set_editor_property("affect_distance_field_lighting", False)
    xs = []
    for c in MAN["colliders"]:
        t = unreal.Transform()
        t.translation = unreal.Vector(*c["loc"])
        t.rotation = unreal.Quat(*c["q"])
        t.scale3d = unreal.Vector(*[e * 2 / 100.0 for e in c["ext"]])
        xs.append(t)
    comp.add_instances(xs, False, True)
    log("colliders", len(xs))


# ---------------------------------------------------------------------------------------------- sky & lighting
def build_lighting(preset="golden"):
    clear("lighting")
    s = MAN["sun"][preset]
    sun = spawn(unreal.DirectionalLight, "lighting", "Lighting", (0, 0, 2000), (0, s["pitch"], s["yaw"]), "Sun")
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", 9.0)
    lc.set_editor_property("atmosphere_sun_light", True)
    lc.set_editor_property("light_source_angle", 0.6)
    lc.set_editor_property("use_temperature", True)
    lc.set_editor_property("temperature", 5600.0)
    lc.set_editor_property("cast_cloud_shadows", True)
    lc.set_editor_property("volumetric_scattering_intensity", 1.4)
    spawn(unreal.SkyAtmosphere, "lighting", "Lighting", (0, 0, 0), label="SkyAtmosphere")
    sky = spawn(unreal.SkyLight, "lighting", "Lighting", (0, 0, 500), label="SkyLight")
    sc = sky.get_component_by_class(unreal.SkyLightComponent)
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("real_time_capture", True)
    sc.set_editor_property("intensity", 1.0)
    fog = spawn(unreal.ExponentialHeightFog, "lighting", "Lighting", (0, 0, -600), label="HeightFog")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.035)
    fc.set_editor_property("fog_height_falloff", 0.12)
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.55)
    fc.set_editor_property("volumetric_fog_extinction_scale", 0.6)
    fc.set_editor_property("start_distance", 800.0)
    spawn(unreal.VolumetricCloud, "lighting", "Lighting", (0, 0, 0), label="Clouds")
    ppv = spawn(unreal.PostProcessVolume, "lighting", "Lighting", (0, 0, 0), label="PostProcess")
    ppv.set_editor_property("unbound", True)
    st = ppv.get_editor_property("settings")
    def ov(name, value):
        st.set_editor_property("override_" + name, True)
        st.set_editor_property(name, value)
    ov("auto_exposure_bias", -0.3)
    ov("bloom_intensity", 0.45)
    ov("vignette_intensity", 0.35)
    ov("film_grain_intensity", 0.08)
    ov("lumen_scene_lighting_quality", 2.0)
    ov("lumen_scene_detail", 2.0)
    ov("lumen_final_gather_quality", 2.0)
    ov("lumen_reflection_quality", 2.0)
    ov("lumen_ray_lighting_mode", unreal.LumenRayLightingModeOverride.HIT_LIGHTING_FOR_REFLECTIONS)
    ov("local_exposure_shadow_contrast_scale", 0.85)
    ov("local_exposure_highlight_contrast_scale", 0.8)
    # the big merged building meshes get almost no Lumen bounce inside, so closed rooms went pitch black even at
    # noon: let a little skylight leak in everywhere (dim, but readable; the flashlight still matters)
    ov("lumen_skylight_leaking", 0.16)
    ppv.set_editor_property("settings", st)
    log("lighting", preset, s["pitch"], s["yaw"])


# ---------------------------------------------------------------------------------------------- player
def build_player():
    clear("player")
    sp = MAN["markers"]["spawn"]
    loc = sp["loc"]
    spawn(unreal.PlayerStart, "player", "Gameplay", (loc[0], loc[1], loc[2] + 100), (0, 0, sp["yaw"]), "PlayerStart")
    gm = eal.load_blueprint_class("/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode")
    ws = unreal.EditorLevelLibrary.get_editor_world().get_world_settings()
    ws.set_editor_property("default_game_mode", gm)
    ws.set_editor_property("kill_z", -3000.0)
    log("player start", loc, sp["yaw"])


def main(args):
    open_map()
    step = args[0] if args else "all"
    if step in ("all", "statics"):
        build_statics()
    if step in ("all", "instances"):
        build_instances(args[1:] or None)
    if step in ("all", "colliders"):
        build_colliders()
    if step in ("all", "lighting"):
        build_lighting(args[1] if len(args) > 1 else "golden")
    if step in ("all", "player"):
        build_player()
    les.save_current_level()
    log("saved", MAP)


main(sys.argv[1:])
