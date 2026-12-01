"""Director fixes for the Game Animation Sample character. Sprint: stamina drains while she is really sprinting (over
5.5 m/s; her run is 5 m/s) and refills otherwise; when it runs out the sample's sprint request is cleared, so she drops
to a run until Shift is pressed again. HeroFade: hides the heroine when the camera is pressed against her (looking
up, or backed into a wall), which otherwise fills the screen with the inside of her head.
FinishEnding no longer turns ThirdPerson off (FindTarget / LootTick use it for their ranges).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/sprint_stamina.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
INPUT = ('(Utilities|Struct|MakeSPlayerInputState :WantsToSprint_1_840C190D4B23289C5C46E0B5A4C5C936 false :WantsToWalk_3_78963B154975E3BDE244A3BE438473E3 wk '
         ':WantsToStrafe_5_64E842184F7691CD179DFCBA7158A4D9 st :WantsToAim_7_3A4AA0AA4DE529A3B213E68BECD246F8 am :WantsToCrouch_9_47D0791142F36BB93FFD9EA12F96F2B9 cr)')
FNS = {}
FNS['Sprint'] = (['Dt:float'], '''(fn Sprint (Dt)
  (bind sprinting (> (Math|Vector|VectorLengthXY (Transformation|GetVelocity :self (Game|GetPlayerPawn 0))) 550.0))
  (bind s (select sprinting (- (Variables|Default|GetStamina) (* Dt 0.16)) (+ (Variables|Default|GetStamina) (* Dt 0.15))))
  (Variables|Default|SetStamina (select (< s 0.0) 0.0 (select (> s 1.0) 1.0 s)))
  (Class|WBPHUD|SetStamina :self (Variables|Default|GetHud) :V (Variables|Default|GetStamina))
  (if (and sprinting (<= (Variables|Default|GetStamina) 0.02))
    (CallFunction|StopSprint)))''')
FNS['StopSprint'] = ([], '''(fn StopSprint ()
  (Utilities|Casting|CastToSandboxCharacter_CMC (Game|GetPlayerPawn 0)
    (:then
      (bind (sp wk st am cr) (Utilities|Struct|BreakSPlayerInputState (Class|SandboxCharacterCMC|GetCharacterInputState :self _assandbox_character_cmc)))
      (Class|SandboxCharacterCMC|SetCharacterInputState :self _assandbox_character_cmc :CharacterInputState %s))
    (:CastFailed)))''' % INPUT)
FNS['HeroFade'] = ([], '''(fn HeroFade ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind head (+ (Transformation|GetActorLocation :self pawn) (Math|Vector|MakeVector 0.0 0.0 62.0)))
  (bind near (or (not (Variables|Default|GetThirdPerson)) (< (Math|Vector|VectorLength (- (Camera|GetCameraLocation :self (Game|GetPlayerCameraManager 0)) head)) 70.0)))
  (Rendering|SetActorHiddenInGame :self pawn :bNewHidden near)
  (for a (Actor|GetAttachedActors :self pawn)
    (Rendering|SetActorHiddenInGame :self a :bNewHidden near)))''')
FNS['FinishEnding'] = ([], '''(fn FinishEnding ()
  (bind pc (Game|GetPlayerController 0))
  (bind pawn (Game|GetPlayerPawn 0))
  (Variables|Default|SetStage 4)
  (Class|WBPHUD|HideEnding :self (Variables|Default|GetHud))
  (if (Variables|Default|GetThirdPerson)
    (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget pawn :BlendTime 1.5 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
    (else
      (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget (Variables|Default|GetTPCam) :BlendTime 1.5 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)))
  (Input|EnableInput :self pawn :PlayerController pc)
  (CallFunction|UpdateObjective))''')


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def run():
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    out = {}
    for name, (params, code) in FNS.items():
        if name not in have:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in FNS.items():
        call('write_graph_dsl', graph={'refPath': P + name}, code=code)
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    return out
