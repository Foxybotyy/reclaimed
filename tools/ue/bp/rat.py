"""BP_Rat: scurries between spots around its rubbish pile, freezes now and then, and bolts squeaking when the player
comes within 4.5 m; once it has run off it hides for a while and comes back home.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/rat.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_Rat.BP_Rat'}
P = '/Game/Reclaimed/Blueprints/BP_Rat.BP_Rat:'


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


V = lambda n: '(Variables|Default|Get%s)' % n  # noqa: E731
VARS = [('Home', 'vector'), ('Goal', 'vector'), ('Speed', 'float'), ('Wait', 'float'), ('Fleeing', 'bool'), ('Gone', 'bool'), ('Phase', 'float')]
OBJ = [('Squeaks', '/Script/Engine.SoundBase')]
FLAT = lambda v: '(Math|Vector|MakeVector (.x %s) (.y %s) 0.0)' % (v, v)  # noqa: E731

EVENTS = '''(event EventBeginPlay
  (Variables|Default|SetHome (Transformation|GetActorLocation :self self))
  (Variables|Default|SetGoal (Transformation|GetActorLocation :self self))
  (Variables|Default|SetWait (Math|Random|RandomFloatinRange :Min 0.5 :Max 3.0))
  (Variables|Default|SetSpeed 150.0))

(event EventTick (DeltaSeconds)
  (Utilities|IsValid (Game|GetPlayerPawn 0)
    (:"Is Valid"
      (CallFunction|Think :Dt DeltaSeconds)
      (CallFunction|Step :Dt DeltaSeconds))
    (:"Is Not Valid")))'''

FNS = {}
# decide what to do next
FNS['Think'] = (['Dt:float'], '''(fn Think (Dt)
  (bind me (Transformation|GetActorLocation :self self))
  (bind pl (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (Variables|Default|SetWait (- %s Dt))
  (if (and (and (< (Math|Vector|Distance(Vector) me pl) 450.0) (not %s)) (not %s))
    (Variables|Default|SetFleeing true)
    (Variables|Default|SetWait 0.0)
    (Variables|Default|SetSpeed 520.0)
    (Variables|Default|SetGoal (+ me (+ (* (Math|Vector|Normalize %s) 900.0) (* (Math|Random|RandomUnitVector) 250.0))))
    (Audio|PlaySoundatLocation :Sound (Utilities|Array|Get(acopy) %s (Math|Random|RandomIntegerinRange :Min 0 :Max 3)) :Location me :VolumeMultiplier 0.8 :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.9 :Max 1.2))
    (elif (and %s (<= %s 0.0))
      (Variables|Default|SetGone false)
      (Variables|Default|SetFleeing false)
      (Transformation|SetActorLocation :self self :NewLocation %s :bSweep false :bTeleport true)
      (Rendering|SetActorHiddenInGame :self self :bNewHidden false)
      (elif (and (< (Math|Vector|Distance(Vector) %s %s) 25.0) (<= %s 0.0))
        (if %s
          (Variables|Default|SetGone true)
          (Rendering|SetActorHiddenInGame :self self :bNewHidden true)
          (Variables|Default|SetWait (Math|Random|RandomFloatinRange :Min 25.0 :Max 60.0))
          (else
            (Variables|Default|SetWait (select (< (Math|Random|RandomFloat) 0.4) (Math|Random|RandomFloatinRange :Min 1.5 :Max 5.0) 0.0))
            (Variables|Default|SetSpeed (Math|Random|RandomFloatinRange :Min 90.0 :Max 200.0))
            (Variables|Default|SetGoal (+ %s (* %s (Math|Random|RandomFloatinRange :Min 40.0 :Max 380.0))))))))))''' % (
    V('Wait'), V('Fleeing'), V('Gone'), FLAT('(- me pl)'), V('Squeaks'),
    V('Gone'), V('Wait'), V('Home'),
    FLAT('me'), FLAT(V('Goal')), V('Wait'),
    V('Fleeing'),
    V('Home'), FLAT('(Math|Random|RandomUnitVector)')))
# scurry towards the goal with a quick little bob, facing where it runs
FNS['Step'] = (['Dt:float'], '''(fn Step (Dt)
  (if (and (<= %s 0.0) (not %s))
    (bind me (Transformation|GetActorLocation :self self))
    (bind d (Math|Vector|Normalize %s))
    (Variables|Default|SetPhase (+ %s (* Dt 28.0)))
    (Transformation|SetActorLocationAndRotation :self self :NewLocation (+ (+ me (* d (* %s Dt))) (Math|Vector|MakeVector 0.0 0.0 0.0)) :NewRotation (Math|Rotator|MakeRotfromX d) :bSweep false :bTeleport false)))''' % (
    V("Wait"), V("Gone"), FLAT("(- %s me)" % V("Goal")), V("Phase"), V("Speed")))


def run():
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    for n, c in OBJ:
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': BP, 'name': n, 'object_class': {'refPath': c}, 'container_type': 'ARRAY'}))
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
    try:
        call('write_graph_dsl', graph={'refPath': P + 'EventGraph'}, code=EVENTS)
        out['events'] = 'ok'
    except Exception as e:  # noqa: BLE001
        out['events'] = str(e)[:600]
    call('compile_blueprint', blueprint=BP)
    return out
