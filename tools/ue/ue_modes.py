"""NIGHT HUNT extraction beacon (bp/modes.py): a 120 m column of amber light (M_Beacon: unlit, additive, brighter at the
foot) and a point light at its foot, both tagged "extract", hidden in game and movable. StartHunt moves them to the
extraction point and shows them; reaching it, dying or the dawn hides them again. Idempotent: an existing beacon is reused.
Run with the City map open: python tools/ue/uerun.py tools/ue/ue_modes.py"""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MAT = "/Game/Reclaimed/Materials/M_Beacon"

if eal.does_asset_exist(MAT):
    m = eal.load_asset(MAT)
    mel.delete_all_material_expressions(m)
else:
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Beacon", "/Game/Reclaimed/Materials", unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m.set_editor_property("two_sided", True)
col = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -700, 0)
col.set_editor_property("constant", unreal.LinearColor(1.0, 0.5, 0.12, 1.0))
# brighter at the foot, fading up the column: world Z relative to the actor
wp = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -1100, 200)
ap = mel.create_material_expression(m, unreal.MaterialExpressionObjectPositionWS, -1100, 320)
sub = mel.create_material_expression(m, unreal.MaterialExpressionSubtract, -900, 240)
mel.connect_material_expressions(wp, "", sub, "A")
mel.connect_material_expressions(ap, "", sub, "B")
mask = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -760, 240)
mask.set_editor_property("r", False)
mask.set_editor_property("g", False)
mask.set_editor_property("b", True)
mel.connect_material_expressions(sub, "", mask, "")
div = mel.create_material_expression(m, unreal.MaterialExpressionDivide, -620, 240)
div.set_editor_property("const_b", 6000.0)
mel.connect_material_expressions(mask, "", div, "A")
one = mel.create_material_expression(m, unreal.MaterialExpressionOneMinus, -480, 240)
mel.connect_material_expressions(div, "", one, "")
sat = mel.create_material_expression(m, unreal.MaterialExpressionSaturate, -360, 240)
mel.connect_material_expressions(one, "", sat, "")
pw = mel.create_material_expression(m, unreal.MaterialExpressionPower, -240, 240)
pw.set_editor_property("const_exponent", 2.0)
mel.connect_material_expressions(sat, "", pw, "Base")
amt = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -360, 80)
amt.set_editor_property("const_b", 6.0)
mel.connect_material_expressions(pw, "", amt, "A")
mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -200, 0)
mel.connect_material_expressions(col, "", mul, "A")
mel.connect_material_expressions(amt, "", mul, "B")
mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m)
eal.save_asset(MAT, False)

old = [a for a in eas.get_all_level_actors() if a.actor_has_tag("extract")]
beam = next((a for a in old if isinstance(a, unreal.StaticMeshActor)), None)
light = next((a for a in old if isinstance(a, unreal.PointLight)), None)
if beam is None:
    beam = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
if light is None:
    light = eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(0, 0, 0))
for a, label in ((beam, "ExtractBeacon"), (light, "ExtractLight")):
    a.set_actor_label(label)
    a.tags = [unreal.Name("extract")]
    a.set_actor_hidden_in_game(True)
    a.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
smc = beam.static_mesh_component
smc.set_static_mesh(eal.load_asset("/Engine/BasicShapes/Cylinder"))
smc.set_material(0, m)
smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
smc.set_editor_property("cast_shadow", False)
beam.set_actor_scale3d(unreal.Vector(1.2, 1.2, 120.0))
lc = light.point_light_component
lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
lc.set_editor_property("intensity", 80.0)
lc.set_editor_property("attenuation_radius", 2200.0)
lc.set_editor_property("light_color", unreal.Color(255, 150, 60, 255))
lc.set_editor_property("cast_shadows", False)
unreal.EditorLevelLibrary.save_current_level()
print("beacon", beam.get_actor_label(), light.get_actor_label(), "material", MAT)
