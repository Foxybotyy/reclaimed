"""Builds the north ground in the City map from ue_export/north/ (tools/ue/north.py): the street surface, the copied
buildings, the instanced props and plants, extra loot spots and dogs. Everything has the tag g:north and is replaced
on re-runs. Run ue_build_level.py colliders as well. usage: python tools/ue/uerun.py tools/ue/ue_north.py"""
import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "ue_export", "north")
MAN = json.load(open(os.path.join(HERE, "..", "..", "ue_export", "manifest.json"), encoding="utf-8"))
N = json.load(open(os.path.join(OUT, "north.json")))
LOOT = json.load(open(os.path.join(OUT, "loot.json")))
LAY = json.load(open(os.path.join(OUT, "layout.json")))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
TAG = "g:north"
INSTANCES = "/Game/Reclaimed/Materials/Instances/"
BASE_MI = INSTANCES + "MI_M030_ground"
LOOT_GROUP = {"cabinet": 0, "drawers": 0, "night": 0, "side": 0, "bookshelf": 0, "case": 0, "bench": 0,
              "stove": 1, "micro": 1, "desk": 2, "shelves": 2, "pshelves": 2,
              "container": 3, "boxcar": 3, "crate": 3, "kiosk": 3, "train": 3}

for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        eas.destroy_actor(a)

# surface: the city's asphalt material, with the north's own overgrowth map
t = unreal.AssetImportTask()
t.filename = os.path.join(OUT, "overgrowth.png")
t.destination_path = "/Game/Reclaimed/Materials"
t.destination_name = "T_NorthOvergrowth"
t.automated = True
t.replace_existing = True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = eal.load_asset("/Game/Reclaimed/Materials/T_NorthOvergrowth")
tex.set_editor_property("srgb", False)
tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
eal.save_loaded_asset(tex)
MI = INSTANCES + "MI_NorthGround"
if eal.does_asset_exist(MI):
    eal.delete_asset(MI)
eal.duplicate_asset(BASE_MI, MI)
mi = eal.load_asset(MI)
unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "Overgrowth", tex)
unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "GrassAmt", 1.15)
unreal.MaterialEditingLibrary.update_material_instance(mi)
eal.save_loaded_asset(mi)
x0, y0, x1, y1 = LAY["wall"]
g = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, 2.0))
g.tags = ["reclaimed", TAG]
g.set_actor_label("North_Ground")
g.set_folder_path("City/North")
c = g.static_mesh_component
c.set_mobility(unreal.ComponentMobility.MOVABLE)
c.set_static_mesh(eal.load_asset("/Engine/BasicShapes/Plane"))
c.set_material(0, mi)
c.set_collision_profile_name("NoCollision")
c.set_cast_shadow(False)
g.set_actor_scale3d(unreal.Vector((x1 - x0) / 100.0, (y1 - y0) / 100.0, 1.0))
c.set_mobility(unreal.ComponentMobility.STATIC)

# buildings: copies of the city's facade actors. They hold world-space geometry at the origin, so the copy turns about the origin
actors = {a.get_path_name(): a for a in eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor)}
made = 0
for b in N["clones"]:
    cx, cy, yaw = b["x"], b["y"], b["yaw"]
    import math
    src = next((actors[p] for p in b["parts"] if p in actors), None)
    if src is None:
        continue
    # the copy's origin: where (0,0) of the source lands, recorded by north.py as the image of the source's own origin
    for p in b["parts"]:
        a = actors.get(p)
        if a is None:
            continue
        n = eas.duplicate_actor(a)
        n.tags = ["reclaimed", TAG]
        n.set_folder_path("City/North")
        n.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        n.set_actor_location_and_rotation(unreal.Vector(cx, cy, 0), unreal.Rotator(0, 0, yaw), False, True)
        n.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
        made += 1
print("building parts", made)


def add_component(actor, cls, name):
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams()
    params.set_editor_property("parent_handle", handles[0])
    params.set_editor_property("new_class", cls)
    handle, reason = sds.add_new_subobject(params)
    sds.rename_subobject(handle, name)
    return SDL.get_object(SDL.get_data(handle))


