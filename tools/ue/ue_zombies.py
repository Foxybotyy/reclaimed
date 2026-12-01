"""Zombies in Unreal. Each stage runs inside the editor:
  import   FBX (mesh, skeleton, clips) and textures; asset folder /Game/Reclaimed/Zombies/<id>
  direct   each zombie's material; mats  three LODs (run before direct, it resets the slot); anims  re-imports the clips
           after a mesh re-import; tidy  deletes the unused first materials
  audio    S_zombie_* sounds from ue_export/audio
  dogs     writes the dog's former constants to BP_FeralDog's new variables. Run right after tools/ue/bp/dog.py.
  bps      BP_Zombie_<id> children of BP_FeralDog, so the director's guns and melee (tag "dog", cast to BP_FeralDog) work on them
  spawn    places hordes round the city, tagged "dog" and "zombie"
usage: python tools/ue/uerun.py <absolute path to this file> import|audio|dogs|bps|spawn"""
import json
import os
import random
import sys

import unreal

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
DST = "/Game/Reclaimed/Zombies"
PARENT = "/Game/Reclaimed/Blueprints/BP_FeralDog"
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
AT = unreal.AssetToolsHelpers.get_asset_tools()
L = unreal.MaterialEditingLibrary
CLIPS = ["Idle", "Shamble", "Lurch", "Grab", "Grab", "Stagger", "Collapse", "Groan", "Menace", "Grab", "FinA", "FinB", "FinC"]  # BP_FeralDog's animation slots
# id: chase speed (cm/s), shamble speed, reach, bite damage, hit points, relative share of the horde. The two child zombies
# were removed from the game on request (2026-11-08); their rig settings are gone from zombie_rig_blender.py too.
TUNE = {
    "zombie_evacuee": dict(chase=175.0, walk=55.0, reach=165.0, bite=0.05, hp=1.5, share=4),
    "zombie_vest": dict(chase=160.0, walk=45.0, reach=165.0, bite=0.05, hp=1.3, share=4),
}


def tex(mid, name, normal):
    path = "%s/%s/T_%s_%s" % (DST, mid, mid, name)
    t = unreal.AssetImportTask()
    t.filename = os.path.join(ROOT, "ue_export", "zombies", mid, name + ".png")
    t.destination_path = "%s/%s" % (DST, mid)
    t.destination_name = "T_%s_%s" % (mid, name)
    t.automated = True
    t.replace_existing = True
    t.save = True
    AT.import_asset_tasks([t])
    a = eal.load_asset(path)
    a.set_editor_property("max_texture_size", 4096)  # 2K looked soft up close
    if normal:
        a.set_editor_property("srgb", False)
        a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    eal.save_asset(path, only_if_is_dirty=False)
    return a


