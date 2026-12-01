"""Scavengers: armed survivors who hold ground and shoot. They reuse BP_FeralDog's behaviour (bp/dog.py) through a child
Blueprint, BP_Scavenger, tagged "dog" (so the player's guns and melee hit them) and "human" (no finishers, no hordes, and
their hits are gunshots). The look is the Kellan MetaHuman's body, face, hoodie, cargo pants and shoes on leader pose, with
a Lyra rifle in the right hand.
Stages:
  anims    retargets the rifle clips (UEFN, and the UE5 mannequin's death) onto the MetaHuman body: /Game/Reclaimed/Scavengers/Anims
  inplace  takes the walk's and jog's travel off the pelvis (run once after anims; prints the speeds BP uses)
  bp     builds BP_Scavenger (components, mesh offsets, tags, tuning, clips, gunshot sounds)
  spawn  places camps of scavengers on the navmesh away from the start
usage: python tools/ue/uerun.py <absolute path to this file> anims|inplace|bp|spawn"""
import math
import sys

import unreal

eal = unreal.EditorAssetLibrary
DST = "/Game/Reclaimed/Scavengers"
ANIMS = DST + "/Anims"
BODY = "/Game/MetaHumans/Kellan/Male/Medium/NormalWeight/Body/m_med_nrw_body"
UEFN_MESH = "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"
RTG_MH = "/Game/MetaHumans/Common/Common/Rigs/RTG_UEFN_to_Metahuman_nrw"
RTG_UE5 = "/Game/Reclaimed/Anims/RTG_UE5_to_UEFN"
W = "/Game/Reclaimed/Anims/Weapons/"
UEFN_CLIPS = [W + "MF_Rifle_Idle_ADS_UEFN", W + "MF_Rifle_Walk_Fwd_UEFN", W + "MF_Rifle_Jog_Fwd_UEFN", W + "MM_Rifle_Shot",
              W + "MM_HitReact_Front_Med_01_UEFN"]
DEATH = "/Game/Characters/Mannequins/Anims/Death/MM_Death_Front_01"
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"


def ad(p):
    return unreal.EditorAssetLibrary.find_asset_data(p)


def anims():
    if not eal.does_directory_exist(ANIMS):
        eal.make_directory(ANIMS)
    body = eal.load_asset(BODY)
    # the death is on the UE5 mannequin: to UEFN first, then with the rest
    death_uefn = ANIMS + "/MM_Death_Front_01_UEFN"
    if not eal.does_asset_exist(death_uefn):
        manny = eal.load_asset(MANNY) if eal.does_asset_exist(MANNY) else eal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny")
        unreal.IKRetargetBatchOperation.duplicate_and_retarget([ad(DEATH)], manny, eal.load_asset(UEFN_MESH), eal.load_asset(RTG_UE5),
                                                               "", "", "", "_UEFN", ANIMS, False, True, True)
    src = [ad(p) for p in UEFN_CLIPS + [death_uefn]]
    out = unreal.IKRetargetBatchOperation.duplicate_and_retarget(src, eal.load_asset(UEFN_MESH), body, eal.load_asset(RTG_MH),
                                                                 "", "", "", "_MH", ANIMS, False, True, True)
    for d in out:
        seq = d.get_asset() if hasattr(d, "get_asset") else d
        if isinstance(seq, unreal.AnimSequence):
            seq.set_editor_property("force_root_lock", True)
            eal.save_loaded_asset(seq, False)
    print("retargeted", [str(d.asset_name) if hasattr(d, "asset_name") else d.get_name() for d in out], flush=True)


def inplace(seq):
    """the walk and jog carry their travel on the pelvis (+Y, the MetaHuman's forward), not on the root: take the straight-line
    drift out so the body stays over the actor, and return the speed it represented (cm/s)"""
    lib = unreal.AnimationLibrary
    n = lib.get_num_frames(seq)
    L = seq.get_play_length()
    keys = [lib.get_bone_pose_for_frame(seq, "pelvis", f, False) for f in range(n + 1)]
    dy = keys[-1].translation.y - keys[0].translation.y
    dx = keys[-1].translation.x - keys[0].translation.x
    if abs(dy) < 20:
        return 0.0
    pos, rot, sca = [], [], []
    for f, k in enumerate(keys):
        u = f / n
        t = k.translation
        pos.append(unreal.Vector(t.x - dx * u, t.y - dy * u, t.z))
        rot.append(k.rotation)
        sca.append(k.scale3d)
    c = seq.controller
    c.open_bracket("in place", False)
    c.set_bone_track_keys("pelvis", pos, rot, sca, False)
    c.close_bracket(False)
    eal.save_loaded_asset(seq, False)
    return math.hypot(dx, dy) / L


