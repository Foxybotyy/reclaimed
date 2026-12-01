"""ODM gear (Attack on Titan style): hold Q / R to fire and hold the left / right hook at the crosshair (70 m), Space
while hooked burns gas to reel in towards the hooks, WASD steers in the air. Each hook is an inextensible rope (a
pendulum: the outward velocity is cancelled and drift past the rope length is pulled back), speed is capped, gas
refills on the ground (OdmTestHold / OdmTestBoost hold the hooks / gas for scripted tests). Cables are thin cylinders (actors tagged odml / odmr, spawned by tools/ue/ue_odm.py) stretched
from the hips to the hook. Run: python tools/ue/mcpcall.py --script tools/ue/bp/odm.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'
CMC = '(Actor|GetComponentbyClass :self pawn :ComponentClass "/Script/Engine.CharacterMovementComponent")'
RANGE, BOOST, LIFT, STEER, REEL, VMAX, GAS_USE, GAS_REGEN = 7000.0, 3200.0, 450.0, 1100.0, 450.0, 4500.0, 0.09, 0.12


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def dot(a, b):
    return '(+ (+ (* (.x {0}) (.x {1})) (* (.y {0}) (.y {1}))) (* (.z {0}) (.z {1})))'.format(a, b)


def V(n):
    return '(Variables|Default|Get%s)' % n


ZERO = '(Math|Vector|MakeVector 0.0 0.0 0.0)'
VARS = [('HookLOn', 'bool'), ('HookROn', 'bool'), ('HookL', 'vector'), ('HookR', 'vector'), ('LenL', 'float'),
        ('LenR', 'float'), ('Gas', 'float'), ('OdmTestHold', 'bool'),
        ('OdmTestBoost', 'bool')]
OBJ = [('CableL', '/Script/Engine.Actor'), ('CableR', '/Script/Engine.Actor')]
FNS = {}
# fire one hook along the view: hit -> anchor it with the current distance as rope length
FNS['FireHook'] = (['Side:int', 'Eye:vector', 'Dir:vector'], '''(fn FireHook (Side Eye Dir)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind (hit ok) (Collision|LineTraceByChannel :Start Eye :End (+ Eye (* Dir %(RANGE)s)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind %(HIT)s (Collision|BreakHitResult hit))
  (bind d (Math|Vector|VectorLength (- (Transformation|GetActorLocation :self pawn) la)))
  (if ok
    (if (== Side 0)
      (Variables|Default|SetHookL la)
      (Variables|Default|SetLenL d)
      (Variables|Default|SetHookLOn true)
      (else
        (Variables|Default|SetHookR la)
        (Variables|Default|SetLenR d)
        (Variables|Default|SetHookROn true)))))''' % {'RANGE': RANGE, 'HIT': HIT.format('a')})
FNS['OdmTick'] = (['Dt:float', 'LDown:bool', 'RDown:bool', 'LPress:bool', 'RPress:bool', 'Boost:bool'], '''(fn OdmTick (Dt LDown RDown LPress RPress Boost)
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind eye (Camera|GetCameraLocation :self cm))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (if LPress
    (CallFunction|FireHook :Side 0 :Eye eye :Dir fwd))
  (if RPress
    (CallFunction|FireHook :Side 1 :Eye eye :Dir fwd))
  (if (not (or LDown %(test)s))
    (Variables|Default|SetHookLOn false))
  (if (not (or RDown %(test)s))
    (Variables|Default|SetHookROn false))
  (CallFunction|OdmPhysics :Dt Dt :Boost (or Boost %(boost)s))
  (CallFunction|OdmCables))''' % {'test': V('OdmTestHold'), 'boost': V('OdmTestBoost')})
FNS['OdmSetTest'] = (['On:bool'], '''(fn OdmSetTest (On)
  (Variables|Default|SetOdmTestHold On))''')
FNS['OdmSetTestBoost'] = (['On:bool'], '''(fn OdmSetTestBoost (On)
  (Variables|Default|SetOdmTestBoost On))''')
FNS['OdmPhysics'] = (['Dt:float', 'Boost:bool'], '''(fn OdmPhysics (Dt Boost)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind lon %(lon)s)
  (bind ron %(ron)s)
  (bind any (or lon ron))
  (bind p (Transformation|GetActorLocation :self pawn))
  (bind v (Transformation|GetVelocity :self pawn))
  (bind hl %(hl)s)
  (bind hr %(hr)s)
  (bind tgt (select (and lon ron) (* (+ hl hr) 0.5) (select lon hl hr)))
  (bind gasOk (and (and Boost any) (> %(gas)s 0.0)))
  (bind toT (Math|Vector|Normalize (- tgt p)))
  (bind inp (Pawn|Input|GetLastMovementInputVector :self pawn))
  (bind v1 (+ (+ v (* inp (* %(STEER)s Dt))) (select gasOk (+ (* toT (* %(BOOST)s Dt)) (Math|Vector|MakeVector 0.0 0.0 (* %(LIFT)s Dt))) %(ZERO)s)))
  (bind dl (- p hl))
  (bind distL (Math|Vector|VectorLength dl))
  (bind nl (Math|Vector|Normalize dl))
  (bind vrl %(dotl)s)
  (bind pl (select (and lon (> distL %(lenl)s)) (* nl (+ (select (> vrl 0.0) vrl 0.0) (* (- distL %(lenl)s) 3.0))) %(ZERO)s))
  (bind v2 (- v1 pl))
  (bind dr (- p hr))
  (bind distR (Math|Vector|VectorLength dr))
  (bind nr (Math|Vector|Normalize dr))
  (bind vrr %(dotr)s)
  (bind pr (select (and ron (> distR %(lenr)s)) (* nr (+ (select (> vrr 0.0) vrr 0.0) (* (- distR %(lenr)s) 3.0))) %(ZERO)s))
  (bind v3 (- v2 pr))
  (bind s3 (Math|Vector|VectorLength v3))
  (bind v4 (select (> s3 %(VMAX)s) (* v3 (/ %(VMAX)s (select (> s3 1.0) s3 1.0))) v3))
  (if any
    (Pawn|Components|CharacterMovement|AddImpulse :self %(CMC)s :Impulse (- v4 v) :bVelocityChange true))
  (if (and gasOk (Movement|IsMovingonGround :self %(CMC)s))
    (Character|LaunchCharacter :self (Game|GetPlayerCharacter 0) :LaunchVelocity (Math|Vector|MakeVector 0.0 0.0 420.0) :bXYOverride false :bZOverride true))
  (bind nlL (- (select (< distL %(lenl)s) distL %(lenl)s) (* %(REEL)s Dt)))
  (bind nlR (- (select (< distR %(lenr)s) distR %(lenr)s) (* %(REEL)s Dt)))
  (bind gUp (+ %(gas)s (* %(GAS_REGEN)s Dt)))
  (if gasOk
    (Variables|Default|SetGas (- %(gas)s (* %(GAS_USE)s Dt)))
    (Variables|Default|SetLenL (select (< nlL 120.0) 120.0 nlL))
    (Variables|Default|SetLenR (select (< nlR 120.0) 120.0 nlR)))
  (if (and (not any) (Movement|IsMovingonGround :self %(CMC)s))
    (Variables|Default|SetGas (select (> gUp 1.0) 1.0 gUp))))''' % {
    'lon': V('HookLOn'), 'ron': V('HookROn'), 'hl': V('HookL'), 'hr': V('HookR'), 'gas': V('Gas'),
    'lenl': V('LenL'), 'lenr': V('LenR'), 'ZERO': ZERO, 'CMC': CMC, 'dotl': dot('v1', 'nl'), 'dotr': dot('v2', 'nr'),
    'STEER': STEER, 'BOOST': BOOST, 'LIFT': LIFT, 'REEL': REEL, 'VMAX': VMAX, 'GAS_USE': GAS_USE,
    'GAS_REGEN': GAS_REGEN, 'RANGE': RANGE})


def cable(side, var, on, hook, sgn):
    return '''  (Rendering|SetActorHiddenInGame :self %(c)s :bNewHidden (not %(on)s))
  (bind s%(s)s (+ (+ p (Math|Vector|MakeVector 0.0 0.0 -15.0)) (* rv %(sgn)s)))
  (if %(on)s
    (Transformation|SetActorLocationAndRotation :self %(c)s :NewLocation (* (+ s%(s)s %(h)s) 0.5) :NewRotation (Math|Rotator|MakeRotfromZ (- %(h)s s%(s)s)) :bSweep false :bTeleport true)
    (Transformation|SetActorScale3D :self %(c)s :NewScale3D (Math|Vector|MakeVector 0.014 0.014 (/ (Math|Vector|VectorLength (- s%(s)s %(h)s)) 100.0))))''' % {
        'c': V(var), 'on': on, 'h': hook, 's': side, 'sgn': sgn}


FNS['OdmCables'] = ([], '''(fn OdmCables ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind p (Transformation|GetActorLocation :self pawn))
  (bind rv (* (Transformation|GetActorRightVector :self pawn) 24.0))
''' + cable('l', 'CableL', V('HookLOn'), V('HookL'), '-1.0') + '\n' + cable('r', 'CableR', V('HookROn'), V('HookR'), '1.0') + ')')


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
            out[name] = str(e)[:700]
    call('compile_blueprint', blueprint=BP)
    return out
