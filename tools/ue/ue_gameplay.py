"""Gameplay setup for the Unreal build (runs inside the editor).

usage (through tools/ue/uerun.py):  ue_gameplay.py [audio|place|all]
- audio: imports game/assets/audio/*.wav into /Game/Reclaimed/Audio (ambience + generator loop set to loop)
- place: fuel cans (with a warm glint light), relay generator, radio, relay light, ending camera,
         ambient sound emitters (wind / leaves / rumble everywhere, canal water along the canal)
The game logic itself lives in /Game/Reclaimed/Blueprints/BP_GameDirector (built through the Unreal MCP).
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
with open(os.path.join(ROOT, "ue_export", "manifest.json")) as _f:
    MAN = json.load(_f)
AUDIO_SRC = os.path.join(ROOT, "ue_export", "audio")  # CC0 Freesound recordings, see tools/ue/process_audio.py
AUDIO = "/Game/Reclaimed/Audio"
MAP = "/Game/Reclaimed/Maps/City"
LOOPING = {"amb_wind", "amb_gust", "amb_leaves", "amb_birds", "amb_night", "amb_water", "amb_water_wall", "amb_outfall",
           "amb_drips", "generator_loop"}
# drain outfalls in the canal walls (Godot x, z of the water below each pipe); same list as OUTFALLS in citygen layout.js
OUTFALLS = [(-150, -58.5), (-95, -41.5), (-40, -58.5), (35, -41.5), (110, -58.5), (160, -41.5)]
POSITIONAL = (["bird_%d" % i for i in range(10)] + ["owl_0", "owl_1", "generator_loop", "generator_start", "creak_0", "creak_1", "creak_2"]
              + ["rat_%d" % i for i in range(4)] + ["dog_attack_%d" % i for i in range(4)] + ["dog_bark", "dog_growl"])

eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary


def log(*a):
    unreal.log("[reclaimed] " + " ".join(str(x) for x in a))
    print(*a)


def step_audio():
    tasks = []
    for f in sorted(os.listdir(AUDIO_SRC)):
        if not f.endswith(".wav"):
            continue
        t = unreal.AssetImportTask()
        t.filename = os.path.join(AUDIO_SRC, f)
        t.destination_path = AUDIO
        t.destination_name = "S_" + f[:-4]
        t.automated = True
        t.replace_existing = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for name in LOOPING:
        s = eal.load_asset(AUDIO + "/S_" + name)
        if s:
            s.set_editor_property("looping", True)
    att = eal.load_asset(AUDIO + "/ATT_World")
    for name in POSITIONAL:
        s = eal.load_asset(AUDIO + "/S_" + name)
        if s and att:
            s.set_editor_property("attenuation_settings", att)
    eal.save_directory(AUDIO, only_if_is_dirty=True, recursive=True)
    log("audio", len(tasks))


def add_component(actor, cls, name):
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams()
    params.set_editor_property("parent_handle", handles[0])
    params.set_editor_property("new_class", cls)
    handle, reason = sds.add_new_subobject(params)
    sds.rename_subobject(handle, unreal.Text(name))
    return SDL.get_object(SDL.get_data(handle))


def spawn(cls, loc, rot=(0, 0, 0), label=None, tags=(), folder="Gameplay"):
    a = eas.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(*rot))
    a.tags = ["reclaimed", "g:gameplay"] + list(tags)
    a.set_folder_path(folder)
    if label:
        a.set_actor_label(label)
    return a


def prop(mesh, loc, yaw, label, tags, scale=1.0):
    a = spawn(unreal.StaticMeshActor, loc, (0, 0, yaw), label, tags)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(eal.load_asset("/Game/Reclaimed/Meshes/Props/" + mesh))
    c.set_collision_profile_name("BlockAllDynamic")
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    return a


def ambient(sound, loc, label, spatial, radius=0.0, volume=1.0, tags=()):
    a = spawn(unreal.AmbientSound, loc, label=label, tags=tags, folder="Gameplay/Audio")
    c = a.get_component_by_class(unreal.AudioComponent)
    c.set_editor_property("sound", eal.load_asset(AUDIO + "/S_" + sound))
    c.set_editor_property("volume_multiplier", volume)
    c.set_editor_property("allow_spatialization", spatial)
    if spatial:
        c.set_editor_property("override_attenuation", True)
        att = c.get_editor_property("attenuation_overrides")
        att.set_editor_property("falloff_distance", radius)
        att.set_editor_property("attenuation_shape_extents", unreal.Vector(radius * 0.25, 0, 0))
        c.set_editor_property("attenuation_overrides", att)
    return a


def step_place():
    if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith(MAP):
        les.load_level(MAP)
    for a in eas.get_all_level_actors():
        if "g:gameplay" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    mk = MAN["markers"]
    for i, c in enumerate(mk["cans"]):
        a = prop("jerrycan", c["loc"], c["yaw"], "FuelCan_%d" % (i + 1), ["fuelcan"])
        glint = add_component(a, unreal.PointLightComponent, "Glint")
        glint.set_relative_location(unreal.Vector(0, 0, 55), False, False)
        glint.set_editor_property("intensity", 6.0)
        glint.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        glint.set_editor_property("attenuation_radius", 250.0)
        glint.set_editor_property("light_color", unreal.Color(255, 205, 140, 255))
        glint.set_editor_property("cast_shadows", False)
        glint.set_editor_property("volumetric_scattering_intensity", 0.0)
    r = mk["relay"]
    prop("generator", (r[0] + 60, r[1] - 60, r[2]), -80.0, "Generator", ["generator"])
    prop("radio", (r[0] - 30, r[1] + 60, r[2] + 76), 74.0, "Radio", ["radio"], 1.4)
    light = spawn(unreal.PointLight, (r[0] - 30, r[1] + 60, r[2] + 130), label="RelayLight", tags=["relaylight"])
    lc = light.get_component_by_class(unreal.PointLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lc.set_editor_property("intensity", 0.0)
    lc.set_editor_property("attenuation_radius", 700.0)
    lc.set_editor_property("light_color", unreal.Color(255, 190, 115, 255))
    # ending: the camera cranes up from the relay and looks west along the canal
    cam = spawn(unreal.CameraActor, (r[0] + 800, r[1] - 200, r[2] + 2600), (0, -12, 180), "EndCamera", ["endcam"])
    cc = cam.get_component_by_class(unreal.CameraComponent)
    cc.set_editor_property("field_of_view", 70.0)
    cc.set_editor_property("constrain_aspect_ratio", False)
    # ambience: wind / leaves / rumble everywhere, water along the canal
    ambient("amb_wind", (0, 0, 2000), "Amb_Abandoned", False, volume=0.55)
    ambient("amb_gust", (0, 0, 2000), "Amb_Gusts", False, volume=0.22)
    ambient("amb_leaves", (0, 0, 2000), "Amb_Leaves", False, volume=0.35)
    ambient("amb_birds", (0, 0, 2000), "Amb_Birds", False, volume=0.3, tags=["ambday"])
    ambient("amb_night", (0, 0, 2000), "Amb_Night", False, volume=0.0, tags=["ambnight"])
    # canal: lapping along both walls, sloshing where the pipes sit in the water, drain outfalls, drips under the bridge
    for x in range(-18000, 18001, 3000):
        for y in (-5900, -4100):
            ambient("amb_water", (x + (y + 5000) * 0.8, y, -380), "Amb_Water", True, radius=1800.0, volume=0.75)
    for x in range(-18000, 18001, 6000):
        ambient("amb_water_wall", (x, -4500, -400), "Amb_WaterWall", True, radius=900.0, volume=0.6)
    for x, z in OUTFALLS:
        ambient("amb_outfall", (x * 100, z * 100, -380), "Amb_Outfall", True, radius=1400.0, volume=0.8)
    ambient("amb_drips", (0, -5000, -300), "Amb_BridgeDrips", True, radius=1200.0, volume=0.7)
    # the director that runs the game
    bp = eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_GameDirector")
    if bp:
        spawn(bp, (r[0], r[1], r[2] + 300), label="GameDirector")
    les.save_current_level()
    log("gameplay placed")


def step_extras():
    """Flashlight, sun / fog tags for the time-of-day setting, grass grid + grass footsteps, tick while paused."""
    if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith(MAP):
        les.load_level(MAP)
    for a in eas.get_all_level_actors():
        label = a.get_actor_label()
        tags = [str(t) for t in a.tags]
        if label == "Sun" and "sun" not in tags:
            a.tags = tags + ["sun"]
        if label == "HeightFog" and "fog" not in tags:
            a.tags = tags + ["fog"]
        if label == "Flashlight":
            eas.destroy_actor(a)
    fl = spawn(unreal.SpotLight, (0, 0, 0), label="Flashlight", tags=["flashlight"])
    lc = fl.get_component_by_class(unreal.SpotLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    lc.set_editor_property("intensity", 160.0)  # soft enough for close walls indoors
    lc.set_editor_property("inner_cone_angle", 10.0)
    lc.set_editor_property("outer_cone_angle", 34.0)
    lc.set_editor_property("source_radius", 6.0)
    lc.set_editor_property("attenuation_radius", 2800.0)
    lc.set_editor_property("light_color", unreal.Color(255, 236, 205, 255))
    lc.set_editor_property("volumetric_scattering_intensity", 0.4)
    lc.set_editor_property("visible", False)
    # night: a moon (second atmosphere light, off by day) and night exposure on the player cameras
    for a in eas.get_all_level_actors():
        if a.get_actor_label() in ("Moon", "ThirdPersonCam"):
            eas.destroy_actor(a)
    moon = spawn(unreal.DirectionalLight, (0, 0, 2500), (0, -38, 125), "Moon", ["moon"], folder="Lighting")
    mc = moon.get_component_by_class(unreal.DirectionalLightComponent)
    mc.set_mobility(unreal.ComponentMobility.MOVABLE)
    mc.set_editor_property("intensity", 0.0)
    mc.set_editor_property("light_color", unreal.Color(165, 185, 255, 255))
    mc.set_editor_property("atmosphere_sun_light", True)
    mc.set_editor_property("atmosphere_sun_light_index", 1)
    mc.set_editor_property("light_source_angle", 0.55)
    tp = spawn(unreal.CameraActor, (0, 0, 0), label="ThirdPersonCam", tags=["tpcam"])
    tpc = tp.get_component_by_class(unreal.CameraComponent)
    tpc.set_editor_property("constrain_aspect_ratio", False)
    tpc.set_editor_property("field_of_view", 82.0)
    night_cams = [tpc]
    fp = eal.load_asset("/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter")
    for h in sds.k2_gather_subobject_data_for_blueprint(fp):
        o = SDL.get_object(SDL.get_data(h))
        if isinstance(o, unreal.CameraComponent):
            night_cams.append(o)
    for cam in night_cams:
        pp = cam.get_editor_property("post_process_settings")
        for k, v in (("auto_exposure_min_brightness", -2.5), ("auto_exposure_max_brightness", -1.0), ("auto_exposure_bias", 0.3),
                     ("white_temp", 7800.0), ("vignette_intensity", 0.55), ("film_grain_intensity", 0.18)):
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        cam.set_editor_property("post_process_settings", pp)
        cam.set_editor_property("post_process_blend_weight", 0.0)
    eal.save_asset("/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter", only_if_is_dirty=False)
    bp = eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_GameDirector")
    cdo = unreal.get_default_object(bp)
    with open(os.path.join(ROOT, "ue_export", "grassgrid.json")) as f:
        grid = json.loads(f.read())
    cdo.set_editor_property("GrassGrid", [bool(v) for v in grid])
    cdo.set_editor_property("Steps", [eal.load_asset(AUDIO + "/S_step_hard_%d" % i) for i in range(8)])
    cdo.set_editor_property("StepsGrass", [eal.load_asset(AUDIO + "/S_step_grass_%d" % i) for i in range(8)])
    cdo.set_editor_property("StepsWater", [eal.load_asset(AUDIO + "/S_step_water_%d" % i) for i in range(8)])
    cdo.set_editor_property("Birds", [eal.load_asset(AUDIO + "/S_bird_%d" % i) for i in range(10)])
    cdo.set_editor_property("Owls", [eal.load_asset(AUDIO + "/S_owl_%d" % i) for i in range(2)])
    with open(os.path.join(ROOT, "ue_export", "puddlegrid.json")) as f:
        cdo.set_editor_property("PuddleGrid", [bool(v) for v in json.loads(f.read())])
    tick = cdo.get_editor_property("primary_actor_tick")
    tick.set_editor_property("tick_even_when_paused", True)
    cdo.set_editor_property("primary_actor_tick", tick)
    eal.save_asset("/Game/Reclaimed/Blueprints/BP_GameDirector", only_if_is_dirty=False)
    les.save_current_level()
    log("extras ok", sum(grid))


# loot groups: 0 home, 1 kitchen, 2 work / shops, 3 industry / transport
LOOT_GROUP = {"cabinet": 0, "drawers": 0, "night": 0, "side": 0, "bookshelf": 0, "case": 0, "bench": 0,
              "stove": 1, "micro": 1, "desk": 2, "shelves": 2, "pshelves": 2,
              "container": 3, "boxcar": 3, "crate": 3, "kiosk": 3, "train": 3}
ITEM_NAMES = ["Canned food", "Water bottle", "Dirty water", "Cloth", "Scrap metal", "Batteries", "Bandage", "Water filter", "Metal pipe", "Base kit"]


def step_survival():
    """Searchable furniture (one invisible box per loot marker, hit by the director's look trace), the base
    bedroll + stash crate (hidden until the player sets up a base) and the inventory defaults."""
    if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith(MAP):
        les.load_level(MAP)
    for a in eas.get_all_level_actors():
        if "g:survival" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    loot = [l for l in MAN["markers"].get("loot", []) if l["kind"] in LOOT_GROUP]
    a = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0))
    a.tags = ["reclaimed", "g:survival", "lootspots"]
    a.set_folder_path("Gameplay")
    a.set_actor_label("LootSpots")
    ism = add_component(a, unreal.InstancedStaticMeshComponent, "Spots")
    ism.set_static_mesh(eal.load_asset("/Engine/BasicShapes/Cube"))
    ism.set_mobility(unreal.ComponentMobility.STATIC)
    ism.set_collision_profile_name("UI")  # query only: blocks the Visibility trace, never the player
    ism.set_editor_property("visible", False)
    ism.set_editor_property("hidden_in_game", True)
    ism.set_cast_shadow(False)
    ism.component_tags = ["loot"]
    xs = []
    for l in loot:
        t = unreal.Transform()
        t.translation = unreal.Vector(*l["loc"])
        t.scale3d = unreal.Vector(1.1, 1.1, 1.1)
        xs.append(t)
    ism.add_instances(xs, False, True)
    # base: a bedroll (the old bed frame) and a stash crate, moved to the player when a base is set up
    for label, mesh, tag in (("BaseBed", "f_bed", "basebed"), ("BaseCrate", "crate", "basecrate")):
        b = spawn(unreal.StaticMeshActor, (0, 0, -10000), label=label, tags=[tag], folder="Gameplay")
        b.tags = ["reclaimed", "g:survival", tag]
        c = b.static_mesh_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_static_mesh(eal.load_asset("/Game/Reclaimed/Meshes/Props/" + mesh))
        b.set_actor_hidden_in_game(True)
    bp = eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_GameDirector")
    cdo = unreal.get_default_object(bp)
    cdo.set_editor_property("LootKind", [LOOT_GROUP[l["kind"]] for l in loot])
    cdo.set_editor_property("LootSearched", [False] * len(loot))
    cdo.set_editor_property("Items", [1, 1, 0, 1, 0, 1, 0, 0, 0, 0])  # start with a little food, water, cloth and batteries
    cdo.set_editor_property("ItemNames", ITEM_NAMES)
    eal.save_asset("/Game/Reclaimed/Blueprints/BP_GameDirector", only_if_is_dirty=False)
    les.save_current_level()
    log("survival", len(loot), "loot spots")


def step_animals():
    """Rats at rubbish piles across the explorable city (BP_Rat), each pile 15 m+ from the next."""
    import random
    # the street-rat scan rendered pale white through the shared weathered prop shader: give it a plain fur material
    # of its own (built on the Entry map like all material work, see README)
    les.load_level("/Engine/Maps/Entry")
    mel = unreal.MaterialEditingLibrary
    mat_path = "/Game/Reclaimed/Materials/M_Rat"
    if eal.does_asset_exist(mat_path):
        eal.delete_asset(mat_path)
    mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Rat", "/Game/Reclaimed/Materials", unreal.Material, unreal.MaterialFactoryNew())
    tex = lambda n: eal.load_asset("/Game/Reclaimed/Textures/T_street_rat_street_rat_" + n)  # noqa: E731
    bc = mel.create_material_expression(mi, unreal.MaterialExpressionTextureSample, -500, 0)
    bc.texture = tex("diff")
    nm = mel.create_material_expression(mi, unreal.MaterialExpressionTextureSample, -500, 300)
    nm.texture = tex("nor_gl")
    nm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    arm = mel.create_material_expression(mi, unreal.MaterialExpressionTextureSample, -500, 600)
    arm.texture = tex("rough")
    arm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
    spec = mel.create_material_expression(mi, unreal.MaterialExpressionConstant, -200, 800)
    spec.r = 0.0  # fur has no real sheen; any specular on this dark albedo mirrors the sky and turns it white
    rough1 = mel.create_material_expression(mi, unreal.MaterialExpressionConstant, -200, 700)
    rough1.r = 1.0
    mel.connect_material_property(bc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(nm, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(rough1, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(arm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mi)
    eal.save_loaded_asset(mi)
    les.load_level(MAP)
    for a in eas.get_all_level_actors():
        if "g:animals" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    rat_bp = eal.load_asset("/Game/Reclaimed/Blueprints/BP_Rat")
    sds_l = sds.k2_gather_subobject_data_for_blueprint(rat_bp)
    for h in sds_l:
        o = SDL.get_object(SDL.get_data(h))
        if isinstance(o, unreal.StaticMeshComponent):
            o.set_editor_property("relative_rotation", unreal.Rotator(0, 0, -90))  # the scan runs along +Y
            o.set_editor_property("relative_scale3d", unreal.Vector(2.4, 2.4, 2.4))  # scan is 15 cm nose-to-tail; a rat is ~36
            o.set_material(0, mi)
    unreal.BlueprintEditorLibrary.compile_blueprint(rat_bp)
    cdo = unreal.get_default_object(eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_Rat"))
    cdo.set_editor_property("Squeaks", [eal.load_asset(AUDIO + "/S_rat_%d" % i) for i in range(4)])
    eal.save_asset("/Game/Reclaimed/Blueprints/BP_Rat", only_if_is_dirty=False)
    with open(os.path.join(ROOT, "ue_export", "instances", "trashbag.json")) as f:
        tb = json.load(f)
    d, st = tb["data"], tb["stride"]
    spots = [(d[i * st], d[i * st + 1], d[i * st + 2]) for i in range(tb["n"])]
    b = MAN["markers"]["bounds"]
    rng = random.Random(7)
    rng.shuffle(spots)
    chosen = []
    for x, y, z in spots:
        if not (b["x0"] * 100 < x < b["x1"] * 100 and b["z0"] * 100 < y < b["z1"] * 100) or z > 50:
            continue
        if any((x - cx) ** 2 + (y - cy) ** 2 < 1500 ** 2 for cx, cy, _ in chosen):
            continue
        chosen.append((x, y, z))
        if len(chosen) >= 70:
            break
    cls = eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_Rat")
    n = 0
    for x, y, z in chosen:
        for k in range(rng.choice([1, 1, 2])):
            a = eas.spawn_actor_from_class(cls, unreal.Vector(x + rng.uniform(-80, 80), y + rng.uniform(-80, 80), z + 2), unreal.Rotator(0, 0, rng.uniform(0, 360)))
            a.tags = ["reclaimed", "g:animals", "rat"]
            a.set_folder_path("Gameplay/Rats")
            n += 1
    les.save_current_level()
    log("rats", n, "at", len(chosen), "piles")


args = sys.argv[1:] or ["all"]
if args[0] in ("all", "audio"):
    step_audio()
if args[0] in ("all", "place"):
    step_place()
if args[0] in ("all", "extras"):
    step_extras()
if args[0] in ("all", "survival"):
    step_survival()
if args[0] in ("all", "animals"):
    step_animals()
