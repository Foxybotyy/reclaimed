import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
P='/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
def w(g, code):
    return execute_tool(BT+'write_graph_dsl', json.dumps({'graph':{'refPath':P+g},'code':code}))['returnValue']
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'
CMC = '(Actor|GetComponentbyClass :self pawn :ComponentClass "/Script/Engine.CharacterMovementComponent")'
CODE = {}
CODE['ToggleTP'] = '''(fn ToggleTP (Pressed)
  (if Pressed
    (Variables|Default|SetThirdPerson (not (Variables|Default|GetThirdPerson)))
    (if (Variables|Default|GetThirdPerson)
      (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Variables|Default|GetTPCam) :BlendTime 0.35 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
      (else
        (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Game|GetPlayerPawn 0) :BlendTime 0.35 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)))))'''
CODE['UpdateTPCam'] = '''(fn UpdateTPCam ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind rot (Pawn|GetControlRotation :self pawn))
  (bind piv (+ (Transformation|GetActorLocation :self pawn) (Math|Vector|MakeVector 0.0 0.0 55.0)))
  (bind want (+ (+ piv (* (Math|Vector|GetForwardVector rot) -330.0)) (* (Math|Vector|GetRightVector rot) 45.0)))
  (bind (hit ok) (Collision|LineTraceByChannel :Start piv :End want :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind ''' + HIT.format('a') + ''' (Collision|BreakHitResult hit))
  (bind pos (select ok (+ la (* na 15.0)) want))
  (Transformation|SetActorLocationAndRotation :self (Variables|Default|GetTPCam) :NewLocation pos :NewRotation rot :bSweep false :bTeleport true))'''
CODE['TryMantle'] = '''(fn TryMantle ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind loc (Transformation|GetActorLocation :self pawn))
  (bind fwd (Transformation|GetActorForwardVector :self pawn))
  (bind start (+ (+ loc (* fwd 38.0)) (Math|Vector|MakeVector 0.0 0.0 -40.0)))
  (bind (hit ok) (Collision|LineTraceByChannel :Start start :End (+ start (* fwd 55.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind ''' + HIT.format('1') + ''' (Collision|BreakHitResult hit))
  (bind top0 (+ (+ ip1 (* fwd 40.0)) (Math|Vector|MakeVector 0.0 0.0 260.0)))
  (bind (hit2 ok2) (Collision|LineTraceByChannel :Start top0 :End (- top0 (Math|Vector|MakeVector 0.0 0.0 330.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind ''' + HIT.format('2') + ''' (Collision|BreakHitResult hit2))
  (bind rise (- (.z ip2) (- (.z loc) 96.0)))
  (if (and (and ok ok2) (and (and (> rise 45.0) (< rise 250.0)) (and (> (.z in2) 0.7) (not io2))))
    (Variables|Default|SetMStart loc)
    (Variables|Default|SetMEnd (+ ip2 (Math|Vector|MakeVector 0.0 0.0 98.0)))
    (Variables|Default|SetMantleT 0.0)
    (Variables|Default|SetMantling true)
    (Pawn|Components|CharacterMovement|SetMovementMode :self ''' + CMC + ''' :NewMovementMode "MOVE_Flying" :NewCustomMode 0)))'''
CODE['UpdateMantle'] = '''(fn UpdateMantle (Dt)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind t (Math|Float|Clamp(Float) (+ (Variables|Default|GetMantleT) (/ Dt 0.6)) 0.0 1.0))
  (Variables|Default|SetMantleT t)
  (bind s (Variables|Default|GetMStart))
  (bind e (Variables|Default|GetMEnd))
  (bind up (Math|Float|Clamp(Float) (/ t 0.55) 0.0 1.0))
  (bind fw (Math|Float|Clamp(Float) (/ (- t 0.35) 0.65) 0.0 1.0))
  (bind p (Math|Vector|MakeVector (+ (.x s) (* (- (.x e) (.x s)) fw)) (+ (.y s) (* (- (.y e) (.y s)) fw)) (+ (.z s) (* (- (.z e) (.z s)) (* up (- 2.0 up))))))
  (Transformation|SetActorLocation :self pawn :NewLocation p :bSweep false :bTeleport true)
  (if (>= t 1.0)
    (Variables|Default|SetMantling false)
    (Pawn|Components|CharacterMovement|SetMovementMode :self ''' + CMC + ''' :NewMovementMode "MOVE_Walking" :NewCustomMode 0)))'''
CODE['MantleTick'] = '''(fn MantleTick (Dt JumpHeld)
  (if (Variables|Default|GetMantling)
    (CallFunction|UpdateMantle :Dt Dt)
    (else
      (if JumpHeld
        (CallFunction|TryMantle)))))'''
def run():
    r = {}
    for k, c in CODE.items():
        try:
            w(k, c); r[k] = 'ok'
        except Exception as e:
            r[k] = 'ERR ' + str(e)[:400]; break
    return r