PARENT = "/Game/Reclaimed/Blueprints/BP_FeralDog"
BPPATH = DST + "/BP_Scavenger"
KELLAN = "/Game/MetaHumans/Kellan/BP_Kellan"
GZ = 92.0  # the actor rides at hip height, like the zombies (the player's shots aim at actor + 45 cm)
# the clip in each of BP_FeralDog's animation slots: 0 idle, 1 walk, 2 run, 3-4 unused, 5 hit, 6 death, 7 groan, 8 standing in a
# chase, 9 attack (the shot), 10-12 the zombies' finisher victims (never used: scavengers get no finishers)
SLOTS = ["MF_Rifle_Idle_ADS_UEFN_MH", "MF_Rifle_Walk_Fwd_UEFN_MH", "MF_Rifle_Jog_Fwd_UEFN_MH", "MM_Rifle_Shot_MH", "MM_Rifle_Shot_MH",
         "MM_HitReact_Front_Med_01_UEFN_MH", "MM_Death_Front_01_UEFN_MH", "MF_Rifle_Idle_ADS_UEFN_MH", "MF_Rifle_Idle_ADS_UEFN_MH",
         "MM_Rifle_Shot_MH", "MF_Rifle_Idle_ADS_UEFN_MH", "MF_Rifle_Idle_ADS_UEFN_MH", "MF_Rifle_Idle_ADS_UEFN_MH"]
# they hold a 9 m ring round the player and fire every 2.2 s from up to 15 m with a clear line; the shot lands just after the sound.
# A camp of three takes about 45 s to kill a player who stands in the open (full-speed test, 2026-11-08: 1.6 s / 6% / 75% was 11 s)
TUNE = dict(AggroR=2400.0, GiveUpR=4500.0, ChaseSpd=420.0, TrotSpd=260.0, WalkSpd=170.0, ReachR=1500.0, BiteAmt=0.04, BiteR=1700.0,
            AtkTime=2.2, AtkLock=1.95, BiteHi=2.18, BiteLo=1.9, RingR=900.0, ClipRun=593.0, ClipWalk=290.0, PushDist=12.0, GroundZ=GZ,
            MaxHP=1.4, CrowdSpd=200.0, RunAbove=300.0, RespawnT=300.0, GroanEvery=0.0)
# right hand grip of the Lyra rifle on the MetaHuman hand_r (cm / degrees, relative to the bone)
GRIP_LOC = unreal.Vector(-10.0, 2.0, 2.0)
GRIP_ROT = unreal.Rotator(roll=0.0, pitch=0.0, yaw=90.0)

sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem) if hasattr(unreal, "SubobjectDataSubsystem") else None
SDL = unreal.SubobjectDataBlueprintFunctionLibrary


def handles(bp):
    out = []
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        d = SDL.get_data(h)
        out.append((h, SDL.get_object(d), SDL.get_variable_name(d)))
    return out


def kellan_parts():
    """Kellan's component templates by name: the meshes and grooms to copy"""
    parts = {}
    for h, o, n in handles(eal.load_asset(KELLAN)):
        parts.setdefault(str(n), o)
    return parts


def rifle_mesh():
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():
        if a.get_actor_label() == "Gun_gunr":
            return a.get_component_by_class(unreal.SkeletalMeshComponent).get_editor_property("skeletal_mesh_asset")
    raise RuntimeError("no Gun_gunr in the level")


def bp():
    if not eal.does_asset_exist(BPPATH):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", eal.load_blueprint_class(PARENT))
        unreal.AssetToolsHelpers.get_asset_tools().create_asset("BP_Scavenger", DST, unreal.Blueprint, f)
    b = eal.load_asset(BPPATH)
    hs = handles(b)
    have = {str(n) for h, o, n in hs}
    body_h = [h for h, o, n in hs if isinstance(o, unreal.SkeletalMeshComponent)][0]
    # the Body is BP_FeralDog's own component: what the subobject tools hand back for it is the parent's template, so
    # changing it here would turn every wolf into Kellan. The body mesh and offset go on each placed actor (spawn / dress).
    k = kellan_parts()

    def add(name, cls, parent_h):
        if name in have:
            return [h for h, o, n in handles(b) if str(n) == name][0]
        p = unreal.AddNewSubobjectParams(parent_handle=parent_h, new_class=cls, blueprint_context=b)
        h, fail = sds.add_new_subobject(p)
        sds.rename_subobject(h, name)
        return h

    face_h = None
    for name in ("Face", "Torso", "Legs", "Feet"):
        h = add(name, unreal.SkeletalMeshComponent, body_h)
        o = SDL.get_object(SDL.get_data(h))
        src = k[name]
        o.set_skeletal_mesh_asset(src.get_editor_property("skeletal_mesh_asset"))
        for i, m in enumerate(src.get_materials()):
            o.set_material(i, m)
        o.set_editor_property("component_tags", ["follow"])
        o.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
        if name == "Torso":
            o.set_editor_property("disable_cloth_simulation", True)  # the hoodie is cloth: fifteen of them simulating is a waste
        if name == "Face":
            face_h = h
    for name in ("Hair", "Beard", "Eyebrows"):
        if name not in k:
            continue
        h = add(name, unreal.GroomComponent, face_h)
        o = SDL.get_object(SDL.get_data(h))
        src = k[name]
        for prop in ("groom_asset", "binding_asset"):
            o.set_editor_property(prop, src.get_editor_property(prop))
    h = add("Rifle", unreal.SkeletalMeshComponent, body_h)
    o = SDL.get_object(SDL.get_data(h))
    o.set_skeletal_mesh_asset(rifle_mesh())
    o.set_editor_property("component_tags", ["grip"])
    o.set_editor_property("relative_location", GRIP_LOC)
    o.set_editor_property("relative_rotation", GRIP_ROT)
    o.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    unreal.BlueprintEditorLibrary.compile_blueprint(b)
    cdo = unreal.get_default_object(eal.load_blueprint_class(BPPATH))
    for kk, v in TUNE.items():
        cdo.set_editor_property(kk, v)
    cdo.set_editor_property("Anims", [eal.load_asset(ANIMS + "/" + n) for n in SLOTS])
    fire = eal.load_asset("/Game/Audio/Sounds/Weapons/Rifle/MSS_Weapons_Rifle_Fire")
    cdo.set_editor_property("SndAttack", [fire])
    for r in ("SndPain", "SndIdle", "SndAlert", "SndDeath", "Barks"):
        cdo.set_editor_property(r, [])
    cdo.set_editor_property("tags", ["reclaimed", "dog", "human"])
    unreal.BlueprintEditorLibrary.compile_blueprint(b)
    eal.save_asset(BPPATH, only_if_is_dirty=False)
    print("BP_Scavenger", [str(n) for h, o, n in handles(b)], flush=True)


