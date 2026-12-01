"""Straightens the heroes' legs: their retargeters (ue_heroes.py) narrowed the sample's broad stance with the stride-warp
"splay" (0.7), which pulls the feet in without moving the knees, so every hero stood knock-kneed. Splay back to 1.0 (the
mannequin's own stance, scaled to the hero), and the thighs and calves are auto-aligned to the mannequin's in the retarget
pose. usage: python tools/ue/uerun.py <absolute path to this file> [splay]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
HEROES = ["blond_fighter", "black_fighter", "anime_girl", "man_fighter", "hero6", "desert_survivalist", "stylized_human"]
splay = float(sys.argv[1]) if len(sys.argv) > 1 else 0.85
fwd = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0  # stride length (0.65-0.8 made no visible difference)
for mid in HEROES:
    p = "/Game/Reclaimed/Heroes/%s/RTG_UEFN_to_%s" % (mid, mid)
    rtg = eal.load_asset(p)
    c = unreal.IKRetargeterController.get_controller(rtg)
    for k in range(c.get_num_retarget_ops()):
        oc = c.get_op_controller(k)
        if isinstance(oc, unreal.IKRetargetStrideWarpingController):
            st = oc.get_settings()
            st.set_editor_property("warp_splay", splay)
            st.set_editor_property("warp_forwards", fwd)
            oc.set_settings(st)
    # line the hero's thighs and calves up with the mannequin's in the retarget pose: the heroes were fitted in an A-pose
    # with the knees drawn in, and copying the mannequin's leg rotations onto that kept them drawn in
    T = unreal.RetargetSourceOrTarget.TARGET
    if "Aligned" in [str(x) for x in c.get_retarget_poses(T)]:
        c.set_current_retarget_pose("Aligned", T)
    c.auto_align_bones(["thigh_l", "thigh_r", "calf_l", "calf_r"], unreal.RetargetAutoAlignMethod.CHAIN_TO_CHAIN, T)
    print(mid, "splay", splay, "stride", fwd, eal.save_asset(p, False), flush=True)
