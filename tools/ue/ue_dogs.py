"""Feral dogs (Animal Variety Pack wolf): creates BP_FeralDog (wolf skeletal mesh turned to face +X, its animation and
sound lists on the class defaults) and, with `spawn`, places packs of 2-4 across the city, away from the player start.
The behaviour graph is tools/ue/bp/dog.py.
usage: python tools/ue/uerun.py tools/ue/ue_dogs.py [create|spawn]"""
import json
import os
import random
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
BPP = "/Game/Reclaimed/Blueprints/BP_FeralDog"
W = "/Game/AnimalVarietyPack/Wolf/"
AUDIO = "/Game/Reclaimed/Audio"
# order matters: dog.py indexes this list (0 idle, 1 walk, 2 run, 3 run bite, 4 jump bite, 5 hit, 6 death, 7 howl,
# 8 aggressive idle, 9 bite)
ANIMS = ["IdleBreathe", "Walk", "Run", "RunBite", "JumpBite", "GetHitFront", "Death", "Howl", "IdleAggressive", "Bite"]
# the dark coat has glowing red eyes (emissive texture): too fantastical for street dogs, so grey and pale only
FURS = [("M_Wolf", "M_WolfFur"), ("M_WolfArctic", "M_WolfFurArctic")]


def create():
    if not eal.does_asset_exist(BPP):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.Actor)
        unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_FeralDog", "/Game/Reclaimed/Blueprints", unreal.Blueprint, f)
    bp = eal.load_asset(BPP)
    handles = sds.k2_gather_subobject_data_for_blueprint(bp)
    mesh = None
    for h in handles:
        o = SDL.get_object(SDL.get_data(h))
        if isinstance(o, unreal.SkeletalMeshComponent):
            mesh = o
    if mesh is None:
        p = unreal.AddNewSubobjectParams()
        p.set_editor_property("parent_handle", handles[0])
        p.set_editor_property("new_class", unreal.SkeletalMeshComponent)
        p.set_editor_property("blueprint_context", bp)
        h, reason = sds.add_new_subobject(p)
        sds.rename_subobject(h, unreal.Text("Body"))
        mesh = SDL.get_object(SDL.get_data(h))
    mesh.set_editor_property("skeletal_mesh_asset", eal.load_asset(W + "Meshes/SK_Wolf"))
    mesh.set_editor_property("relative_rotation", unreal.Rotator(0, 0, -90))  # the wolf faces +Y
    mesh.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    mesh.set_collision_profile_name("NoCollision")
    mesh.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_asset(BPP, only_if_is_dirty=False)
    print("BP_FeralDog ready")


def defaults():
    cls = eal.load_blueprint_class(BPP)
    cdo = unreal.get_default_object(cls)
    cdo.set_editor_property("Anims", [eal.load_asset(W + "Animations/ANIM_Wolf_" + n) for n in ANIMS])
    cdo.set_editor_property("Barks", [eal.load_asset(AUDIO + "/S_dog_attack_%d" % i) for i in range(4)]
                            + [eal.load_asset(AUDIO + "/S_dog_bark"), eal.load_asset(AUDIO + "/S_dog_growl")])
    eal.save_asset(BPP, only_if_is_dirty=False)
    print("defaults set")


def spawn():
    with open(os.path.join(ROOT, "ue_export", "manifest.json")) as f:
        man = json.load(f)
    for a in eas.get_all_level_actors():
        if "dog" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    with open(os.path.join(ROOT, "ue_export", "instances", "trashbag.json")) as f:
        tb = json.load(f)
    d, st = tb["data"], tb["stride"]
    spots = [(d[i * st], d[i * st + 1], d[i * st + 2]) for i in range(tb["n"])]
    b = man["markers"]["bounds"]
    spawn_xy = man["markers"]["spawn"]["loc"][:2]  # UE cm, like the trash bag spots
    rng = random.Random(11)
    rng.shuffle(spots)
    dens = []
    for x, y, z in spots:
        if not (b["x0"] * 100 < x < b["x1"] * 100 and b["z0"] * 100 < y < b["z1"] * 100) or z > 50:
            continue
        if (x - spawn_xy[0]) ** 2 + (y - spawn_xy[1]) ** 2 < 6000 ** 2:
            continue
        if any((x - cx) ** 2 + (y - cy) ** 2 < 5000 ** 2 for cx, cy, _ in dens):
            continue
        dens.append((x, y, z))
        if len(dens) >= 9:
            break
    cls = eal.load_blueprint_class(BPP)
    n = 0
    for i, (x, y, z) in enumerate(dens):
        body, fur = FURS[rng.randrange(len(FURS)) if rng.random() < 0.5 else 0]
        for k in range(rng.choice([2, 3, 3, 4])):
            a = eas.spawn_actor_from_class(cls, unreal.Vector(x + rng.uniform(-250, 250), y + rng.uniform(-250, 250), z + 5), unreal.Rotator(0, 0, rng.uniform(0, 360)))
            a.tags = ["reclaimed", "g:animals", "dog"]
            a.set_folder_path("Gameplay/Dogs")
            a.set_actor_label("FeralDog_%d_%d" % (i, k))
            s = rng.uniform(0.82, 1.0)  # feral dogs: a bit smaller than a wolf
            a.set_actor_scale3d(unreal.Vector(s, s, s))
            m = a.get_component_by_class(unreal.SkeletalMeshComponent)
            m.set_material(0, eal.load_asset(W + "Materials/" + body))
            m.set_material(1, eal.load_asset(W + "Materials/" + fur))
            n += 1
    les.save_current_level()
    print("dogs", n, "in", len(dens), "packs")


cmd = sys.argv[1] if len(sys.argv) > 1 else "create"
{"create": create, "defaults": defaults, "spawn": spawn}[cmd]()
