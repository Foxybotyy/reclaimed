"""Ada's walk width: the Stride Warp op's splay in RTG_UEFN_to_Ada (1 = the mannequin's foot line on her narrower hips, which crossed
her feet when walking). usage: python tools/ue/uerun.py <abs path> <splay> [sideways cm]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
P = "/Game/Reclaimed/Characters/RTG_UEFN_to_Ada"
splay = float(sys.argv[1])
side = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
c = unreal.IKRetargeterController.get_controller(eal.load_asset(P))
for k in range(c.get_num_retarget_ops()):
    oc = c.get_op_controller(k)
    if isinstance(oc, unreal.IKRetargetStrideWarpingController):
        st = oc.get_settings()
        st.set_editor_property("warp_splay", splay)
        st.set_editor_property("sideways_offset", side)
        ch = []
        for n in ("LeftLeg", "RightLeg"):  # legs only: the arm chains were in the list too
            x = unreal.RetargetStrideWarpChainSettings()
            x.set_editor_property("target_chain_name", n)
            ch.append(x)
        st.set_editor_property("chain_settings", ch)
        oc.set_settings(st)
print("stride splay", splay, "side", side, eal.save_asset(P, False), flush=True)
