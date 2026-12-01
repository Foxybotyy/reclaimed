"""Home screen stage (BP_MenuStage) lighting: the key and rim spots burned the hero out white against the dim alley
(auto exposure adapts to the dark surroundings), far worse in the packaged build than in the editor. The key light is off
and the rim down to 20 cd (she looks best in the scene's own light), and the camera is centred on the hero. usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
P = "/Game/Reclaimed/Heroes/BP_MenuStage"
CAM_Y = 0.0  # stage-local: straight in front of the hero
CAM_X = 365.0  # a little further back than the 330 it had, so the head is not cut off
CAM_PITCH = 0.5
b = eal.load_asset(P)
done = set()
for h in sds.k2_gather_subobject_data_for_blueprint(b):
    o = SDL.get_object(SDL.get_data(h))
    if o in done:
        continue
    done.add(o)
    if isinstance(o, unreal.SpotLightComponent):
        o.set_editor_property("intensity", 0.0 if o.get_name().startswith("Key") else 20.0)
    if isinstance(o, unreal.CameraComponent):
        pps = o.get_editor_property("post_process_settings")
        pps.set_editor_property("override_auto_exposure_bias", False)
        pps.set_editor_property("auto_exposure_bias", -1.0)
        o.set_editor_property("post_process_settings", pps)
        # centre the hero in the shot (she stood 45 cm right of centre, under the GAME MODES panel); the stage is turned 180
        rl = o.get_editor_property("relative_location")
        o.set_editor_property("relative_location", unreal.Vector(CAM_X, CAM_Y, rl.z))
        rr = o.get_editor_property("relative_rotation")
        o.set_editor_property("relative_rotation", unreal.Rotator(roll=rr.roll, pitch=CAM_PITCH, yaw=rr.yaw))
        print("cam rel", o.get_editor_property("relative_location"), flush=True)
unreal.BlueprintEditorLibrary.compile_blueprint(b)
print("stage light saved", eal.save_asset(P, False), flush=True)
