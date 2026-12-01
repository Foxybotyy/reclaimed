"""Retargets the Paragon melee clips (knife stabs, evade-rolls, punches) onto the heroine's UEFN skeleton:
an auto-characterised IK rig per Paragon hero, a retargeter to IK_UEFN_Mannequin (default ops, fuzzy chain map,
target pose auto-aligned), then a batch retarget into /Game/Reclaimed/Anims/Melee (*_UEFN).
usage: python tools/ue/uerun.py tools/ue/ue_melee_anims.py [kallari|shinbi ...]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
DST = "/Game/Reclaimed/Anims"
TARGET_MESH = "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"
TARGET_RIG = "/Game/Characters/UEFN_Mannequin/Rigs/IK_UEFN_Mannequin"
HEROES = {
    "kallari": ("/Game/ParagonKallari/Characters/Heroes/Kallari", "Kallari",
                ["Attack_Melee_A", "Attack_Melee_B", "Attack_Melee_C", "Evade_Fwd_Start", "Evade_Bwd_Start", "HitReact_Front", "Attack01"]),
    "shinbi": ("/Game/ParagonShinbi/Characters/Heroes/Shinbi", "Shinbi",
               ["PrimaryMelee_B_Slow", "PrimaryMelee_C_Slow", "PrimaryMelee_D_Slow"]),
}


def ik_rig(name, mesh):
    path = "%s/IK_%s" % (DST, name)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    rig = unreal.AssetToolsHelpers.get_asset_tools().create_asset("IK_" + name, DST, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    c.apply_auto_generated_retarget_definition()
    eal.save_loaded_asset(rig, False)
    return rig


def retargeter(name, src_rig):
    path = "%s/RTG_%s_to_UEFN" % (DST, name)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    rtg = unreal.AssetToolsHelpers.get_asset_tools().create_asset("RTG_%s_to_UEFN" % name, DST, unreal.IKRetargeter, unreal.IKRetargetFactory())
    c = unreal.IKRetargeterController.get_controller(rtg)
    S, T = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
    c.set_ik_rig(S, src_rig)
    c.set_ik_rig(T, eal.load_asset(TARGET_RIG))
    c.add_default_ops()  # a new retargeter has no ops, and chain maps live in the ops
    c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    for side in (S, T):
        pose = c.create_retarget_pose("Aligned", side)
        c.set_current_retarget_pose(pose, side)
    c.auto_align_all_bones(T)
    eal.save_loaded_asset(rtg, False)
    return rtg


def run(key):
    folder, name, clips = HEROES[key]
    mesh = eal.load_asset("%s/Meshes/%s" % (folder, name))
    rtg = retargeter(name, ik_rig(name, mesh))
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    found = {str(d.asset_name): d for d in ar.get_assets_by_path(folder + "/Animations", recursive=True)}
    assets = [found[c] for c in clips if c in found]
    missing = [c for c in clips if c not in found]
    out = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
        assets, mesh, eal.load_asset(TARGET_MESH), rtg, "", "", "", "_UEFN", DST + "/Melee", False, True, True)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
    print(key, "retargeted", len(out), "missing", missing)


for k in sys.argv[1:] or ["kallari"]:
    run(k)
