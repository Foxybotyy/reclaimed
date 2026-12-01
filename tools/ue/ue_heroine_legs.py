"""Ada's legs and stride, done properly (2026-11-09, the user's choice): removes the three things that bent her knees and made
her run in a crouched lunge.
- Blend to Source on both legs 1.0 -> 0.0: her feet were pinned to where the (bigger) mannequin's feet land, so she bent her
  knees and over-reached to get there; now her legs follow the mannequin's leg rotations at her own leg length.
- Stride warp splay 0.68 -> 1.0: the old "narrow the broad male stance" pulled her feet in without the knees (knock-knees).
- Body scale 1.06 -> 1.0 on BP_Heroine (the earlier workaround for the lunge).
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
P = "/Game/Reclaimed/Characters/RTG_UEFN_to_Ada"
rtg = eal.load_asset(P)
c = unreal.IKRetargeterController.get_controller(rtg)
for k in range(c.get_num_retarget_ops()):
    oc = c.get_op_controller(k)
    n = str(c.get_op_name(k))
    st = oc.get_settings()
    if n == "Blend to Source":
        ch = list(st.get_editor_property("chains"))
        for x in ch:
            if str(x.get_editor_property("target_chain_name")) in ("LeftLeg", "RightLeg"):
                x.set_editor_property("blend_to_source", 0.0)
        st.set_editor_property("chains", ch)
        oc.set_settings(st)
    if isinstance(oc, unreal.IKRetargetStrideWarpingController):
        st.set_editor_property("warp_splay", 1.0)
        oc.set_settings(st)
print("rtg saved", eal.save_asset(P, False), flush=True)
H = "/Game/Reclaimed/Characters/BP_Heroine"
bp = eal.load_asset(H)
for h in sds.k2_gather_subobject_data_for_blueprint(bp):
    o = SDL.get_object(SDL.get_data(h))
    if isinstance(o, unreal.SkeletalMeshComponent) and o.get_name().startswith("Body"):
        o.set_editor_property("relative_scale3d", unreal.Vector(1, 1, 1))
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
print("heroine saved", eal.save_asset(H, False), flush=True)
