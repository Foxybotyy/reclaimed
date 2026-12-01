"""Puts the rigged heroes (hero_rig_blender.py -> ue_export/heroes/<id>/SK_<id>.fbx) into the game as visual overrides of the player pawn:
- /Game/Reclaimed/Heroes/<id>/SK_<id> (own skeleton), T_<id>_BaseColor, T_<id>_ORM, M_<id> (two-sided: hair strands and coat flaps
  are single sheets; R occlusion, G roughness, B metallic from the ORM),
- IK_<id>: IK rig auto-characterised from the UE4-mannequin bone names,
- IK_<id> also gets the auto full-body IK (hand and foot goals),
- RTG_UEFN_to_<id>: a copy of the sample's RTG_UEFN_to_UE5_Mannequin (planted feet, full-body IK) pointed at IK_<id>, chains auto-mapped,
  only the arms auto-aligned, hands blended to the pawn's hands (weapons and climbing use those), stride warp for the wide stance,
- BP_Hero_<id>: a copy of the sample's BP_Manny (its mesh runs ABP_GenericRetarget, which copies the pawn's pose) with the hero's mesh
  and the tag that picks its retargeter in ABP_GenericRetarget's IKRetargeter_Map; added to GM_Sandbox's visual overrides.
Prints each hero's visual override index (DDCvar.VisualOverride <index> shows it in play).
usage: python tools/ue/uerun.py <absolute path to this file> <id> [<id> ...]"""
import os
import sys

import unreal

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
DST = "/Game/Reclaimed/Heroes"
SRC_RIG = "/Game/Characters/UEFN_Mannequin/Rigs/IK_UEFN_Mannequin"
SAMPLE_RTG = "/Game/Characters/UE5_Mannequins/Rigs/RTG_UEFN_to_UE5_Mannequin"
MANNY = "/Game/Blueprints/RetargetedCharacters/BP_Manny"
ABP = "/Game/Blueprints/RetargetedCharacters/ABP_GenericRetarget"
GM = "/Game/Blueprints/GM_Sandbox"
eal = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
L = unreal.MaterialEditingLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
S, T = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
SPLAY = 0.7  # stride warp: how far apart the feet stay (1 = the mannequin's stance)


