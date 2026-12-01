"""SetStrafe (called by Equip and ToggleTP): strafe mode with a gun out or in first person, and, with it, the body turns with
the camera (bUseControllerRotationYaw). Without that, standing still with a gun the body caught up with the camera in a
lagging turn-in-place while the aiming upper body already faced the camera, so turning the view swung the torso round on
the hips. Run: python tools/ue/mcpcall.py --script tools/ue/bp/strafe.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
CODE = '''(fn SetStrafe (On)
  (Utilities|Casting|CastToSandboxCharacter_CMC (Game|GetPlayerPawn 0)
    (:then
      (Class|Pawn|SetUseControllerRotationYaw :self _assandbox_character_cmc :bUseControllerRotationYaw On)
      (bind (sp wk st am cr) (Utilities|Struct|BreakSPlayerInputState (Class|SandboxCharacterCMC|GetCharacterInputState :self _assandbox_character_cmc)))
      (Class|SandboxCharacterCMC|SetCharacterInputState :self _assandbox_character_cmc :CharacterInputState (Utilities|Struct|MakeSPlayerInputState :WantsToSprint_1_840C190D4B23289C5C46E0B5A4C5C936 sp :WantsToWalk_3_78963B154975E3BDE244A3BE438473E3 wk :WantsToStrafe_5_64E842184F7691CD179DFCBA7158A4D9 On :WantsToAim_7_3A4AA0AA4DE529A3B213E68BECD246F8 am :WantsToCrouch_9_47D0791142F36BB93FFD9EA12F96F2B9 cr)))
    (:CastFailed)))'''


def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + 'SetStrafe'}, 'code': CODE}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'SetStrafe': 'ok'}
