"""First-person arms and the walk default. Run LAST, after guns.py, first_person.py and sprint_stamina.py: these replace
functions those scripts write. First person: FP_Arms (ue_fp_arms.py) is a second mannequin attached to the view camera that
copies the hidden player mesh's pose (leader pose), so the hold, fire, reload and stab clips all show real hands; its head and
leg bones are hidden. Walk: WASD walks; SetWalkDefault runs every frame because the sample's sprint handler clears WantsToWalk
when Shift is released.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/fp_arms.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
INPUT = ('(Utilities|Struct|MakeSPlayerInputState :WantsToSprint_1_840C190D4B23289C5C46E0B5A4C5C936 sp :WantsToWalk_3_78963B154975E3BDE244A3BE438473E3 true '
         ':WantsToStrafe_5_64E842184F7691CD179DFCBA7158A4D9 st :WantsToAim_7_3A4AA0AA4DE529A3B213E68BECD246F8 am :WantsToCrouch_9_47D0791142F36BB93FFD9EA12F96F2B9 cr)')
FN = {}
FN['FindHeroBody']='''(fn FindHeroBody ()
  (bind pawnmesh (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))
  (Variables|Default|SetHeroBody pawnmesh)
  (for a (Actor|GetAttachedActors :self (Game|GetPlayerPawn 0))
    (for c (Actor|GetComponentsByClass :self a :ComponentClass "/Script/Engine.SkeletalMeshComponent")
      (if (Utilities|String|EqualExactly(String) (Utilities|GetObjectName c) "Body")
        (Variables|Default|SetHeroBody c))))
  (for arms (Actor|GetAllActorsWithTag :Tag "fparms")
    (Variables|Default|SetFPArms arms)
    (Transformation|AttachActorToActor :self arms :ParentActor (Variables|Default|GetTPCam) :SocketName "None" :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
    (Transformation|SetActorRelativeLocation :self arms :NewRelativeLocation (Math|Vector|MakeVector -8.0 0.0 -150.0) :bSweep false :bTeleport true)
    (Transformation|SetActorRelativeRotation :self arms :NewRelativeRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw -90.0) :bSweep false :bTeleport true)
    (for c (Actor|GetComponentsByClass :self arms :ComponentClass "/Script/Engine.SkeletalMeshComponent")
      (bind sk (Utilities|Casting|CastToSkeletalMeshComponent c))
      (Components|SkinnedMesh|SetLeaderPoseComponent :self sk :NewLeaderBoneComponent pawnmesh)
      (Components|SkinnedMesh|HideBoneByName :self sk :BoneName "neck_01")
      (Components|SkinnedMesh|HideBoneByName :self sk :BoneName "thigh_l")
      (Components|SkinnedMesh|HideBoneByName :self sk :BoneName "thigh_r")
      (if (not (Variables|Default|GetThirdPerson))
        (Variables|Default|SetHeroBody c)))))'''
# third person: the hold clips have no aim up / down, so the gun stays level in the hands; first person: the arms pitch with the camera
# where the arms sit under the camera for each weapon (the clips are authored for a body, not for the view)
FN['FPPlace'] = '''(fn FPPlace ()
  (CallFunction|FlashTick)
  (bind wp (Variables|Default|GetWeapon))
  (Utilities|IsValid (Variables|Default|GetFPArms)
    (:"Is Valid"
      (Transformation|SetActorRelativeLocation :self (Variables|Default|GetFPArms) :NewRelativeLocation (Math|Vector|MakeVector (select (or (== wp 1) (== wp 2)) -2.0 (select (== wp 3) -6.0 -8.0)) (select (== wp 0) 0.0 (select (== wp 3) 4.0 2.0)) (select (== wp 1) -157.0 (select (== wp 2) -153.0 (select (== wp 3) -146.0 -150.0)))) :bSweep false :bTeleport true))
    (:"Is Not Valid")))'''
FN['KnifeHold'] = '''(fn KnifeHold ()
  (if (== (Variables|Default|GetWeapon) 3)
    (CallFunction|KnifeView))
  (if (and (== (Variables|Default|GetWeapon) 3) (not (Animation|Montage|IsAnyMontagePlaying :self (Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0))))))
    (Animation|Montage|PlaySlotAnimationasDynamicMontage :self (Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0))) :Asset "/Game/Reclaimed/Anims/Melee/MM_Knife_Hold" :SlotNodeName "UpperBody" :BlendInTime 0.15 :BlendOutTime 0.15 :InPlayRate 1.0 :LoopCount 1000)))'''
FN['HeroFade'] = '''(fn HeroFade ()
  (CallFunction|FPPlace)
  (CallFunction|KnifeHold)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind head (+ (Transformation|GetActorLocation :self pawn) (Math|Vector|MakeVector 0.0 0.0 62.0)))
  (bind near (or (not (Variables|Default|GetThirdPerson)) (< (Math|Vector|VectorLength (- (Camera|GetCameraLocation :self (Game|GetPlayerCameraManager 0)) head)) 70.0)))
  (Rendering|SetActorHiddenInGame :self pawn :bNewHidden near)
  (for a (Actor|GetAttachedActors :self pawn)
    (Rendering|SetActorHiddenInGame :self a :bNewHidden near))
  (Utilities|IsValid (Variables|Default|GetKnife)
    (:"Is Valid"
      (Rendering|SetActorHiddenInGame :self (Variables|Default|GetKnife) :bNewHidden (or (!= (Variables|Default|GetWeapon) 3) (and near (Variables|Default|GetThirdPerson))))
      (Utilities|IsValid (Variables|Default|GetFPArms)
      (:"Is Valid"
        (Rendering|SetActorHiddenInGame :self (Variables|Default|GetFPArms) :bNewHidden (Variables|Default|GetThirdPerson)))
      (:"Is Not Valid")))
    (:"Is Not Valid"
      (Utilities|IsValid (Variables|Default|GetFPArms)
      (:"Is Valid"
        (Rendering|SetActorHiddenInGame :self (Variables|Default|GetFPArms) :bNewHidden (Variables|Default|GetThirdPerson)))
      (:"Is Not Valid")))))'''
FN['GunAlign']='''(fn GunAlign ()
  (bind look (Math|Vector|GetForwardVector (Transformation|GetActorRotation :self (Game|GetPlayerController 0))))
  (bind aim (select (Variables|Default|GetThirdPerson) (Math|Vector|Normalize (Math|Vector|MakeVector (.x look) (.y look) 0.0)) look))
  (bind up (Math|Vector|MakeVector 0.0 0.0 1.0))
  (bind right (Math|Vector|Normalize (Math|Vector|MakeVector (* (.y aim) -1.0) (.x aim) 0.0)))
  (bind hand (Transformation|GetSocketLocation :self (Variables|Default|GetHeroBody) :InSocketName "hand_r"))
  (bind pistol (== (Variables|Default|GetWeapon) 1))
  (bind grip (+ (+ hand (* aim 6.0)) (* up -2.0)))
  (Transformation|SetActorLocationAndRotation :self (select pistol (Variables|Default|GetGunP) (Variables|Default|GetGunR)) :NewLocation grip :NewRotation (Math|Rotator|MakeRotfromYZ :Y aim :Z up) :bSweep false :bTeleport true))'''
FN['KnifeView']='''(fn KnifeView ()
  (Transformation|AttachActorToComponent :self (Variables|Default|GetKnife) :Parent (Variables|Default|GetHeroBody) :SocketName "hand_r" :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
  (Transformation|SetActorRelativeLocation :self (Variables|Default|GetKnife) :NewRelativeLocation (Math|Vector|MakeVector -12.5 1.0 -0.9) :bSweep false :bTeleport true)
  (Transformation|SetActorRelativeRotation :self (Variables|Default|GetKnife) :NewRelativeRotation (Math|Rotator|MakeRotator :Roll (select (Variables|Default|GetThirdPerson) 2.9 -13.3) :Pitch (select (Variables|Default|GetThirdPerson) 8.1 22.7) :Yaw (select (Variables|Default|GetThirdPerson) -176.0 171.2)) :bSweep false :bTeleport true))'''
FN['ToggleTP']='''(fn ToggleTP (Pressed)
  (if Pressed
    (Variables|Default|SetThirdPerson (not (Variables|Default|GetThirdPerson)))
    (CallFunction|FindHeroBody)
    (CallFunction|SetStrafe :On (or (or (== (Variables|Default|GetWeapon) 1) (== (Variables|Default|GetWeapon) 2)) (not (Variables|Default|GetThirdPerson))))
    (if (== (Variables|Default|GetWeapon) 3)
      (CallFunction|Equip :W 3))
    (if (Variables|Default|GetThirdPerson)
      (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Game|GetPlayerPawn 0) :BlendTime 0.25 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
      (else
        (CallFunction|UpdateFPCam)
        (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Variables|Default|GetTPCam) :BlendTime 0.25 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)))))'''
FN['Sprint'] = '''(fn Sprint (Dt)
  (CallFunction|SetWalkDefault)
  (Variables|Default|SetStamina 1.0))'''
FN['SetWalkDefault'] = '''(fn SetWalkDefault ()
  (Utilities|Casting|CastToSandboxCharacter_CMC (Game|GetPlayerPawn 0)
    (:then
      (bind (sp wk st am cr) (Utilities|Struct|BreakSPlayerInputState (Class|SandboxCharacterCMC|GetCharacterInputState :self _assandbox_character_cmc)))
      (Class|SandboxCharacterCMC|SetCharacterInputState :self _assandbox_character_cmc :CharacterInputState %s))
    (:CastFailed)))''' % INPUT


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def run():
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    for name in ('SetWalkDefault', 'FPPlace', 'KnifeHold'):
        if name not in have:
            call('add_function_graph', blueprint=BP, graph_name=name)
    if 'FPArms' not in call('list_variables', blueprint=BP):
        call('add_object_variable', blueprint=BP, name='FPArms', object_class='/Script/Engine.Actor')
    for name in ['SetWalkDefault', 'FPPlace', 'KnifeHold', 'FindHeroBody', 'HeroFade', 'GunAlign', 'KnifeView', 'ToggleTP', 'Sprint']:
        call('write_graph_dsl', graph={'refPath': P + name}, code=FN[name])
    call('compile_blueprint', blueprint=BP)
    return {'ok': True}
