"""Night. The old setup left auto exposure on, which brightened the dark scene back up, and kept the full sky light. This adds
NightPP, a post-process volume with fixed exposure and no skylight leaking indoors (bp/audio_bp2.py ApplyTime fades it
in), and a sky to look at: a moon disc in line with the Moon light, and stars, shown only at night (tag nightsky).
Run on any map. usage: python tools/ue/uerun.py tools/ue/ue_night.py"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
MAP = "/Game/Reclaimed/Maps/City"
MAT = U.MAT
MOON_ROT = unreal.Rotator(0, -55, 110)  # roll, pitch, yaw: the Moon light's direction
EXPOSURE = 3.9  # with LEAK below: shadows keep a little moonlit ambient (3.6 and no leak left alleys pitch black, 2026-11-11)
LEAK = 0.25
MOON_INTENSITY = 1.0

les.save_current_level()
les.load_level("/Engine/Maps/Entry")
# windows glow a little by day through their fake interiors; nobody is home at night
mpc = unreal.find_object(None, "/Game/Reclaimed/UI/MPC_Time.MPC_Time") or unreal.AssetToolsHelpers.get_asset_tools().create_asset(
    "MPC_Time", "/Game/Reclaimed/UI", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
sp = unreal.CollectionScalarParameter()
sp.set_editor_property("parameter_name", "InteriorMul")
sp.set_editor_property("default_value", 1.0)
mpc.set_editor_property("scalar_parameters", [sp])
eal.save_loaded_asset(mpc)
U.build_glass(MAT + "/M_Glass")
g = U.Graph(MAT + "/M_Moon", shading=unreal.MaterialShadingModel.MSM_UNLIT)
c = g.custom(U.hlsl("moon"), [("UV", g.uv(0), ""), ("Glow", g.scalar("Glow", 0.55), "")], U.F3)
g.out(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
g.finish()
g = U.Graph(MAT + "/M_Stars", blend=unreal.BlendMode.BLEND_ADDITIVE, shading=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
c = g.custom(U.hlsl("stars"), [("WP", g.node(unreal.MaterialExpressionWorldPosition), ""), ("Glow", g.scalar("Glow", 0.5), ""), ("Sky", g.scalar("Sky", 1.0), "")], U.F3)
g.out(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
g.finish()
les.load_level(MAP)

for a in eas.get_all_level_actors():
    t = [str(x) for x in a.tags]
    if "nightsky" in t or "nightpp" in t:
        eas.destroy_actor(a)


def sky_mesh(label, loc, scale, mat):
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc)
    a.tags = ["reclaimed", "nightsky"]
    a.set_actor_label(label)
    a.set_folder_path("Lighting")
    m = a.static_mesh_component
    m.set_mobility(unreal.ComponentMobility.MOVABLE)
    m.set_static_mesh(eal.load_asset("/Engine/BasicShapes/Sphere"))
    m.set_material(0, eal.load_asset(mat))
    m.set_collision_profile_name("NoCollision")
    m.set_cast_shadow(False)
    m.set_editor_property("affect_distance_field_lighting", False)
    m.set_editor_property("affect_dynamic_indirect_lighting", False)
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    a.set_actor_hidden_in_game(True)
    return a


fwd = MOON_ROT.get_forward_vector()
D = 1500000.0
sky_mesh("MoonDisc", unreal.Vector(-fwd.x * D, -fwd.y * D, -fwd.z * D), 700.0, MAT + "/M_Moon")
sky_mesh("StarDome", unreal.Vector(0, 0, 0), 60000.0, MAT + "/M_Stars")

for a in eas.get_all_level_actors():
    if a.get_actor_label() == "Moon":
        a.set_actor_rotation(MOON_ROT, False)
        m = a.get_component_by_class(unreal.DirectionalLightComponent)
        m.set_editor_property("light_color", unreal.Color(255, 205, 175, 255))  # BGRA: a cool blue-white
        m.set_editor_property("cast_shadows", True)
        m.set_editor_property("cast_cloud_shadows", False)
        m.set_editor_property("volumetric_scattering_intensity", 0.5)
        m.set_editor_property("atmosphere_sun_light", True)  # ApplyTime scales the sky down, and the sky light up to match

ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
ppv.tags = ["reclaimed", "nightpp"]
ppv.set_actor_label("NightPP")
ppv.set_folder_path("Lighting")
ppv.set_editor_property("unbound", True)
ppv.set_editor_property("priority", 5.0)
ppv.set_editor_property("blend_weight", 0.0)
st = ppv.get_editor_property("settings")
for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_apply_physical_camera_exposure", False),
             ("auto_exposure_bias", EXPOSURE), ("white_temp", 6000.0), ("color_saturation", unreal.Vector4(0.72, 0.72, 0.78, 1.0)),
             ("vignette_intensity", 0.55), ("film_grain_intensity", 0.14), ("bloom_intensity", 0.7), ("lumen_skylight_leaking", LEAK),
             ("local_exposure_shadow_contrast_scale", 1.0), ("local_exposure_highlight_contrast_scale", 1.0)):
    st.set_editor_property("override_" + k, True)
    st.set_editor_property(k, v)
ppv.set_editor_property("settings", st)
les.save_current_level()
print("night ok", MOON_INTENSITY)