total = 0
for key, rows in N["instances"].items():
    p = MAN["placements"][key]
    tmpl = MAN["templates"][p["template"]]
    mesh = eal.load_asset("/Game/Reclaimed/Meshes/Props/" + tmpl["mesh"])
    if mesh is None or not rows:
        continue
    # match the city's own actor for this template
    ref = next((a for a in eas.get_all_level_actors() if ("p:" + key) in [str(x) for x in a.tags]), None)
    a = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0))
    a.tags = ["reclaimed", TAG]
    a.set_actor_label("North_" + key)
    a.set_folder_path("City/North")
    a.root_component.set_mobility(unreal.ComponentMobility.STATIC)
    comp = add_component(a, unreal.HierarchicalInstancedStaticMeshComponent, "Instances")
    comp.set_mobility(unreal.ComponentMobility.STATIC)
    comp.set_static_mesh(mesh)
    comp.set_cast_shadow(bool(tmpl.get("shadow", True)))
    comp.set_collision_profile_name("NoCollision")
    comp.set_num_custom_data_floats(4)
    if ref:
        rc = ref.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        if rc:
            comp.set_cull_distances(rc.get_editor_property("instance_start_cull_distance"), rc.get_editor_property("instance_end_cull_distance"))
    xs = []
    for r in rows:
        x = unreal.Transform()
        x.translation = unreal.Vector(r[0], r[1], r[2])
        x.rotation = unreal.Quat(r[3], r[4], r[5], r[6])
        x.scale3d = unreal.Vector(r[7], r[8], r[9])
        xs.append(x)
    comp.add_instances(xs, False, True)
    last = len(rows) - 1
    for i, r in enumerate(rows):
        for k in range(4):
            comp.set_custom_data_value(i, k, r[10 + k], i == last and k == 3)
    total += len(rows)
print("instances", total)

# loot: extends the director's searchable spots (the first base_count are the city's)
spots = next(a for a in eas.get_all_level_actors() if "lootspots" in [str(x) for x in a.tags])
ism = spots.get_component_by_class(unreal.InstancedStaticMeshComponent)
base_file = os.path.join(OUT, "loot_base.json")
if os.path.exists(base_file):
    base = json.load(open(base_file))
else:
    base = ism.get_instance_count()
    json.dump(base, open(base_file, "w"))
while ism.get_instance_count() > base:
    ism.remove_instance(ism.get_instance_count() - 1)
loot = [l for l in LOOT if l["kind"] in LOOT_GROUP]
xs = []
for l in loot:
    x = unreal.Transform()
    x.translation = unreal.Vector(*l["loc"])
    x.scale3d = unreal.Vector(*l.get("scale", (1.1, 1.1, 1.1)))
    xs.append(x)
ism.add_instances(xs, False, True)
BP = "/Game/Reclaimed/Blueprints/BP_GameDirector"
cdo = unreal.get_default_object(eal.load_blueprint_class(BP))
kinds = list(cdo.get_editor_property("LootKind"))[:base] + [LOOT_GROUP[l["kind"]] for l in loot]
cdo.set_editor_property("LootKind", kinds)
cdo.set_editor_property("LootSearched", [False] * len(kinds))
eal.save_asset(BP, only_if_is_dirty=False)
print("loot", len(loot), "total", len(kinds), ism.get_instance_count())

# dogs: packs in each area, copies of a city dog
dog = next((a for a in eas.get_all_level_actors() if a.get_class().get_name().startswith("BP_FeralDog")), None)
if dog:
    import random
    rng = random.Random(7)
    for px, py, n in [(-38000, -15000, 3), (-26000, -9000, 3), (-3000, -15000, 3), (25000, -10000, 3), (-46000, -9000, 2)]:
        for i in range(n):
            d = eas.duplicate_actor(dog)
            d.tags = list(d.tags) + [TAG]
            d.set_folder_path("City/North")
            d.set_actor_location(unreal.Vector(px + rng.uniform(-300, 300), py + rng.uniform(-300, 300), 5), False, True)

les.save_current_level()
print("north built")
