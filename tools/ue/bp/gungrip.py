"""GunAlign for the heroes: the guns are placed every frame at the hero's right hand with the barrel along the aim. The heroes'
hand_r is at the wrist, so with the mannequin's offset (6 cm ahead, 2 cm down) the guns floated above the hands; the grip
now sits 10 cm ahead of the wrist and 6 cm down. Run: python tools/ue/mcpcall.py --script tools/ue/bp/gungrip.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
CODE = '''(fn GunAlign ()
  (bind look (Math|Vector|GetForwardVector (Transformation|GetActorRotation :self (Game|GetPlayerController 0))))
  (bind aim (select (Variables|Default|GetThirdPerson) (Math|Vector|Normalize (Math|Vector|MakeVector (.x look) (.y look) 0.0)) look))
  (bind up (Math|Vector|MakeVector 0.0 0.0 1.0))
  (bind hand (Transformation|GetSocketLocation :self (Variables|Default|GetHeroBody) :InSocketName "hand_r"))
  (bind pistol (== (Variables|Default|GetWeapon) 1))
  (bind grip (+ (+ hand (* aim 10.0)) (* up -6.0)))
  (Transformation|SetActorLocationAndRotation :self (select pistol (Variables|Default|GetGunP) (Variables|Default|GetGunR)) :NewLocation grip :NewRotation (Math|Rotator|MakeRotfromYZ :Y aim :Z up) :bSweep false :bTeleport true))'''


def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + 'GunAlign'}, 'code': CODE}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return {'GunAlign': 'ok'}
