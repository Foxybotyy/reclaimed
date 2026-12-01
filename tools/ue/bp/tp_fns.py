"""Third-person view on V: the view blends to ThirdPersonCam (spawned by ue_gameplay.py extras, tag tpcam), which
UpdateTPCam keeps over the right shoulder, 3.3 m back, pulled in when a wall is in the way. The body is the template
mannequin until a new character arrives. Run: python tools/ue/mcpcall.py --script tools/ue/bp/tp_fns.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


VARS = [('ThirdPerson', 'bool')]
OBJ = [('TPCam', '/Script/Engine.Actor')]
FNS = {}
FNS['ToggleTP'] = (['Pressed:bool'], '''(fn ToggleTP (Pressed)
  (if Pressed
    (Variables|Default|SetThirdPerson (not (Variables|Default|GetThirdPerson)))
    (if (Variables|Default|GetThirdPerson)
      (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Variables|Default|GetTPCam) :BlendTime 0.35 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
      (else
        (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Game|GetPlayerPawn 0) :BlendTime 0.35 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)))))''')
FNS['UpdateTPCam'] = ([], '''(fn UpdateTPCam ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind rot (Transformation|GetActorRotation :self (Game|GetPlayerController 0)))
  (bind piv (+ (Transformation|GetActorLocation :self pawn) (Math|Vector|MakeVector 0.0 0.0 55.0)))
  (bind want (+ (+ piv (* (Math|Vector|GetForwardVector rot) -330.0)) (* (Math|Vector|GetRightVector rot) 45.0)))
  (bind (hit ok) (Collision|LineTraceByChannel :Start piv :End want :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind ''' + HIT.format('a') + ''' (Collision|BreakHitResult hit))
  (bind pos (select ok (+ la (* na 15.0)) want))
  (Transformation|SetActorLocationAndRotation :self (Variables|Default|GetTPCam) :NewLocation pos :NewRotation rot :bSweep false :bTeleport true))''')


def run():
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    for n, c in OBJ:
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': BP, 'name': n, 'object_class': {'refPath': c}}))
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    for name, (params, code) in FNS.items():
        if name not in graphs:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in FNS.items():
        try:
            call('write_graph_dsl', graph={'refPath': P + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:600]
    call('compile_blueprint', blueprint=BP)
    return out
