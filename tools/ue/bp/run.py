"""SetWalkDefault (every frame, from Sprint): walk by default, and holding Left Shift jogs (the sample's run). The sample's own
sprint was what Shift gave before: its fastest gait, which looked far too fast on the heroes. Sprint is never set now.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/run.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
CODE = '''(fn SetWalkDefault ()
  (Utilities|Casting|CastToSandboxCharacter_CMC (Game|GetPlayerPawn 0)
    (:then
      (bind (sp wk st am cr) (Utilities|Struct|BreakSPlayerInputState (Class|SandboxCharacterCMC|GetCharacterInputState :self _assandbox_character_cmc)))
      (bind jog (Game|Player|IsInputKeyDown :self (Game|GetPlayerController 0) :Key "LeftShift"))
      (Class|SandboxCharacterCMC|SetCharacterInputState :self _assandbox_character_cmc :CharacterInputState (Utilities|Struct|MakeSPlayerInputState :WantsToSprint_1_840C190D4B23289C5C46E0B5A4C5C936 false :WantsToWalk_3_78963B154975E3BDE244A3BE438473E3 (not jog) :WantsToStrafe_5_64E842184F7691CD179DFCBA7158A4D9 st :WantsToAim_7_3A4AA0AA4DE529A3B213E68BECD246F8 am :WantsToCrouch_9_47D0791142F36BB93FFD9EA12F96F2B9 cr)))
    (:CastFailed)))'''


def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + 'SetWalkDefault'}, 'code': CODE}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'SetWalkDefault': 'ok'}
