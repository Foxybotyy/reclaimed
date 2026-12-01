"""Climbing on the city's real colliders (the sample's own traversal only works on its LevelBlock_Traversable actors): hold
Space in front of a ledge 0.5 - 2.4 m above her feet. A thin obstacle with lower ground behind it (a fence, a car) is
vaulted with the sample's hurdle clips (they keep her hips low over the top); anything else is mantled. The clip's pose starts below the ledge, so she rises to it during the clip's blend-in, which keeps her and the camera from jumping up. The clips come from the sample; only their second half is played, because their
first second is the approach. SafetyNet: if she ever drops out of the world she is put back at the last ground she
stood on (below KillZ the pawn is destroyed and the game cannot continue), and the map's edge shows a toast.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/climb.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'
CMC = '(Actor|GetComponentbyClass :self pawn :ComponentClass "/Script/Engine.CharacterMovementComponent")'
AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
CLIPS = '/Game/Characters/UEFN_Mannequin/Animations/Traversal/Catch/'
LOW = CLIPS + 'Mantle/M_Neutral_Traversal_Catch_Mantle_low_stand'
MED = CLIPS + 'Mantle/M_Neutral_Traversal_Catch_Mantle_med_stand'
HURDLE = CLIPS + 'Hurdle/M_Neutral_Traversal_Catch_Hurdle_%s'
VARS = [('MDur', 'float'), ('MFrom', 'vector'), ('SafeLoc', 'vector'), ('SafeT', 'float'), ('EdgeT', 'float')]


def V(n):
    return '(Variables|Default|Get%s)' % n


def clip(asset, start):
    return ('(Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "%s" :SlotNodeName "DefaultSlot" '
            ':BlendInTime 0.22 :BlendOutTime 0.2 :InPlayRate 1.0 :LoopCount 1 :InTimeToStartMontageAt %s)' % (AI, asset, start))


def trace(a, b):
    return '(Collision|LineTraceByChannel :Start %s :End %s :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true)' % (a, b)


FNS = {}
FNS['TryMantle'] = ([], '''(fn TryMantle ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind loc (Transformation|GetActorLocation :self pawn))
  (bind fwd (Transformation|GetActorForwardVector :self pawn))
  (bind start (+ (+ loc (* fwd 20.0)) (Math|Vector|MakeVector 0.0 0.0 -40.0)))
  (bind (hit ok) %(wall)s)
  (bind %(h1)s (Collision|BreakHitResult hit))
  (bind face (Math|Vector|MakeVector (.x ip1) (.y ip1) (+ (.z loc) 175.0)))
  (bind probe (+ face (* fwd 35.0)))
  (bind (hit2 ok2) %(top)s)
  (bind %(h2)s (Collision|BreakHitResult hit2))
  (bind beyond (+ face (* fwd 125.0)))
  (bind (hit3 ok3) %(far)s)
  (bind %(h3)s (Collision|BreakHitResult hit3))
  (bind rise (- (.z ip2) (- (.z loc) 88.0)))
  (bind vault (and (and ok3 (not io3)) (and (and (< rise 215.0) (> (.z in3) 0.7)) (< (.z ip3) (- (.z ip2) 45.0)))))
  (bind dest (+ (select vault ip3 ip2) (Math|Vector|MakeVector 0.0 0.0 90.0)))
  (bind (hit4 ok4) (Collision|CapsuleTraceByChannel :Start dest :End dest :Radius 28.0 :HalfHeight 84.0 :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (if (and (and (and ok ok2) (not io2)) (and (and (> rise 50.0) (< rise 240.0)) (and (> (.z in2) 0.7) (not ok4))))
    (Variables|Default|SetMStart (select vault (+ ip2 (Math|Vector|MakeVector 0.0 0.0 90.0)) (- dest (* fwd 35.0))))
    (Variables|Default|SetMEnd dest)
    (Variables|Default|SetMFrom loc)
    (Variables|Default|SetMantleT 0.0)
    (Variables|Default|SetMDur (select vault 1.05 (select (< rise 125.0) 1.0 1.15)))
    (Variables|Default|SetMantling true)
    (Pawn|Components|CharacterMovement|SetMovementMode :self %(cmc)s :NewMovementMode "MOVE_None" :NewCustomMode 0)
    (if vault
      (if (> (Math|Vector|VectorLengthXY (Transformation|GetVelocity :self pawn)) 300.0)
        %(hurdle_run)s
        (elif (< rise 130.0)
          %(hurdle_low)s
          (else
            %(hurdle_med)s)))
      (else
        (if (< rise 125.0)
          %(low)s
          (else
            %(med)s))))))''' % {
    'wall': trace('start', '(+ start (* fwd 80.0))'), 'top': trace('probe', '(Math|Vector|MakeVector (.x probe) (.y probe) (- (.z loc) 60.0))'),
    'far': trace('beyond', '(Math|Vector|MakeVector (.x beyond) (.y beyond) (- (.z loc) 260.0))'),
    'h1': HIT.format('1'), 'h2': HIT.format('2'), 'h3': HIT.format('3'), 'cmc': CMC,
    'hurdle_run': clip(HURDLE % 'low_run', 1.0), 'hurdle_low': clip(HURDLE % 'low_stand', 1.0), 'hurdle_med': clip(HURDLE % 'med_stand', 1.0),
    'low': clip(LOW, 0.95), 'med': clip(MED, 1.0)})
FNS['UpdateMantle'] = (['Dt:float'], '''(fn UpdateMantle (Dt)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind raw (+ %(mt)s (/ Dt %(dur)s)))
  (Variables|Default|SetMantleT (select (> raw 1.0) 1.0 raw))
  (bind mt %(mt)s)
  (bind ms %(ms)s)
  (bind me %(me)s)
  (bind fr (/ (- mt 0.3) 0.7))
  (bind fw (select (< fr 0.0) 0.0 fr))
  (bind zr (/ (- mt 0.48) 0.34))
  (bind zk (select (< zr 0.0) 0.0 (select (> zr 1.0) 1.0 zr)))
  (bind path (Math|Vector|MakeVector (+ (.x ms) (* (- (.x me) (.x ms)) fw)) (+ (.y ms) (* (- (.y me) (.y ms)) fw)) (+ (.z ms) (* (- (.z me) (.z ms)) zk))))
  (bind bl (/ (* mt %(dur)s) 0.34))
  (bind blend (select (> bl 1.0) 1.0 bl))
  (bind mf %(mf)s)
  (Transformation|SetActorLocation :self pawn :NewLocation (+ mf (* (- path mf) blend)) :bSweep false :bTeleport true)
  (if (>= mt 1.0)
    (Variables|Default|SetMantling false)
    (Animation|Montage|StopSlotAnimation :self %(ai)s :InBlendOutTime 0.2 :SlotNodeName "DefaultSlot")
    (Pawn|Components|CharacterMovement|SetMovementMode :self %(cmc)s :NewMovementMode "MOVE_Walking" :NewCustomMode 0)))''' % {
    'mt': V('MantleT'), 'dur': V('MDur'), 'mf': V('MFrom'), 'ms': V('MStart'), 'me': V('MEnd'), 'ai': AI, 'cmc': CMC})
FNS['MantleTick'] = (['Dt:float', 'JumpHeld:bool'], '''(fn MantleTick (Dt JumpHeld)
  (if %s
    (CallFunction|UpdateMantle :Dt Dt)
    (else
      (if JumpHeld
        (CallFunction|TryMantle)))))''' % (V('Mantling'),))
FNS['SafetyNet'] = (['Dt:float'], '''(fn SafetyNet (Dt)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind p (Transformation|GetActorLocation :self pawn))
  (Variables|Default|SetSafeT (- %(st)s Dt))
  (Variables|Default|SetEdgeT (- %(et)s Dt))
  (if (and (<= %(st)s 0.0) (and (Movement|IsMovingonGround :self %(cmc)s) (> (.z p) -1020.0)))
    (Variables|Default|SetSafeLoc p)
    (Variables|Default|SetSafeT 1.0))
  (if (< (.z p) -1400.0)
    (Transformation|SetActorLocation :self pawn :NewLocation (+ %(sl)s (Math|Vector|MakeVector 0.0 0.0 30.0)) :bSweep false :bTeleport true)
    (Character|LaunchCharacter :self (Game|GetPlayerCharacter 0) :LaunchVelocity (Math|Vector|MakeVector 0.0 0.0 0.0) :bXYOverride true :bZOverride true))
  (if (and (<= %(et)s 0.0) (or (or (< (.x p) -49150.0) (> (.x p) 51150.0)) (or (< (.y p) -18750.0) (> (.y p) 43150.0))))
    (Variables|Default|SetEdgeT 10.0)
    (Class|WBPHUD|ShowToast :self %(hud)s :T "This is the edge of the map" :Secs 3.0)))''' % {
    'st': V('SafeT'), 'et': V('EdgeT'), 'sl': V('SafeLoc'), 'cmc': CMC, 'hud': V('Hud')})


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def run():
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
    out = {}
    for name, (params, code) in FNS.items():
        try:
            call('write_graph_dsl', graph={'refPath': P + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:600]
    call('compile_blueprint', blueprint=BP)
    return out
