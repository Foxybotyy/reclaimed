"""True first person with Ada (2026-11-09). The mannequin FP_Arms are gone (FindHeroBody, bp/hero_body.py, no longer attaches
them), so in first person the gun rode Ada's hidden hand and floated with nothing holding it. Now first person shows Ada's own
body, with her head hidden: the Face component and its grooms are set hidden in game (SetHiddenInGame, not visibility, so the
peach fuzz that ue_heroine_fuzz.py turned off stays off). The guns (bp/aim.py GunAlign) and the knife already ride her
right hand, so her own arms hold them. Third person is unchanged: she is hidden only when the camera is inside 70 cm of
her head. The knife uses her third-person grip in both views.
Run after bp/fp_arms.py / bp/aim.py: python tools/ue/mcpcall.py --script tools/ue/bp/fp_body.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
FN = {}
FN['HeroFade'] = '''(fn HeroFade ()
  (CallFunction|FPPlace)
  (CallFunction|KnifeHold)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind tp (Variables|Default|GetThirdPerson))
  (bind head (+ (Transformation|GetActorLocation :self pawn) (Math|Vector|MakeVector 0.0 0.0 62.0)))
  (bind near (and tp (< (Math|Vector|VectorLength (- (Camera|GetCameraLocation :self (Game|GetPlayerCameraManager 0)) head)) 70.0)))
  (Rendering|SetActorHiddenInGame :self pawn :bNewHidden near)
  (for a (Actor|GetAttachedActors :self pawn)
    (Rendering|SetActorHiddenInGame :self a :bNewHidden near)
    (for c (Actor|GetComponentsByClass :self a :ComponentClass "/Script/Engine.SkeletalMeshComponent")
      (if (Utilities|String|EqualExactly(String) (Utilities|GetObjectName c) "Face")
        (Development|SetHiddeninGame :self c :NewHidden (not tp) :bPropagateToChildren true))))
  (Utilities|IsValid (Variables|Default|GetKnife)
    (:"Is Valid"
      (Rendering|SetActorHiddenInGame :self (Variables|Default|GetKnife) :bNewHidden (or (!= (Variables|Default|GetWeapon) 3) near)))
    (:"Is Not Valid")))'''
FN['KnifeView'] = '''(fn KnifeView ()
  (Transformation|AttachActorToComponent :self (Variables|Default|GetKnife) :Parent (Variables|Default|GetHeroBody) :SocketName "hand_r" :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
  (Transformation|SetActorRelativeLocation :self (Variables|Default|GetKnife) :NewRelativeLocation (Math|Vector|MakeVector -8.5 3.0 -2.0) :bSweep false :bTeleport true)
  (Transformation|SetActorRelativeRotation :self (Variables|Default|GetKnife) :NewRelativeRotation (Math|Rotator|MakeRotator :Roll 2.9 :Pitch 8.1 :Yaw -176.0) :bSweep false :bTeleport true))'''


def run():
    for n, code in FN.items():
        execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + n}, 'code': code}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'fp_body': 'ok'}
