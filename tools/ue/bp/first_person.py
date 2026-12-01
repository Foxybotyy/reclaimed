"""First-person view, switched with V (third person is the default). ThirdPersonCam (tag tpcam, spawned by ue_gameplay.py) is the
head camera: UpdateFPCam keeps it at eye height, ahead of the capsule's centre but inside it, at the control rotation. She is hidden in
first person (HeroFade; the pistol hold brings her hand and arm right up against the camera) and strafes so she follows the
view. The weapon is a view model: GunAlign / KnifeView place it relative to the camera, without arms.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/first_person.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'


def V(n):
    return '(Variables|Default|Get%s)' % n


FNS = {}
FNS['ToggleTP'] = (['Pressed:bool'], '''(fn ToggleTP (Pressed)
  (if Pressed
    (CallFunction|FindHeroBody)
    (Variables|Default|SetThirdPerson (not %(tp)s))
    (CallFunction|SetStrafe :On (or (or (== %(w)s 1) (== %(w)s 2)) (not %(tp)s)))
    (if (== %(w)s 3)
      (CallFunction|Equip :W 3))
    (if %(tp)s
      (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Game|GetPlayerPawn 0) :BlendTime 0.25 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
      (else
        (CallFunction|UpdateFPCam)
        (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget %(cam)s :BlendTime 0.25 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)))))''' % {
    'tp': V('ThirdPerson'), 'w': V('Weapon'), 'cam': V('TPCam')})
FNS['UpdateFPCam'] = ([], '''(fn UpdateFPCam ()
  (bind rot (Transformation|GetActorRotation :self (Game|GetPlayerController 0)))
  (bind look (Math|Vector|GetForwardVector rot))
  (bind flat (Math|Vector|Normalize (Math|Vector|MakeVector (.x look) (.y look) 0.0)))
  (bind p (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (Transformation|SetActorLocationAndRotation :self %(cam)s :NewLocation (Math|Vector|MakeVector (+ (.x p) (* (.x flat) 18.0)) (+ (.y p) (* (.y flat) 18.0)) (+ (.z p) 58.0)) :NewRotation rot :bSweep false :bTeleport true))''' % {
    'cam': V('TPCam')})
# the knife in first person: held low and to the right, thrust forward while the swing timer runs
FNS['KnifeView'] = ([], '''(fn KnifeView ()
  (bind rot (Transformation|GetActorRotation :self (Game|GetPlayerController 0)))
  (bind aim (Math|Vector|GetForwardVector rot))
  (bind up (Math|Vector|GetUpVector rot))
  (bind right (Math|Vector|GetRightVector rot))
  (bind ph (/ %(act)s 0.55))
  (bind tv (- (* ph 2.0) 1.0))
  (bind tri (- 1.0 (select (< tv 0.0) (* tv -1.0) tv)))
  (bind th (select (> %(act)s 0.0) tri 0.0))
  (Transformation|SetActorLocationAndRotation :self %(kn)s :NewLocation (+ (+ (Transformation|GetActorLocation :self %(cam)s) (* aim (+ 32.0 (* th 26.0)))) (+ (* right (- 16.0 (* th 10.0))) (* up (+ -14.0 (* th 6.0))))) :NewRotation rot :bSweep false :bTeleport true))''' % {
    'act': V('ActionT'), 'kn': V('Knife'), 'cam': V('TPCam')})


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def run():
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    for name, (params, code) in FNS.items():
        if name not in graphs:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    out = {}
    for name, (params, code) in FNS.items():
        try:
            call('write_graph_dsl', graph={'refPath': P + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:500]
    call('compile_blueprint', blueprint=BP)
    return out
