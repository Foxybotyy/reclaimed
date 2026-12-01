"""FindHeroBody: the skeletal mesh the guns, knife and finisher poses follow. A picked hero (bp/home.py ApplyHero) rides on
the pawn's VisualOverride child actor, whose mesh component is called "Manny" (the Game Animation Sample's retarget setup);
the MetaHuman heroine's was "Body". Either wins over the pawn's own (hidden) mannequin mesh.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/hero_body.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
CODE = '''(fn FindHeroBody ()
  (Variables|Default|SetHeroBody (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))
  (for a (Actor|GetAttachedActors :self (Game|GetPlayerPawn 0))
    (for c (Actor|GetComponentsByClass :self a :ComponentClass "/Script/Engine.SkeletalMeshComponent")
      (if (or (or (Utilities|String|EqualExactly(String) (Utilities|GetObjectName c) "Body") (Utilities|String|EqualExactly(String) (Utilities|GetObjectName c) "Manny")) (Utilities|String|EqualExactly(String) (Utilities|GetObjectName c) "SkeletalMesh"))
        (Variables|Default|SetHeroBody c)))))'''


def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + 'FindHeroBody'}, 'code': CODE}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'FindHeroBody': 'ok'}
