"""Builds the decay layer from ue_export/abandon/abandon.json (tools/ue/abandon.py): instances and slabs tagged g:abandon,
decals, fallen / tilted furniture (transforms of the existing instances, restored and redone on re-runs), and heavier
damp and grime on the interior materials. Run ue_build_level.py colliders as well.
usage: python tools/ue/uerun.py tools/ue/ue_abandon.py"""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)
HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.join(HERE, "..", "..", "ue_export")
MAN = json.load(open(os.path.join(EXP, "manifest.json"), encoding="utf-8"))
A = json.load(open(os.path.join(EXP, "abandon", "abandon.json")))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
mel = unreal.MaterialEditingLibrary
TAG = "g:abandon"
INSTANCES = "/Game/Reclaimed/Materials/Instances/"
MODES = {"oil": 0.0, "moss": 1.0, "puddle": 2.0, "damp": 3.0}
# the interior finishes: walls with damp and mould, floors with dirt ground in
WALLS = ["M014", "M015", "M016", "M018", "M019", "M022"]
FLOORS = ["M017", "M021", "M023", "M024", "M025", "M026", "M027"]

les.save_current_level()
les.load_level("/Engine/Maps/Entry")
g = U.Graph(U.MAT + "/M_DecayDecal", blend=unreal.BlendMode.BLEND_TRANSLUCENT)
g.m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
c = g.custom(U.hlsl("decal"), [("WP", g.node(unreal.MaterialExpressionWorldPosition), ""), ("UV", g.uv(0), ""), ("Mode", g.scalar("Mode", 0.0), ""), ("Seed", g.scalar("Seed", 0.0), "")],
             U.F3, [("Alpha", U.F1), ("Rough", U.F1)])
g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
g.out(c, "Alpha", unreal.MaterialProperty.MP_OPACITY)
g.out(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
g.finish()
at = unreal.AssetToolsHelpers.get_asset_tools()
DMI = {}
for name, mode in MODES.items():
    p = INSTANCES + "MI_Decay_" + name
    mi = eal.load_asset(p) if eal.does_asset_exist(p) else at.create_asset("MI_Decay_" + name, INSTANCES.rstrip("/"), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, eal.load_asset(U.MAT + "/M_DecayDecal"))
    mel.set_material_instance_scalar_parameter_value(mi, "Mode", mode)
    mel.set_material_instance_scalar_parameter_value(mi, "Seed", mode * 13.7)
    eal.save_loaded_asset(mi)
    DMI[name] = mi
for keys, vals in ((WALLS, {"Grime": 1.0, "Damp": 1.0, "Moss": 0.35, "MossHeight": 1.1}), (FLOORS, {"Grime": 1.0, "Dust": 1.0, "Moss": 0.3, "MossHeight": 0.6})):
    for k in keys:
        mi = eal.load_asset(INSTANCES + "MI_%s_pbr" % k)
        if mi:
            for n, v in vals.items():
                mel.set_material_instance_scalar_parameter_value(mi, n, v)
            if k in FLOORS:  # nobody has polished these for years
                mel.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(0.42, 0.4, 0.37, 1.0))
                mel.set_material_instance_scalar_parameter_value(mi, "RoughMul", 1.6)
            eal.save_loaded_asset(mi)
les.load_level("/Game/Reclaimed/Maps/City")

for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)


def add_component(actor, cls):
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams()
    params.set_editor_property("parent_handle", handles[0])
    params.set_editor_property("new_class", cls)
    handle, reason = sds.add_new_subobject(params)
    return SDL.get_object(SDL.get_data(handle))


def hism(label, mesh, cull=None, shadow=True):
    a = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0))
    a.tags = ["reclaimed", TAG]
    a.set_actor_label(label)
    a.set_folder_path("City/Abandon")
    a.root_component.set_mobility(unreal.ComponentMobility.STATIC)
    comp = add_component(a, unreal.HierarchicalInstancedStaticMeshComponent)
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    comp.set_static_mesh(mesh)
    comp.set_cast_shadow(shadow)
    comp.set_collision_profile_name("NoCollision")
    if cull:
        comp.set_cull_distances(cull[0], cull[1])
    return comp


def xform(r):
    x = unreal.Transform()
    x.translation = unreal.Vector(r[0], r[1], r[2])
    x.rotation = unreal.Quat(r[3], r[4], r[5], r[6])
    x.scale3d = unreal.Vector(r[7], r[8], r[9])
    return x


reg = unreal.AssetRegistryHelpers.get_asset_registry()


def clutter_mesh(mid):
    for a in reg.get_assets_by_path("/Game/Reclaimed/Clutter/" + mid, recursive=True):
        if str(a.asset_class_path.asset_name) == "StaticMesh":
            return a.get_asset()
    return None


