"""Ada's fingers copy the mannequin's finger rotations one-to-one (FK chains, RTG_UEFN_to_Ada). The default Interpolated mode left her
hand half open round the knife while the mannequin's fist was closed. usage: python tools/ue/uerun.py <abs path> [OneToOne|Interpolated]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
P = "/Game/Reclaimed/Characters/RTG_UEFN_to_Ada"
mode = getattr(unreal.FKChainRotationMode, "ONE_TO_ONE" if (len(sys.argv) < 2 or sys.argv[1] == "OneToOne") else "INTERPOLATED")
c = unreal.IKRetargeterController.get_controller(eal.load_asset(P))
n = 0
for k in range(c.get_num_retarget_ops()):
    if str(c.get_op_name(k)) == "Retarget FK Chains":
        oc = c.get_op_controller(k)
        st = oc.get_settings()
        ch = list(st.get_editor_property("chains_to_retarget"))
        for x in ch:
            t = str(x.get_editor_property("target_chain_name"))
            if any(f in t for f in ("Thumb", "Index", "Middle", "Ring", "Pinky")):
                x.set_editor_property("rotation_mode", mode)
                n += 1
        st.set_editor_property("chains_to_retarget", ch)
        oc.set_settings(st)
print("finger chains", n, mode, eal.save_asset(P, False), flush=True)