def material(mid, folder, col, orm):
    """a plain material per hero with its textures wired in (instances made from Python kept rendering the default checker)"""
    path = "%s/M_%s" % (folder, mid)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = AT.create_asset("M_" + mid, folder, unreal.Material, unreal.MaterialFactoryNew())
    c = L.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, -100)
    c.set_editor_property("texture", col)
    o = L.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 200)
    o.set_editor_property("texture", orm)
    o.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    sp = L.create_material_expression(m, unreal.MaterialExpressionConstant, -200, 400)
    sp.set_editor_property("r", 0.4)
    L.connect_material_property(c, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(o, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(o, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(o, "B", unreal.MaterialProperty.MP_METALLIC)
    L.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
    m.set_editor_property("two_sided", True)  # hair strands and coat flaps are single sheets
    m.set_editor_property("used_with_skeletal_mesh", True)
    L.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    return m


def texture(mid, folder, name, file, srgb):
    t = unreal.AssetImportTask()
    t.filename = os.path.join(ROOT, "ue_export", "heroes", mid, file)
    t.destination_path = folder
    t.destination_name = "T_%s_%s" % (mid, name)
    t.automated = True
    t.replace_existing = True
    t.save = False
    AT.import_asset_tasks([t])
    tx = eal.load_asset("%s/T_%s_%s" % (folder, mid, name))
    tx.set_editor_property("srgb", srgb)
    if not srgb:
        tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    eal.save_asset(tx.get_path_name().split(".")[0], only_if_is_dirty=False)
    return tx


def components(bp):
    out = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        o = SDL.get_object(SDL.get_data(h))
        if isinstance(o, unreal.ActorComponent):
            out[o.get_name().replace("_GEN_VARIABLE", "")] = o
    return out


def hero(mid):
    folder = "%s/%s" % (DST, mid)
    if not eal.does_directory_exist(folder):
        eal.make_directory(folder)
    # mesh
    t = unreal.AssetImportTask()
    t.filename = os.path.join(ROOT, "ue_export", "heroes", mid, "SK_%s.fbx" % mid)
    t.destination_path = folder
    t.destination_name = "SK_" + mid
    t.automated = True
    t.replace_existing = True
    t.save = True
    o = unreal.FbxImportUI()
    o.set_editor_property("import_as_skeletal", True)
    o.set_editor_property("import_mesh", True)
    o.set_editor_property("import_animations", False)
    o.set_editor_property("import_materials", False)
    o.set_editor_property("import_textures", False)
    o.set_editor_property("create_physics_asset", True)
    o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    sk_opts = o.get_editor_property("skeletal_mesh_import_data")
    sk_opts.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    t.options = o
    AT.import_asset_tasks([t])
    sk = eal.load_asset("%s/SK_%s" % (folder, mid))
    print(mid, "mesh", sk is not None, [str(p) for p in t.imported_object_paths][:6], flush=True)
    # material
    m = material(mid, folder, texture(mid, folder, "BaseColor", "basecolor.png", True), texture(mid, folder, "ORM", "orm.png", False))
    new = unreal.SkeletalMaterial()  # a fresh entry: editing the imported one in place doesn't stick
    new.set_editor_property("material_interface", m)
    new.set_editor_property("material_slot_name", sk.get_editor_property("materials")[0].get_editor_property("material_slot_name"))
    sk.set_editor_property("materials", [new])
    eal.save_asset(sk.get_path_name().split(".")[0], only_if_is_dirty=False)
    print(mid, "material", sk.get_editor_property("materials")[0].get_editor_property("material_interface").get_path_name(), flush=True)
    # IK rig
    rig_path = "%s/IK_%s" % (folder, mid)
    rig = eal.load_asset(rig_path) if eal.does_asset_exist(rig_path) else AT.create_asset("IK_" + mid, folder, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    rc = unreal.IKRigController.get_controller(rig)
    rc.set_skeletal_mesh(sk)
    rc.apply_auto_generated_retarget_definition()
    if rc.get_num_solvers() == 0:
        rc.apply_auto_fbik()  # full-body IK with hand and foot goals, so the retargeter can plant feet and place hands
    sc = rc.get_solver_controller(0)
    ss = sc.get_solver_settings()
    ss.set_editor_property("root_behavior", unreal.PBIKRootBehavior.PIN_TO_INPUT)  # as the sample's rigs: the pelvis stays where FK put it
    sc.set_solver_settings(ss)
    chains = [str(c.get_editor_property("chain_name")) for c in rc.get_retarget_chains()]
    print(mid, "ik chains", chains, "goals", [str(g.get_editor_property("goal_name")) for g in rc.get_all_goals()], "solvers", rc.get_num_solvers(), flush=True)
    eal.save_asset(rig_path, only_if_is_dirty=False)
    # retargeter: a copy of the sample's tuned one (pelvis motion, FK, blend to source, speed-planted feet, full-body IK, pole vectors)
    rtg_name = "RTG_UEFN_to_" + mid
    rtg_path = "%s/%s" % (folder, rtg_name)
    if eal.does_asset_exist(rtg_path):
        eal.delete_asset(rtg_path)
    rtg = eal.duplicate_asset(SAMPLE_RTG, rtg_path)
    c = unreal.IKRetargeterController.get_controller(rtg)
    c.set_ik_rig(T, rig)
    c.set_preview_mesh(T, sk)
    c.assign_ik_rig_to_all_ops(T, rig)  # FK, Run IK Rig and pole vectors each hold their own target rig
    c.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    p = c.create_retarget_pose("Aligned", T)
    c.set_current_retarget_pose(p, T)
    # only the arms: the heroes stand in a different A-pose from the mannequin. Aligning everything twisted the spine into a
    # zig-zag and pre-bent a knee to make up for small offsets in the fitted joints (her head ended up tipped back)
    arms = [b + s_ for b in ("clavicle_", "upperarm_", "lowerarm_", "hand_") for s_ in "lr"]
    c.auto_align_bones(arms, unreal.RetargetAutoAlignMethod.CHAIN_TO_CHAIN, T)
    # hands to the pawn's hands (blend to source 1): guns, the knife and climbing all use the pawn's hand positions
    for k in range(c.get_num_retarget_ops()):
        oc = c.get_op_controller(k)
        if isinstance(oc, unreal.IKRetargetBlendToSourceController):
            st = oc.get_settings()
            ch = list(st.get_editor_property("chains"))
            for x in ch:
                if str(x.get_editor_property("target_chain_name")) in ("LeftArm", "RightArm"):
                    x.set_editor_property("blend_to_source", 1.0)
                    x.set_editor_property("apply_pelvis_offset", 0.0)  # the pawn's hand exactly, not shifted by the pelvis height difference
            st.set_editor_property("chains", ch)
            oc.set_settings(st)
    # the sample's idle is a broad male stance: narrow the feet before the IK solve (as for Ada, RTG_UEFN_to_Ada)
    c.add_retarget_op("/Script/IKRig.IKRetargetStrideWarpingOp")
    k = next(i_ for i_ in range(c.get_num_retarget_ops()) if isinstance(c.get_op_controller(i_), unreal.IKRetargetStrideWarpingController))
    c.move_retarget_op_in_stack(k, c.get_index_of_op_by_name("Run IK Rig"))
    k = next(i_ for i_ in range(c.get_num_retarget_ops()) if isinstance(c.get_op_controller(i_), unreal.IKRetargetStrideWarpingController))
    oc = c.get_op_controller(k)
    st = oc.get_settings()
    st.set_editor_property("warp_splay", SPLAY)
    ch = []
    for n in ("LeftLeg", "RightLeg"):
        x = unreal.RetargetStrideWarpChainSettings()
        x.set_editor_property("target_chain_name", n)
        ch.append(x)
    st.set_editor_property("chain_settings", ch)
    oc.set_settings(st)
    eal.save_asset(rtg_path, only_if_is_dirty=False)
    print(mid, "op rigs", sorted({str(c.get_target_ik_rig_for_op(c.get_op_name(k)).get_name()) for k in range(c.get_num_retarget_ops()) if c.get_target_ik_rig_for_op(c.get_op_name(k))}), flush=True)
    print(mid, "retarget ops", [str(c.get_op_name(k)) for k in range(c.get_num_retarget_ops())], flush=True)
    abp = eal.load_asset(ABP)
    cdo = unreal.get_default_object(abp.generated_class())
    m = cdo.get_editor_property("IKRetargeter_Map")
    m[rtg_name] = rtg
    cdo.set_editor_property("IKRetargeter_Map", m)
    eal.save_asset(ABP, only_if_is_dirty=False)
    # the visual override
    bp_path = "%s/BP_Hero_%s" % (folder, mid)
    if not eal.does_asset_exist(bp_path):
        eal.duplicate_asset(MANNY, bp_path)
    bp = eal.load_asset(bp_path)
    for name, comp in components(bp).items():
        if isinstance(comp, unreal.SkeletalMeshComponent):
            comp.set_editor_property("skeletal_mesh_asset", sk)
            comp.set_editor_property("component_tags", [rtg_name])
            comp.set_editor_property("override_materials", [])
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_asset(bp_path, only_if_is_dirty=False)
    gm = unreal.get_default_object(eal.load_blueprint_class(GM))
    ov = list(gm.get_editor_property("VisualOverrides_Soft"))
    cls_path = "%s.BP_Hero_%s_C" % (bp_path, mid)
    if cls_path not in [x.get_path_name() for x in ov]:
        ov.append(eal.load_blueprint_class(bp_path))
        gm.set_editor_property("VisualOverrides_Soft", ov)
        eal.save_asset(GM, only_if_is_dirty=False)
        ov = list(gm.get_editor_property("VisualOverrides_Soft"))
    print("HERO", mid, "override index", [x.get_path_name() for x in ov].index(cls_path), flush=True)


if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
    raise SystemExit("stop PIE first")
for mid in sys.argv[1:]:
    hero(mid)