total = 0
actors = eas.get_all_level_actors()
for key, rows in A["instances"].items():
    if key.startswith("c:"):
        mesh, shadow, cull, data = clutter_mesh(key[2:]), True, (9000, 12000), False
    else:
        tmpl = MAN["templates"][MAN["placements"][key]["template"]]
        mesh, shadow, data = eal.load_asset("/Game/Reclaimed/Meshes/Props/" + tmpl["mesh"]), bool(tmpl.get("shadow", True)), True
        ref = next((x for x in actors if ("p:" + key) in [str(t) for t in x.tags]), None)
        rc = ref.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent) if ref else None
        cull = (rc.get_editor_property("instance_start_cull_distance"), rc.get_editor_property("instance_end_cull_distance")) if rc else None
    if mesh is None:
        print("WARN no mesh", key)
        continue
    comp = hism("Abandon_" + key, mesh, cull, shadow)
    if data:
        comp.set_num_custom_data_floats(4)
    comp.add_instances([xform(r) for r in rows], False, True)
    if data:
        last = len(rows) - 1
        for i, r in enumerate(rows):
            for k in range(4):
                comp.set_custom_data_value(i, k, r[10 + k], i == last and k == 3)
    total += len(rows)
cube = eal.load_asset("/Engine/BasicShapes/Cube")
for mi, rows in A["cubes"].items():
    comp = hism("Abandon_slab_" + mi, cube, (9000, 12000))
    # a copy with the vertex-colour tint off: these cubes have no such data and would read their UVs as a green tint
    slab_mi = INSTANCES + "MI_Abandon_" + mi[3:]
    if eal.does_asset_exist(slab_mi):
        eal.delete_asset(slab_mi)
    eal.duplicate_asset(INSTANCES + mi, slab_mi)
    sm = eal.load_asset(slab_mi)
    mel.set_material_instance_scalar_parameter_value(sm, "UseVColor", 0.0)
    eal.save_loaded_asset(sm)
    comp.set_material(0, sm)
    comp.add_instances([xform(r) for r in rows], False, True)
    total += len(rows)
print("instances", total)

for d in A["decals"]:
    a = eas.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(*d["loc"]), unreal.Rotator(0, 0, d["yaw"]) if d["wall"] else unreal.Rotator(0, -90, 0))
    a.tags = ["reclaimed", TAG]
    a.set_folder_path("City/Abandon")
    if not d["wall"]:
        a.set_actor_rotation(unreal.Rotator(d["yaw"], -90, 0), False)
    dc = a.decal
    dc.set_decal_material(DMI[d["kind"]])
    dc.set_editor_property("decal_size", unreal.Vector(d["deep"], d["size"], d["size"]))
    dc.set_fade_screen_size(0.004)
print("decals", len(A["decals"]))

# furniture: city copies, then the north's
EDITS = A["edits"]
NORTH = json.load(open(os.path.join(EXP, "north", "north.json")))["instances"]
APPLIED = os.path.join(EXP, "abandon", "applied.json")
prev = json.load(open(APPLIED)) if os.path.exists(APPLIED) else {}
labels = {x.get_actor_label(): x for x in eas.get_all_level_actors()}
moved = 0
# put back what the last run moved, so a change in what falls leaves nothing tilted
for name, idxs in prev.items():
    src, key = name.split(":")
    actor = next((x for x in eas.get_all_level_actors() if ("p:" + key) in [str(t) for t in x.tags]), None) if src == "city" else labels.get("North_" + key)
    if not actor or not idxs:
        continue
    comp = actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    if src == "city":
        d = json.load(open(os.path.join(EXP, "instances", key + ".json"), encoding="utf-8"))["data"]
        rows = [d[i * 14:(i + 1) * 14] for i in idxs]
    else:
        rows = [NORTH[key][i] for i in idxs]
    for j, (i, r) in enumerate(zip(idxs, rows)):
        comp.update_instance_transform(i, xform(r), True, j == len(idxs) - 1, True)
for name, rows in EDITS.items():
    src, key = name.split(":")
    actor = next((x for x in eas.get_all_level_actors() if ("p:" + key) in [str(t) for t in x.tags]), None) if src == "city" else labels.get("North_" + key)
    if not actor:
        print("WARN no actor", name)
        continue
    comp = actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    last = len(rows) - 1
    for i, r in enumerate(rows):
        comp.update_instance_transform(r[0], xform(r[1:]), True, i == last, True)
    moved += len(rows)
print("furniture moved", moved)
json.dump({k: [r[0] for r in v] for k, v in EDITS.items()}, open(APPLIED, "w"))
les.save_current_level()
print("abandon built")
