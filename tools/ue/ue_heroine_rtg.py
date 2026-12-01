"""Gives the heroine her own retargeter. The sample's RTG_UEFN_to_Metahuman_nrw has its retarget pose authored on the
male body, which hunched Ada forward with her arms held wide. RTG_UEFN_to_Ada is a copy with Ada's body as the target
preview and a fresh pose auto-aligned to the UEFN source. ABP_GenericRetarget picks a retargeter by the Body
component's tag through IKRetargeter_Map, so the map gets a "Heroine" entry and BP_Heroine's Body that tag.
usage: python tools/ue/uerun.py tools/ue/ue_heroine_rtg.py"""
import unreal

eal = unreal.EditorAssetLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
SRC = "/Game/MetaHumans/Common/Common/Rigs/RTG_UEFN_to_Metahuman_nrw"
DST = "/Game/Reclaimed/Characters/RTG_UEFN_to_Ada"
ABP = "/Game/Blueprints/RetargetedCharacters/ABP_GenericRetarget"
HERO = "/Game/Reclaimed/Characters/BP_Heroine"
T = unreal.RetargetSourceOrTarget.TARGET

if not eal.does_asset_exist(DST):
    eal.duplicate_asset(SRC, DST)
rtg = eal.load_asset(DST)
c = unreal.IKRetargeterController.get_controller(rtg)
c.set_preview_mesh(T, eal.load_asset("/Game/MetaHumans/Ada/Body/f_med_nrw_body"))
if "AdaAligned" not in [str(p) for p in c.get_retarget_poses(T)]:
    c.create_retarget_pose("AdaAligned", T)
c.set_current_retarget_pose("AdaAligned", T)
c.auto_align_all_bones(T)
# the sample's idle is a broad male stance (feet 56 cm apart on her): pull her feet together, before the IK solve
SPLAY = 0.68
def stride_index():
    for k in range(c.get_num_retarget_ops()):
        if isinstance(c.get_op_controller(k), unreal.IKRetargetStrideWarpingController):
            return k
    return -1


if stride_index() < 0:
    c.add_retarget_op("/Script/IKRig.IKRetargetStrideWarpingOp")
    c.move_retarget_op_in_stack(stride_index(), c.get_index_of_op_by_name("Run IK Rig"))
i = stride_index()
oc = c.get_op_controller(i)
st = oc.get_settings()
st.set_editor_property("warp_splay", SPLAY)
chains = []
for n in ("LeftLeg", "RightLeg"):
    x = unreal.RetargetStrideWarpChainSettings()
    x.set_editor_property("target_chain_name", n)
    chains.append(x)
st.set_editor_property("chain_settings", chains)
oc.set_settings(st)
print("ops", [c.get_op_name(k) for k in range(c.get_num_retarget_ops())], "stride op at", i)
eal.save_loaded_asset(rtg, False)

abp = eal.load_asset(ABP)
cdo = unreal.get_default_object(abp.generated_class())
m = cdo.get_editor_property("IKRetargeter_Map")
print("map before", {str(k): str(v) for k, v in m.items()})
m["Heroine"] = rtg
cdo.set_editor_property("IKRetargeter_Map", m)
eal.save_asset(ABP, only_if_is_dirty=False)

bp = eal.load_asset(HERO)
for h in sds.k2_gather_subobject_data_for_blueprint(bp):
    o = SDL.get_object(SDL.get_data(h))
    if isinstance(o, unreal.SkeletalMeshComponent) and o.get_name().startswith("Body"):
        print("old tags", [str(t) for t in o.get_editor_property("component_tags")])
        o.set_editor_property("component_tags", ["Heroine"])
        # the clips were made for the mannequin's 90.5 cm hips (Ada: 85.5): at her size she dropped into a low lunge at
        # run speed. 6% larger matches the leg length (about 1.75 m tall). On Body, whose children inherit it; the
        # visual override manager resets the actor root's scale when it attaches her
        o.set_editor_property("relative_scale3d", unreal.Vector(1.06, 1.06, 1.06))
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_asset(HERO, only_if_is_dirty=False)
print("heroine retargeter ready")
