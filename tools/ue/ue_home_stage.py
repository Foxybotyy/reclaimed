"""The home screen's 3D stage (logic: bp/home.py). BP_MenuStage: a hidden UEFN mannequin ("Source") playing the menu clips, the picked
hero as a child actor under it (the hero's ABP_GenericRetarget copies the mesh it hangs under, as it does on the player pawn), its
own camera and a warm key + cool rim light. The director spawns it at StageLoc / StageYaw down the sunlit alley by the start
(nothing is saved into the City map). Clips: MenuIdle (loop), MenuBreaks (glances), MenuPick (the gesture when picked).
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
DST = "/Game/Reclaimed/Heroes/BP_MenuStage"
MANNY = "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"
IDLE = "/Game/Characters/UEFN_Mannequin/Animations/Idle/"
POI = "/Game/Characters/UEFN_Mannequin/Animations/LookAtPOI/"
FIRST_HERO = "/Game/Reclaimed/Heroes/blond_fighter/BP_Hero_blond_fighter"
# hero spot: down the alley from the start, facing back toward the start; the camera looks along the alley into the low sun
SPOT = (7600.0, 1950.0)
YAW = 180.0  # stage +X (the hero's facing) points to world -X


def add(bp, parent, cls, name):
    p = unreal.AddNewSubobjectParams()
    p.set_editor_property("parent_handle", parent)
    p.set_editor_property("new_class", cls)
    p.set_editor_property("blueprint_context", bp)
    h, why = sds.add_new_subobject(p)
    if not SDL.is_handle_valid(h):
        raise RuntimeError("could not add %s: %s" % (name, why))
    sds.rename_subobject(h, unreal.Text(name))
    return h, SDL.get_object(SDL.get_data(h))


if eal.does_asset_exist(DST):
    eal.delete_asset(DST)
f = unreal.BlueprintFactory()
f.set_editor_property("parent_class", unreal.Actor)
bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_MenuStage", "/Game/Reclaimed/Heroes", unreal.Blueprint, f)
root = sds.k2_gather_subobject_data_for_blueprint(bp)[0]

hs, src = add(bp, root, unreal.SkeletalMeshComponent, "Source")
src.set_editor_property("skeletal_mesh_asset", eal.load_asset(MANNY))
src.set_editor_property("relative_rotation", unreal.Rotator(0, 0, -90))  # mesh faces +Y; the stage's +X is the facing
src.set_editor_property("hidden_in_game", True)
src.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
src.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
ad = src.get_editor_property("animation_data")
idle = eal.load_asset(IDLE + "M_Neutral_Stand_Idle_Loop")
ad.set_editor_property("anim_to_play", idle)
ad.set_editor_property("saved_looping", True)
ad.set_editor_property("saved_playing", True)
src.set_editor_property("animation_data", ad)
src.set_collision_profile_name("NoCollision")
src.set_editor_property("cast_shadow", False)

hh, hero = add(bp, hs, unreal.ChildActorComponent, "Hero")
hero.set_editor_property("child_actor_class", eal.load_blueprint_class(FIRST_HERO))

hc, cam = add(bp, root, unreal.CameraComponent, "Cam")
cam.set_editor_property("relative_location", unreal.Vector(330, 45, 118))
cam.set_editor_property("relative_rotation", unreal.Rotator(0, -3, 180))  # roll, pitch, yaw
cam.set_editor_property("field_of_view", 38.0)


def spot(name, loc, rot, cand, color, radius, cone):
    h, l = add(bp, root, unreal.SpotLightComponent, name)
    l.set_editor_property("relative_location", unreal.Vector(*loc))
    l.set_editor_property("relative_rotation", unreal.Rotator(*rot))
    l.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    l.set_editor_property("intensity", cand)
    l.set_editor_property("light_color", color)
    l.set_editor_property("attenuation_radius", radius)
    l.set_editor_property("outer_cone_angle", cone)
    l.set_editor_property("inner_cone_angle", cone * 0.6)
    l.set_editor_property("cast_shadows", False)
    l.set_editor_property("volumetric_scattering_intensity", 0.0)
    return l


spot("Key", (230, -170, 230), (0, -32, 145), 260.0, unreal.Color(255, 214, 170, 255), 700.0, 32.0)
spot("Rim", (-170, 140, 210), (0, -30, -40), 420.0, unreal.Color(170, 205, 255, 255), 600.0, 28.0)
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_asset(DST, only_if_is_dirty=False)

# where the floor is at the spot (editor world, the city colliders)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(SPOT[0], SPOT[1], 400), unreal.Vector(SPOT[0], SPOT[1], -400),
                                             unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
z = hit.to_tuple()[4].z if hit else 0.0
for p in (POI + "M_LookAtPOI_test_relaxed_gesture_come_on_in", IDLE + "M_Neutral_Stand_Idle_Break_v01", IDLE + "M_Neutral_Stand_Idle_Loop"):
    a = eal.load_asset(p)
    print("clip", p.split("/")[-1], a.get_editor_property("skeleton").get_name(), round(a.get_editor_property("sequence_length"), 2))
print("STAGE", SPOT[0], SPOT[1], round(z, 1), YAW)
