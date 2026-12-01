"""Ada's hands out from her body: her retargeter's arm IK puts her hands where the mannequin's are, and she is narrower, so
they sat inside her hips. The Offset Goals op moves both hand goals outward (component space: mesh X is her side axis).
usage: python tools/ue/uerun.py <absolute path to this file> <cm out> [cm forward]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
P = "/Game/Reclaimed/Characters/RTG_UEFN_to_Ada"
out = float(sys.argv[1])
fwd = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
rtg = eal.load_asset(P)
c = unreal.IKRetargeterController.get_controller(rtg)
for k in range(c.get_num_retarget_ops()):
    if str(c.get_op_name(k)) == "Offset Goals":
        oc = c.get_op_controller(k)
        st = oc.get_settings()
        ch = list(st.get_editor_property("chains"))
        for x in ch:
            n = str(x.get_editor_property("target_chain_name"))
            if n in ("LeftArm", "RightArm"):
                sg = 1.0 if n == "LeftArm" else -1.0
                x.set_editor_property("global_translation_offset", unreal.Vector(out * sg, fwd, 0.0))
        st.set_editor_property("chains", ch)
        oc.set_settings(st)
print("arms out", out, "fwd", fwd, eal.save_asset(P, False), flush=True)
