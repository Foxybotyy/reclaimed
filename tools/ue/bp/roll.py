"""The roll (Left Alt): the Game Animation Sample's landing roll (M_Neutral_Jump_F_Land_Roll_Lfoot, copied to
/Game/Reclaimed/Anims/Melee/MM_Roll with root motion on) from the moment of touchdown (1.05 s) to the get-up (2.15 s), on the
FullBody slot. Its root motion carries the character about 3.8 m (the ABP takes root motion from montages), so it moves
like the animation instead of being launched. It replaced the Paragon Kallari evade, which looked stiff on the mannequin.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/roll.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
CODE = '''(fn RollTick (Dt Pressed)
  (Variables|Default|SetRollT (- (Variables|Default|GetRollT) Dt))
  (bind ch (Game|GetPlayerCharacter 0))
  (if (and (and Pressed (<= (Variables|Default|GetRollT) 0.0)) (Movement|IsMovingonGround :self (Actor|GetComponentbyClass :self ch :ComponentClass "/Script/Engine.CharacterMovementComponent")))
    (Variables|Default|SetRollT 1.1)
    (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "/Game/Reclaimed/Anims/Melee/MM_Roll" :SlotNodeName "FullBody" :BlendInTime 0.12 :BlendOutTime 0.25 :InPlayRate 1.1 :LoopCount 1 :BlendOutTriggerTime 1.2 :InTimeToStartMontageAt 1.05)))''' % AI


def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + 'RollTick'}, 'code': CODE}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'RollTick': 'ok'}