def dress(a):
    """the placed scavenger's own Body (an instance override, like the zombies')"""
    m = a.get_component_by_class(unreal.SkeletalMeshComponent)
    m.set_skeletal_mesh_asset(eal.load_asset(BODY))
    m.set_relative_location_and_rotation(unreal.Vector(0, 0, -GZ), unreal.Rotator(0, 0, -90), False, True)
    m.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)


def spawn(camps=5, per=3, seed=31):
    """camps on open, navigable street ground 50-150 m from the player start and 40 m apart, away from the zombie groups"""
    import random
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    nav = unreal.NavigationSystemV1
    for a in eas.get_all_level_actors():
        if "human" in [str(t) for t in a.tags] and a.get_class().get_name().startswith("BP_Scavenger"):
            eas.destroy_actor(a)
    start = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.PlayerStart)][0].get_actor_location()
    zombies = [a.get_actor_location() for a in eas.get_all_level_actors() if "zombie" in [str(t) for t in a.tags]]
    rng = random.Random(seed)
    cls = eal.load_blueprint_class(BPPATH)
    T1 = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1

    def floor(x, y, z):
        h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, z + 150), unreal.Vector(x, y, z - 200), T1, False, [], unreal.DrawDebugTrace.NONE, True)
        t = h.to_tuple() if h else None
        return None if (not t or not t[0] or t[1]) else t[4].z

    centres, placed, tries = [], 0, 0
    while len(centres) < camps and tries < 400:
        tries += 1
        p = nav.get_random_reachable_point_in_radius(world, start, 15000.0)
        if p is None:
            continue
        d = (p - start).length()
        if d < 5000 or any((p - c).length() < 4000 for c in centres) or any((p - z).length() < 1500 for z in zombies):
            continue
        centres.append(p)
        for k in range(per):
            q = nav.get_random_reachable_point_in_radius(world, p, 350.0) or p
            f = floor(q.x, q.y, q.z)
            if f is None:
                continue
            a = eas.spawn_actor_from_class(cls, unreal.Vector(q.x, q.y, f + GZ), unreal.Rotator(0, 0, rng.uniform(0, 360)))
            a.tags = ["reclaimed", "g:scavengers", "dog", "human"]
            a.set_folder_path("Gameplay/Scavengers")
            a.set_actor_label("Scavenger_%d_%d" % (len(centres), k))
            dress(a)
            placed += 1
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    print("scavengers", placed, "camps", [(round(c.x), round(c.y), round((c - start).length())) for c in centres], flush=True)


def clip_speed(seq):
    """cm/s the clip's root travels (the walk and jog carry root motion; it is locked, so the actor's speed must match)"""
    n = seq.get_editor_property("number_of_sampled_keys") if False else None
    L = seq.get_play_length()
    lib = unreal.AnimationLibrary
    a = lib.get_bone_pose_for_time(seq, "root", 0.0, False)
    b = lib.get_bone_pose_for_time(seq, "root", L, False)
    d = b.translation - a.translation
    return math.hypot(d.x, d.y) / L if L > 0 else 0.0


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "anims"
    if stage == "anims":
        anims()
    if stage == "inplace":
        for n in ("MF_Rifle_Walk_Fwd_UEFN_MH", "MF_Rifle_Jog_Fwd_UEFN_MH"):
            print("inplace", n, round(inplace(eal.load_asset(ANIMS + "/" + n)), 1), flush=True)
    if stage == "bp":
        bp()
    if stage == "spawn":
        spawn()
    if stage == "speeds":
        for n in eal.list_assets(ANIMS, recursive=False, include_folder=False):
            s = eal.load_asset(n)
            if isinstance(s, unreal.AnimSequence):
                print("speed", s.get_name(), round(s.get_play_length(), 2), round(clip_speed(s), 1), s.get_skeleton().get_name(), flush=True)
