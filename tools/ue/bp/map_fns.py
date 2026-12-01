"""Director side of the map: every frame MapTick writes the player (map u, v, heading), the base and the objective
markers (the fuel cans still lying around, then the relay camp; in NIGHT HUNT the extraction beacon, bp/modes.py) into MPC_Map, which M_Map draws on the minimap and
the full map; MapToggle opens / closes the full map on M.
Map space: u = (UE x / 100 + 490) / 1000, v = (UE y / 100 + 200) / 625 (see tools/ue/make_map.py).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/map_fns.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
MPC = '/Game/Reclaimed/UI/MPC_Map.MPC_Map'


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


V = lambda n: '(Variables|Default|Get%s)' % n  # noqa: E731
U = lambda x: '(/ (+ (/ %s 100.0) 490.0) 1000.0)' % x  # noqa: E731
W = lambda y: '(/ (+ (/ %s 100.0) 200.0) 625.0)' % y  # noqa: E731
SETV = '(Rendering|Material|SetVectorParameterValue :Collection "%s" :ParameterName %%s :ParameterValue %%s)' % MPC
VARS = [('MapOpen', 'bool')]

FNS = {}
FNS['SetMark'] = (['I:int', 'Loc:vector', 'Kind:float'], '''(fn SetMark (I Loc Kind)
  (bind nm (Utilities|String|StringToName (Utilities|String|Append "O" (Utilities|String|ToString(Integer) I))))
  %s)''' % (SETV % ('nm', '(Math|Color|MakeColor :R %s :G %s :B (select (> Kind 0.5) 1.0 0.0) :A Kind)' % (U('(.x Loc)'), W('(.y Loc)')))))
FNS['MarkCan'] = (['I:int'], '''(fn MarkCan (I)
  (bind can (Utilities|Array|Get(acopy) %s I))
  (Utilities|IsValid can
    (:"Is Valid"
      (CallFunction|SetMark :I I :Loc (Transformation|GetActorLocation :self can) :Kind 1.0))
    (:"Is Not Valid"
      (CallFunction|SetMark :I I :Loc (Math|Vector|MakeVector 0.0 0.0 0.0) :Kind 0.0))))''' % V('Cans'))
FNS['MapTick'] = ([], '''(fn MapTick ()
  (CallFunction|QuestTick :Dt (Utilities|Time|GetWorldDeltaSeconds))
  (bind loc (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (bind yaw (Math|Trig|DegreesToRadians (.yaw (Transformation|GetActorRotation :self (Game|GetPlayerController 0)))))
  %s
  (bind bl %s)
  %s
  (bind st %s)
  (bind gm (Variables|Default|GetGameMode))
  (if (!= gm 0)
    (CallFunction|SetMark :I 0 :Loc (Variables|Default|GetExtractLoc) :Kind (select (== gm 2) 2.0 0.0))
    (CallFunction|SetMark :I 1 :Loc loc :Kind 0.0)
    (CallFunction|SetMark :I 2 :Loc loc :Kind 0.0)
    (CallFunction|SetMark :I 3 :Loc loc :Kind 0.0)
    (elif (== st 0)
      (CallFunction|MarkCan :I 0)
      (CallFunction|MarkCan :I 1)
      (CallFunction|MarkCan :I 2)
      (CallFunction|MarkCan :I 3)
      (else
        (CallFunction|SetMark :I 0 :Loc (Transformation|GetActorLocation :self (select (== st 1) %s (select (and (>= %s 1) (<= %s 4)) %s %s))) :Kind (select (< st 3) 2.0 0.0))
        (CallFunction|SetMark :I 1 :Loc loc :Kind 0.0)
        (CallFunction|SetMark :I 2 :Loc loc :Kind 0.0)
        (CallFunction|SetMark :I 3 :Loc loc :Kind 0.0)))))''' % (
    SETV % ('"Ply"', '(Math|Color|MakeColor :R %s :G %s :B yaw :A 0.0)' % (U('(.x loc)'), W('(.y loc)'))),
    V('BaseLoc'),
    SETV % ('"Base"', '(Math|Color|MakeColor :R %s :G %s :B (select %s 1.0 0.0) :A 3.0)' % (U('(.x bl)'), W('(.y bl)'), V('BaseSet'))),
    V('Stage'), V('Generator'), V('Quest'), V('Quest'), V('QuestActor'), V('Radio')))
FNS['MapToggle'] = (['Pressed:bool'], '''(fn MapToggle (Pressed)
  (if Pressed
    (Variables|Default|SetMapOpen (not %s))
    (Class|WBPHUD|ShowMap :self %s :Show %s)))''' % (V('MapOpen'), V('Hud'), V('MapOpen')))


def run():
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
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
            out[name] = str(e)[:700]
    call('compile_blueprint', blueprint=BP)
    return out