def master():
    path = DST + "/M_Zombie"
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    m = AT.create_asset("M_Zombie", DST, unreal.Material, unreal.MaterialFactoryNew())
    c = L.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 0)
    c.set_editor_property("parameter_name", "BaseColor")
    n = L.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 300)
    n.set_editor_property("parameter_name", "Normal")
    n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    r = L.create_material_expression(m, unreal.MaterialExpressionConstant, -200, 150)
    r.set_editor_property("r", 0.85)
    s = L.create_material_expression(m, unreal.MaterialExpressionConstant, -200, 220)
    s.set_editor_property("r", 0.2)
    L.connect_material_property(c, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    L.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(s, "", unreal.MaterialProperty.MP_SPECULAR)
    m.set_editor_property("two_sided", True)  # torn cloth is open shells
    m.set_editor_property("used_with_skeletal_mesh", True)
    L.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    return m


def slot(sk, mi):
    new = unreal.SkeletalMaterial()
    new.set_editor_property("material_interface", mi)
    new.set_editor_property("material_slot_name", sk.get_editor_property("materials")[0].get_editor_property("material_slot_name"))
    sk.set_editor_property("materials", [new])


def direct():
    """one plain material per zombie with its textures wired in. A material instance of M_Zombie held the right parameters but kept
    rendering the default checker."""
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    for mid in TUNE:
        folder = "%s/%s" % (DST, mid)
        name = "M_" + mid
        path = "%s/%s" % (folder, name)
        m = eal.load_asset(path) if eal.does_asset_exist(path) else AT.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
        L.delete_all_material_expressions(m)
        c = L.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
        c.set_editor_property("texture", eal.load_asset("%s/T_%s_basecolor" % (folder, mid)))
        n = L.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 300)
        n.set_editor_property("texture", eal.load_asset("%s/T_%s_normal" % (folder, mid)))
        n.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        r = L.create_material_expression(m, unreal.MaterialExpressionConstant, -200, 150)
        r.set_editor_property("r", 0.85)
        sp = L.create_material_expression(m, unreal.MaterialExpressionConstant, -200, 220)
        sp.set_editor_property("r", 0.2)
        L.connect_material_property(c, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
        L.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("used_with_skeletal_mesh", True)
        L.recompile_material(m)
        eal.save_asset(path, only_if_is_dirty=False)
        sk = [d for d in ar.get_assets_by_path(folder, recursive=False) if str(d.asset_class_path.asset_name) == "SkeletalMesh"][0].get_asset()
        slot(sk, m)
        eal.save_asset(sk.get_path_name().split(".")[0], only_if_is_dirty=False)
    n_ = 0
    for a in eas.get_all_level_actors():
        if "zombie" in [str(t) for t in a.tags]:
            cm = a.get_component_by_class(unreal.SkeletalMeshComponent)
            mid = a.get_class().get_name().replace("BP_Z_", "").replace("_C", "")
            sk_ = [d for d in ar.get_assets_by_path("%s/%s" % (DST, mid), recursive=False) if str(d.asset_class_path.asset_name) == "SkeletalMesh"][0].get_asset()
            if cm.get_skinned_asset() != sk_:
                cm.set_skeletal_mesh_asset(sk_)  # after a fresh re-import the old mesh is gone
            cm.set_material(0, eal.load_asset("%s/%s/M_%s" % (DST, mid, mid)))
            n_ += 1
    print("materials on", n_, les.save_current_level())


def anims():
    """re-imports the clips onto each zombie's existing skeleton (a mesh re-import leaves them as they were)"""
    for mid in TUNE:
        folder = "%s/%s" % (DST, mid)
        t = unreal.AssetImportTask()
        t.filename = os.path.join(ROOT, "ue_export", "zombies", mid, "SK_%s.fbx" % mid)
        t.destination_path = folder
        t.automated = True
        t.replace_existing = True
        t.save = True
        o = unreal.FbxImportUI()
        o.set_editor_property("import_mesh", False)
        o.set_editor_property("import_as_skeletal", True)
        o.set_editor_property("import_animations", True)
        o.set_editor_property("import_materials", False)
        o.set_editor_property("import_textures", False)
        o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
        o.set_editor_property("skeleton", eal.load_asset("%s/SK_%s_Skeleton" % (folder, mid)))
        t.options = o
        AT.import_asset_tasks([t])
        print(mid, "clips", len(t.imported_object_paths), flush=True)


def tidy():
    """the first material setup (M_Zombie and its instances) is unused since each zombie got its own material"""
    for p in ["%s/%s/MI_%s" % (DST, m, m) for m in TUNE] + [DST + "/M_Zombie"]:
        if eal.does_asset_exist(p):
            print("delete", p, eal.delete_asset(p))


def fix_mi():
    for mid in TUNE:
        mi_ = eal.load_asset("%s/%s/MI_%s" % (DST, mid, mid))
        L.update_material_instance(mi_)
        eal.save_asset("%s/%s/MI_%s" % (DST, mid, mid), only_if_is_dirty=False)
    print("instances updated")


def mats():
    """material slot and three LODs for the horde"""
    es = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    for mid in TUNE:
        folder = "%s/%s" % (DST, mid)
        sk = [d for d in ar.get_assets_by_path(folder, recursive=False) if str(d.asset_class_path.asset_name) == "SkeletalMesh"][0].get_asset()
        mi = eal.load_asset("%s/MI_%s" % (folder, mid))
        slot(sk, mi)
        eal.save_asset(sk.get_path_name().split(".")[0], only_if_is_dirty=False)  # saved first: LOD generation is the risky step
        ok = es.regenerate_lod(sk, 3, False, False)
        slot(sk, mi)
        eal.save_asset(sk.get_path_name().split(".")[0], only_if_is_dirty=False)
        print(mid, [s.get_editor_property("material_interface").get_name() for s in sk.get_editor_property("materials")], "lods", es.get_lod_count(sk), ok, flush=True)


def import_all():
    if not eal.does_directory_exist(DST):
        eal.make_directory(DST)
    base = master()
    for mid in TUNE:
        folder = "%s/%s" % (DST, mid)
        # a re-import over an existing mesh brings no clips, so the mesh, skeleton and clips are replaced from scratch
        ar_ = unreal.AssetRegistryHelpers.get_asset_registry()
        for d in ar_.get_assets_by_path(folder, recursive=False):
            if str(d.asset_class_path.asset_name) in ("SkeletalMesh", "Skeleton", "AnimSequence", "PhysicsAsset"):
                eal.delete_asset(str(d.package_name))
        t = unreal.AssetImportTask()
        t.filename = os.path.join(ROOT, "ue_export", "zombies", mid, "SK_%s.fbx" % mid)
        t.destination_path = folder
        t.automated = True
        t.replace_existing = True
        t.save = True
        o = unreal.FbxImportUI()
        o.set_editor_property("import_as_skeletal", True)
        o.set_editor_property("import_mesh", True)
        o.set_editor_property("import_animations", True)
        o.set_editor_property("import_materials", False)
        o.set_editor_property("import_textures", False)
        o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        t.options = o
        AT.import_asset_tasks([t])
        print(mid, "imported", [str(x) for x in t.imported_object_paths][:14], flush=True)
        c = tex(mid, "basecolor", False)
        n = tex(mid, "normal", True)
        mi_path = "%s/MI_%s" % (folder, mid)
        mi = eal.load_asset(mi_path) if eal.does_asset_exist(mi_path) else AT.create_asset("MI_" + mid, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        L.set_material_instance_parent(mi, base)  # placeholder; "direct" gives each zombie its real material
        L.set_material_instance_texture_parameter_value(mi, "BaseColor", c)
        L.set_material_instance_texture_parameter_value(mi, "Normal", n)
        L.update_material_instance(mi)  # without this the instance keeps rendering the default checker
        eal.save_asset(mi_path, only_if_is_dirty=False)
        ar = unreal.AssetRegistryHelpers.get_asset_registry()
        names = {str(d.asset_name): str(d.asset_class_path.asset_name) for d in ar.get_assets_by_path(folder, recursive=False)}
        print(mid, names, flush=True)
        sk_name = [k for k, v in names.items() if v == "SkeletalMesh"][0]
        sk = eal.load_asset("%s/%s" % (folder, sk_name))
        slot(sk, mi)
        eal.save_asset("%s/%s" % (folder, sk_name), only_if_is_dirty=False)
        b = sk.get_bounds()
        print(mid, "mesh", sk_name, "height cm", round(b.box_extent.z * 2, 1), "origin z", round(b.origin.z, 1), flush=True)


def audio():
    names = ["zombie_hit_%d" % i for i in range(4)] + ["zombie_groan_0", "zombie_groan_1"]
    for n in names:
        t = unreal.AssetImportTask()
        t.filename = os.path.join(ROOT, "ue_export", "audio", n + ".wav")
        t.destination_path = "/Game/Reclaimed/Audio"
        t.destination_name = "S_" + n
        t.automated = True
        t.replace_existing = True
        t.save = True
        AT.import_asset_tasks([t])
        s = eal.load_asset("/Game/Reclaimed/Audio/S_" + n)
        att = unreal.load_object(None, "/Game/Reclaimed/Audio/ATT_World.ATT_World")
        if att:
            s.set_editor_property("attenuation_settings", att)
        sm = unreal.load_object(None, "/Game/Reclaimed/Audio/SM_Master.SM_Master")
        if sm:
            s.set_editor_property("sound_mix_modifier", None) if False else None
        eal.save_asset("/Game/Reclaimed/Audio/S_" + n, only_if_is_dirty=False)
    print("audio ok", len(names))


DOG = dict(AggroR=2000.0, GiveUpR=4500.0, ChaseSpd=600.0, TrotSpd=310.0, WalkSpd=120.0, ReachR=190.0, BiteAmt=0.05, BiteR=240.0, AtkTime=1.1, AtkLock=0.45,
           BiteHi=0.75, BiteLo=0.3, RingR=150.0, ClipRun=445.0, ClipWalk=93.0, PushDist=70.0, GroundZ=0.0, MaxHP=1.0, CrowdSpd=220.0, RunAbove=200.0, RespawnT=0.0, GroanEvery=0.0)


def set_defaults(path, values):
    bp = eal.load_asset(path)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    cdo = unreal.get_default_object(eal.load_blueprint_class(path))
    for k, v in values.items():
        cdo.set_editor_property(k, v)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_asset(path, only_if_is_dirty=False)


def dogs():
    set_defaults(PARENT, DOG)
    print("dog values set")


def clip_paths(mid):
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    return {str(d.asset_name): "%s/%s/%s" % (DST, mid, d.asset_name) for d in ar.get_assets_by_path("%s/%s" % (DST, mid), recursive=False)
            if str(d.asset_class_path.asset_name) == "AnimSequence"}


def bps():
    parent = eal.load_blueprint_class(PARENT)
    groans = [eal.load_asset("/Game/Reclaimed/Audio/S_zombie_hit_%d" % i) for i in range(4)] + [eal.load_asset("/Game/Reclaimed/Audio/S_zombie_groan_%d" % i) for i in range(2)]
    for mid, tn in TUNE.items():
        name = "BP_Z_" + mid
        path = "%s/%s" % (DST, name)
        if not eal.does_asset_exist(path):
            f = unreal.BlueprintFactory()
            f.set_editor_property("parent_class", parent)
            AT.create_asset(name, DST, unreal.Blueprint, f)
        have = clip_paths(mid)
        anims = []
        for c in CLIPS:
            m = [p for n, p in have.items() if n.lower().endswith(c.lower())]
            if not m:
                raise RuntimeError("%s has no clip %s: %s" % (mid, c, list(have)))
            anims.append(eal.load_asset(m[0]))
        with open(os.path.join(ROOT, "ue_export", "zombies", mid, "meta.json")) as f:
            meta = json.load(f)
        set_defaults(path, dict(DOG, AggroR=1500.0, GiveUpR=3500.0, ChaseSpd=tn["chase"], TrotSpd=tn["walk"] * 1.3, WalkSpd=tn["walk"], ReachR=tn["reach"], BiteAmt=tn["bite"],
                                BiteR=tn["reach"] + 40.0, AtkTime=1.75, AtkLock=0.65, BiteHi=1.2, BiteLo=0.9, RingR=tn["reach"] * 0.75, ClipRun=meta["Lurch"], ClipWalk=meta["Shamble"],
                                PushDist=22.0, GroundZ=65.0 if meta["height"] > 1.4 else 40.0, MaxHP=tn["hp"], CrowdSpd=tn["walk"] * 1.5, RunAbove=tn["walk"] * 1.4, RespawnT=240.0, GroanEvery=9.0,
                                Anims=anims, Barks=groans))
        print(name, "ready", flush=True)


def remove(mids):
    """deletes placed zombies of these kinds from the level and their assets"""
    n = 0
    for a in eas.get_all_level_actors():
        if any(a.get_class().get_name() == "BP_Z_%s_C" % m for m in mids):
            eas.destroy_actor(a)
            n += 1
    print("removed actors", n, "level saved", les.save_current_level())
    for m in mids:
        for p in ("%s/BP_Z_%s" % (DST, m), "%s/%s" % (DST, m)):
            ok = eal.delete_directory(p) if not p.split("/")[-1].startswith("BP_") else eal.delete_asset(p)
            print("deleted", p, ok)


def spawn():
    with open(os.path.join(ROOT, "ue_export", "manifest.json")) as f:
        man = json.load(f)
    for a in eas.get_all_level_actors():
        if "zombie" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    with open(os.path.join(ROOT, "ue_export", "instances", "trashbag.json")) as f:
        tb = json.load(f)
    d, st = tb["data"], tb["stride"]
    spots = [(d[i * st], d[i * st + 1], d[i * st + 2]) for i in range(tb["n"])]
    b = man["markers"]["bounds"]
    spawn_xy = man["markers"]["spawn"]["loc"][:2]
    dogs_at = [a.get_actor_location() for a in eas.get_all_level_actors() if "dog" in [str(t) for t in a.tags]]
    rng = random.Random(23)
    rng.shuffle(spots)
    groups = []
    for x, y, z in spots:
        if z > 50 or (x - spawn_xy[0]) ** 2 + (y - spawn_xy[1]) ** 2 < 4500 ** 2:
            continue
        if any((x - cx) ** 2 + (y - cy) ** 2 < 3500 ** 2 for cx, cy, _ in groups):
            continue
        if any((x - p.x) ** 2 + (y - p.y) ** 2 < 2000 ** 2 for p in dogs_at):
            continue
        groups.append((x, y, z))
        if len(groups) >= 18:
            break
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    def clear(x, y, z):
        """open ground: a downward trace from above meets the floor near z and does not start inside a collider"""
        h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, z + 110), unreal.Vector(x, y, z - 150), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        if not h:
            return None
        t = h.to_tuple()
        return None if t[1] else t[4].z  # t[1] is initial overlap, t[4] the impact location

    bag = [m for m, t in TUNE.items() for _ in range(t["share"])]
    n = 0
    skipped = 0
    counts = {}
    for i, (x, y, z) in enumerate(groups):
        for k in range(rng.choice([2, 3, 3, 4, 5])):
            mid = rng.choice(bag)
            sx, sy = x + rng.uniform(-300, 300), y + rng.uniform(-300, 300)
            floor = clear(sx, sy, z)
            if floor is None:
                skipped += 1
                continue
            counts[mid] = counts.get(mid, 0) + 1
            gz = 65.0
            cls = eal.load_blueprint_class("%s/BP_Z_%s" % (DST, mid))
            a = eas.spawn_actor_from_class(cls, unreal.Vector(sx, sy, floor + gz), unreal.Rotator(0, 0, rng.uniform(0, 360)))
            a.tags = ["reclaimed", "g:zombies", "dog", "zombie"]
            a.set_folder_path("Gameplay/Zombies")
            a.set_actor_label("Zombie_%d_%d" % (i, k))
            s = rng.uniform(0.95, 1.05)
            a.set_actor_scale3d(unreal.Vector(s, s, s))
            m = a.get_component_by_class(unreal.SkeletalMeshComponent)
            ar = unreal.AssetRegistryHelpers.get_asset_registry()
            sk = [dd for dd in ar.get_assets_by_path("%s/%s" % (DST, mid), recursive=False) if str(dd.asset_class_path.asset_name) == "SkeletalMesh"][0]
            m.set_skeletal_mesh_asset(sk.get_asset())
            m.set_material(0, eal.load_asset("%s/%s/M_%s" % (DST, mid, mid)))
            m.set_relative_location_and_rotation(unreal.Vector(0, 0, -gz), unreal.Rotator(0, 0, -90), False, True)
            m.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
            n += 1
    les.save_current_level()
    print("zombies", n, "groups", len(groups), counts, "skipped", skipped)


{"anims": anims, "tidy": tidy, "remove_kids": lambda: remove(["zombie_girl", "zombie_boy"]), "import": import_all, "mats": mats, "direct": direct, "fixmi": fix_mi, "audio": audio, "dogs": dogs, "bps": bps, "spawn": spawn}[sys.argv[1]]()
