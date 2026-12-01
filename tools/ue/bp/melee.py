"""MeleeHit (left click, knife or fists): the knife combo is the Paragon Kallari dagger attacks (Attack_Melee_A/B/C_UEFN,
retargeted by ue_melee_anims.py): an overhead slash, a low backhand and a wide sweep, at 1.15x. The authored MM_Stab_* were
straight-arm jabs that read as punches with a knife (user, 2026-11-09). Fists keep MM_Punch_A/B/C. Hits as before: dogs and
zombies in front within 2.6 m take 0.5 (knife) / 0.34 (fists).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/melee.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
M = '/Game/Reclaimed/Anims/Melee/'


def slot(clip, rate):
    return ('(Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "%s%s" :SlotNodeName "UpperBody" '
            ':BlendInTime 0.08 :BlendOutTime 0.25 :InPlayRate %s :LoopCount 1)' % (AI, M, clip, rate))


CODE = '''(fn MeleeHit ()
  (Variables|Default|SetCombo (select (>= (Variables|Default|GetCombo) 2) 0 (+ (Variables|Default|GetCombo) 1)))
  (bind c (Variables|Default|GetCombo))
  (if (== (Variables|Default|GetWeapon) 3)
    (if (== c 0)
      %(ka)s
      (elif (== c 1)
        %(kb)s
        (else
          %(kc)s)))
    (elif (== c 0)
      %(pa)s
      (elif (== c 1)
        %(pb)s
        (else
          %(pc)s))))
  (bind pawn (Game|GetPlayerPawn 0))
  (bind pl (Transformation|GetActorLocation :self pawn))
  (bind pf (Transformation|GetActorForwardVector :self pawn))
  (for dog (Actor|GetAllActorswithTag :Tag "dog")
    (bind rel (- (Transformation|GetActorLocation :self dog) pl))
    (bind dir (Math|Vector|Normalize (Math|Vector|MakeVector (.x rel) (.y rel) 0.0)))
    (if (and (< (Math|Vector|VectorLength rel) 260.0) (> (Math|Vector|DotProduct :A pf :B dir) 0.5))
      (Utilities|Casting|CastToBP_FeralDog dog
        (:then
          (Class|BPFeralDog|TakeHit :self _asbp_feral_dog :Damage (select (== (Variables|Default|GetWeapon) 3) 0.5 0.34)))
        (:CastFailed)))))''' % {
    'ka': slot('Attack_Melee_A_UEFN', 1.15), 'kb': slot('Attack_Melee_B_UEFN', 1.15), 'kc': slot('Attack_Melee_C_UEFN', 1.15),
    'pa': slot('MM_Punch_A', 1.0), 'pb': slot('MM_Punch_B', 1.0), 'pc': slot('MM_Punch_C', 1.0)}


def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + 'MeleeHit'}, 'code': CODE}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'MeleeHit': 'ok'}
