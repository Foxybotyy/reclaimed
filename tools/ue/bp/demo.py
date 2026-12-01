"""Video autopilot (2026-11-09): plays the game by itself for the showcase video, rendered with Movie Render Queue
(tools/ue/cine/). Off unless DemoShot > 0 on the director's class defaults, which tools/ue/cine/shots.py sets per shot (with
the shot's route and settings) before each render and puts back to 0 afterwards. Nothing changes in normal play.
- DemoTick (from ModeTick): leaves the home screen as free roam, then DemoStart puts Ada at DemoPath[0], sets the hour (frozen),
  weapon, flashlight and view, and DemoRun drives her:
  - walk / jog (DemoJog, read by bp/aim.py SetWalkDefault) along DemoPath, the camera easing behind her at DemoYawOff / DemoPitch;
    she waits DemoHold seconds first (MRQ's warm-up frames);
  - at DemoSpawnT, DemoSpawnN zombies (or wolves, DemoDogs) are brought in 15-35 m ahead (DemoSpawn);
  - when anything hunts her within 25 m she stops, goes first person (DemoFPFight), turns onto the nearest one and fires
    (Shoot) once the aim is on, refilling the magazine; 1.5 s after the last one is down she goes back to third person and on.
  - DemoFast: fights at a run: jogging, strafing side to side, backing off fast, quick aim turns (2026-11-11).
  - DemoShootR: hold fire until the nearest is this close (finishers trigger within 4.5 m with the pistol); the autopilot
    pauses while a finisher plays.
  - With DemoLight the flashlight is dimmed to 70 lm (bp/gunlight.py).
  - DemoFPAll: the whole shot is first person (walking too), for the all-FPP video cut (2026-11-11). She walks with the weapon
    away (the walk cycle swung the pistol out of her support hand) and draws it when something hunts her.
  - She can't die (health, hunger, thirst held full); the HUD shows only the crosshair, and only in first person (WBP_HUD.DemoHud).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/demo.py (after bp/modes.py; then bp/aim.py and bp/modes.py read the flags)"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HUD = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
HP = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


def V(n):
    return '(Variables|Default|Get%s)' % n


def S(n, v):
    return '(Variables|Default|Set%s %s)' % (n, v)


PAWN = '(Game|GetPlayerPawn 0)'
PC = '(Game|GetPlayerController 0)'
PL = '(Transformation|GetActorLocation :self %s)' % PAWN
FERAL = '"/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog_C"'
VARS = [('DemoShot', 'int'), ('DemoOn', 'bool'), ('DemoT', 'float'), ('DemoI', 'int'), ('DemoHour', 'float'), ('DemoWeapon', 'int'),
        ('DemoYawOff', 'float'), ('DemoPitch', 'float'), ('DemoStartYaw', 'float'), ('DemoJog', 'bool'), ('DemoHold', 'float'),
        ('DemoSpawnT', 'float'), ('DemoSpawnN', 'int'), ('DemoDogs', 'bool'), ('DemoFPFight', 'bool'), ('DemoFight', 'bool'),
        ('DemoCalm', 'float'), ('DemoSpawned', 'bool'), ('DemoNear', 'float'), ('DemoAimPt', 'Vector'), ('DemoK', 'int'),
        ('DemoLight', 'bool'), ('DemoCamSpd', 'float'), ('DemoClearR', 'float'), ('DemoFightR', 'float'), ('DemoSpawnD', 'float'), ('DemoFPAll', 'bool'), ('DemoShootR', 'float'), ('DemoFast', 'bool')]
FNS = {}
FNS['DemoTick'] = (['Dt:float'], '''(fn DemoTick (Dt)
  (if (> %(shot)s 0)
    (if %(home)s
      (CallFunction|PlayMode :M 1)
      (elif (not %(on)s)
        (CallFunction|DemoStart)
        (else
          (CallFunction|DemoRun :Dt Dt))))))''' % {'shot': V('DemoShot'), 'home': V('HomeOpen'), 'on': V('DemoOn')})

FNS['DemoStart'] = ([], '''(fn DemoStart ()
  %(on)s
  %(t0)s
  %(i1)s
  %(fight0)s
  %(spawned0)s
  (Transformation|SetActorLocation :self %(pawn)s :NewLocation (+ (Utilities|Array|Get(acopy) %(path)s 0) (Math|Vector|MakeVector 0.0 0.0 100.0)) :bSweep false :bTeleport true)
  (CallFunction|ApplyTime :I (select (or (>= %(hour)s 19.5) (< %(hour)s 5.5)) 3 1))
  (CallFunction|SetClock :H %(hour)s)
  %(daylen)s
  (CallFunction|GiveKit)
  (CallFunction|Equip :W (select (Variables|Default|GetDemoFPAll) 0 %(weapon)s))
  (Pawn|SetControlRotation :self %(pc)s :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch %(pitch)s :Yaw %(yaw)s))
  (Variables|Default|SetFlashOn false)
  (Variables|Default|SetGunLightAuto true)
  (Rendering|SetVisibility :self (Actor|GetComponentbyClass :self (Variables|Default|GetFlashlight) :ComponentClass "/Script/Engine.SpotLightComponent") :bNewVisibility false :bPropagateToChildren false)
  (if %(light)s
    (CallFunction|UpdateFlashlight :Pressed true))
  (if (and (Variables|Default|GetDemoFPAll) (Variables|Default|GetThirdPerson))
    (CallFunction|ToggleTP :Pressed true))
  (bind start (Utilities|Array|Get(acopy) %(path)s 0))
  (for z (Actor|GetAllActorsofClass :ActorClass %(feral)s)
    (if (< (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self z) start) %(clear)s)
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (bind (q qo) (AI|Navigation|GetRandomReachablePointinRadius :Origin start :Radius (+ %(clear)s 6000.0)))
          (Variables|Default|SetCand q)
          (if (> (Math|Vector|Distance(Vector) (Variables|Default|GetCand) start) %(clear)s)
            (Class|BPFeralDog|Retire :self _asbp_feral_dog :At (Variables|Default|GetCand))))
        (:CastFailed)))))''' % {
    'on': S('DemoOn', 'true'), 't0': S('DemoT', '0.0'), 'i1': S('DemoI', '1'), 'fight0': S('DemoFight', 'false'), 'spawned0': S('DemoSpawned', 'false'),
    'pawn': PAWN, 'path': V('DemoPath'), 'hour': V('DemoHour'), 'daylen': S('DayLen', '100000000.0'), 'weapon': V('DemoWeapon'), 'pc': PC,
    'pitch': V('DemoPitch'), 'yaw': V('DemoStartYaw'), 'light': V('DemoLight'), 'feral': FERAL, 'clear': V('DemoClearR')})

FNS['DemoRun'] = (['Dt:float'], '''(fn DemoRun (Dt)
  %(t)s
  %(hp)s
  %(hu)s
  %(th)s
  %(tp)s
  (Class|WBPHUD|DemoHud :self %(hud)s :Cross (not (Variables|Default|GetThirdPerson)))
  (if (and (and (not %(spawned)s) (> %(spawnn)s 0)) (>= %(dt)s %(spawnt)s))
    %(spawned1)s
    (CallFunction|DemoSpawn))
  (CallFunction|DemoScan)
  (bind threat (and (< %(near)s (select (> (Variables|Default|GetDemoFightR) 0.0) (Variables|Default|GetDemoFightR) 2500.0)) (> %(dt)s %(hold)s)))
  %(calm)s
  (if (and threat (not %(fight)s))
    %(fight1)s
    (if (and (Variables|Default|GetDemoFPAll) (!= (Variables|Default|GetWeapon) (Variables|Default|GetDemoWeapon)))
      (CallFunction|Equip :W (Variables|Default|GetDemoWeapon)))
    (if (and %(fpf)s (Variables|Default|GetThirdPerson))
      (CallFunction|ToggleTP :Pressed true)))
  (if (and %(fight)s (> %(calmv)s 1.5))
    %(fight0)s
    (if (and (not (Variables|Default|GetDemoFPAll)) (not (Variables|Default|GetThirdPerson)))
      (CallFunction|ToggleTP :Pressed true))
    (if (and (Variables|Default|GetDemoFPAll) (!= (Variables|Default|GetWeapon) 0))
      (CallFunction|Equip :W 0)))
  (if (not (Variables|Default|GetFinishing))
    (if %(fight)s
      (CallFunction|DemoAim :Dt Dt)
      (else
        (CallFunction|DemoWalk :Dt Dt)))))''' % {
    't': S('DemoT', '(+ %s Dt)' % V('DemoT')), 'hp': S('Health', '1.0'), 'hu': S('Hunger', '1.0'), 'th': S('Thirst', '1.0'),
    'tp': S('Battery', '1.0'), 'hud': V('Hud'), 'spawned': V('DemoSpawned'), 'spawnn': V('DemoSpawnN'), 'dt': V('DemoT'),
    'spawnt': V('DemoSpawnT'), 'spawned1': S('DemoSpawned', 'true'), 'near': V('DemoNear'),
    'calm': S('DemoCalm', '(select threat 0.0 (+ %s Dt))' % V('DemoCalm')), 'fight': V('DemoFight'), 'fight1': S('DemoFight', 'true'),
    'fpf': V('DemoFPFight'), 'calmv': V('DemoCalm'), 'fight0': S('DemoFight', 'false'), 'hold': V('DemoHold')})

# the nearest hunting zombie / wolf and where to aim on it (its body centre, as Shoot tests hits)
FNS['DemoScan'] = ([], '''(fn DemoScan ()
  %(n0)s
  (bind pl %(pl)s)
  (bind cam (Camera|GetCameraLocation :self (Game|GetPlayerCameraManager 0)))
  (for z (Actor|GetAllActorsofClass :ActorClass %(feral)s)
    (bind d (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self z) pl))
    (if (< d %(near)s)
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (bind tgt (+ (Transformation|GetActorLocation :self z) (Math|Vector|MakeVector 0.0 0.0 45.0)))
          (bind dir (Math|Vector|Normalize (- tgt cam)))
          (bind (hit blocked) (Collision|LineTraceByChannel :Start (+ cam (* dir 80.0)) :End tgt :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
          (if (and (and (== (Class|BPFeralDog|GetState :self _asbp_feral_dog) 1) (not blocked)) (and (< (- (.z tgt) (.z pl)) 250.0) (> (- (.z tgt) (.z pl)) -250.0)))
            %(n1)s
            %(aim)s))
        (:CastFailed)))))''' % {'n0': S('DemoNear', '100000000.0'), 'pl': PL, 'feral': FERAL, 'near': V('DemoNear'), 'n1': S('DemoNear', 'd'),
                                 'aim': S('DemoAimPt', 'tgt')})

FNS['DemoWalk'] = (['Dt:float'], '''(fn DemoWalk (Dt)
  (bind cur (Pawn|GetControlRotation :self %(pc)s))
  (if (and (< %(i)s (Utilities|Array|Length %(path)s)) (> %(t)s %(hold)s))
    (bind wp (Utilities|Array|Get(acopy) %(path)s %(i)s))
    (bind pl %(pl)s)
    (bind d (Math|Vector|MakeVector (- (.x wp) (.x pl)) (- (.y wp) (.y pl)) 0.0))
    (if (< (Math|Vector|VectorLengthXY d) 140.0)
      %(inext)s)
    (Pawn|Input|AddMovementInput :self %(pawn)s :WorldDirection (Math|Vector|Normalize d) :ScaleValue 1.0 :bForce false)
    (bind want (Math|Rotator|MakeRotator :Roll 0.0 :Pitch %(pitch)s :Yaw (+ (.yaw (Math|Rotator|MakeRotfromX d)) %(off)s)))
    (Pawn|SetControlRotation :self %(pc)s :NewRotation (Math|Interpolation|RInterpTo :Current cur :Target want :DeltaTime Dt :InterpSpeed (select (> %(spd)s 0.0) %(spd)s 1.6))))
  (if (>= %(i)s (Utilities|Array|Length %(path)s))
    (Pawn|SetControlRotation :self %(pc)s :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch %(pitch)s :Yaw (+ (.yaw cur) (* Dt 6.0))))))''' % {
    'pawn': PAWN, 'pc': PC, 'i': V('DemoI'), 'path': V('DemoPath'), 't': V('DemoT'), 'hold': V('DemoHold'), 'pl': PL,
    'inext': S('DemoI', '(+ %s 1)' % V('DemoI')), 'pitch': V('DemoPitch'), 'off': V('DemoYawOff'), 'spd': V('DemoCamSpd')})

FNS['DemoAim'] = (['Dt:float'], '''(fn DemoAim (Dt)
  (bind cam (Camera|GetCameraLocation :self (Game|GetPlayerCameraManager 0)))
  (bind cur (Pawn|GetControlRotation :self %(pc)s))
  (bind look (Math|Rotator|FindLookatRotation :Start cam :Target %(aim)s))
  (bind want (Math|Rotator|MakeRotator :Roll 0.0 :Pitch (select (< (.pitch look) -25.0) -25.0 (select (> (.pitch look) 15.0) 15.0 (.pitch look))) :Yaw (.yaw look)))
  (Pawn|SetControlRotation :self %(pc)s :NewRotation (Math|Interpolation|RInterpTo :Current cur :Target want :DeltaTime Dt :InterpSpeed (select (Variables|Default|GetDemoFast) 7.5 3.2)))
  (bind on (> (Math|Vector|DotProduct :A (Math|Vector|GetForwardVector cur) :B (Math|Vector|Normalize (- %(aim)s cam))) 0.9985))
  %(hold)s
  (bind flat (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw (.yaw cur)))
  (if (< %(near)s (select (Variables|Default|GetDemoFast) 700.0 450.0))
    (Pawn|Input|AddMovementInput :self %(pawn)s :WorldDirection (* (Math|Vector|GetForwardVector flat) -1.0) :ScaleValue (select (Variables|Default|GetDemoFast) 1.0 0.7) :bForce false))
  (if (Variables|Default|GetDemoFast)
    (Pawn|Input|AddMovementInput :self %(pawn)s :WorldDirection (* (Math|Vector|GetRightVector flat) (select (> (- (/ %(dt)s 3.4) (Math|Float|Truncate (/ %(dt)s 3.4))) 0.5) 1.0 -1.0)) :ScaleValue 0.85 :bForce false))
  (if (<= %(ammop)s 0)
    %(refp)s)
  (if (<= %(ammor)s 0)
    %(refr)s)
  (if (and (and (and on (<= (Variables|Default|GetFireT) 0.0)) (and (Variables|Default|GetAimOn) (>= (Variables|Default|GetAimT) 0.12))) (or (<= (Variables|Default|GetDemoShootR) 0.0) (< %(near)s (Variables|Default|GetDemoShootR))))
    (CallFunction|Shoot)))''' % {
    'pawn': PAWN, 'pc': PC, 'aim': V('DemoAimPt'), 'hold': S('AimHold', '1.2'), 'near': V('DemoNear'), 'dt': V('DemoT'),
    'ammop': V('AmmoP'), 'refp': S('AmmoP', '12'), 'ammor': V('AmmoR'), 'refr': S('AmmoR', '30')})

# brings DemoSpawnN zombies (or wolves) to reachable points 15-35 m ahead of her, in view
FNS['DemoSpawn'] = ([], '''(fn DemoSpawn ()
  %(k0)s
  (bind pl %(pl)s)
  (bind fwd (Math|Vector|GetForwardVector (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw (.yaw (Pawn|GetControlRotation :self %(pc)s)))))
  (for z (Actor|GetAllActorsofClass :ActorClass %(feral)s)
    (bind kind (select %(dogs)s (and (Actor|ActorHasTag :self z :Tag "dog") (not (Actor|ActorHasTag :self z :Tag "zombie"))) (Actor|ActorHasTag :self z :Tag "zombie")))
    (if (and (and (< %(k)s %(n)s) kind) (> (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self z) pl) 3500.0))
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (bind st (Class|BPFeralDog|GetState :self _asbp_feral_dog))
          (if (or (== st 0) (== st 4))
            (bind (pt ok) (AI|Navigation|GetRandomReachablePointinRadius :Origin (- (+ pl (* fwd (select (> (Variables|Default|GetDemoSpawnD) 0.0) (Variables|Default|GetDemoSpawnD) 2000.0))) (Math|Vector|MakeVector 0.0 0.0 90.0)) :Radius 800.0))
            (Variables|Default|SetCand pt)
            (bind dd (Math|Vector|VectorLengthXY (- (Variables|Default|GetCand) pl)))
            (if (and (> dd (- (select (> (Variables|Default|GetDemoSpawnD) 0.0) (Variables|Default|GetDemoSpawnD) 2000.0) 800.0)) (< dd (+ (select (> (Variables|Default|GetDemoSpawnD) 0.0) (Variables|Default|GetDemoSpawnD) 2000.0) 700.0)))
              %(k1)s
              (Class|BPFeralDog|Summon :self _asbp_feral_dog :At (Variables|Default|GetCand)))))
        (:CastFailed)))))''' % {
    'k0': S('DemoK', '0'), 'pl': PL, 'pawn': PAWN, 'pc': PC, 'feral': FERAL, 'dogs': V('DemoDogs'), 'k': V('DemoK'), 'n': V('DemoSpawnN'),
    'k1': S('DemoK', '(+ %s 1)' % V('DemoK'))})

TOAST_FN = '''(fn ShowToast (T Secs)
  (if (not (Variables|Default|GetDemo))
    (Widget|SetText(Text) :self (Variables|WBP_HUD|GetToastText) :InText (Utilities|Text|ToText(String) T))
    (Variables|Default|SetToastUntil (+ (Utilities|Time|GetGameTimeInSeconds) Secs))))'''
HUD_FN = '''(fn DemoHud (Cross)
  (Variables|Default|SetDemo true)
  (for c (Widget|Panel|GetAllChildren :self (Variables|WBP_HUD|GetRoot))
    (Widget|SetRenderOpacity :self c :InOpacity (select (Utilities|String|StartsWith :SourceString (Utilities|GetObjectName c) :InPrefix "Cross") (select Cross 1.0 0.0) 0.0))))'''


def run():
    out = {}
    execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': HUD, 'widget': {'refPath': HP + 'WidgetTree.Root'}, 'bIsVariable': True}))
    gl = call('list_graphs', blueprint=HUD)
    if 'DemoHud' not in {g['refPath'].split(':')[-1] for g in gl}:
        call('add_function_graph', blueprint=HUD, graph_name='DemoHud')
        call('add_function_param', graph={'refPath': HP + 'DemoHud'}, param_name='Cross', param_type='bool', input_param=True)
    if 'Demo' not in {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=HUD)}:
        call('add_variable', blueprint=HUD, name='Demo', type_name='bool')
    call('write_graph_dsl', graph={'refPath': HP + 'DemoHud'}, code=HUD_FN)
    # toasts ('You've been bitten!') stay off screen in the video
    call('write_graph_dsl', graph={'refPath': HP + 'ShowToast'}, code=TOAST_FN)
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': HUD}))
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    if 'DemoPath' not in have:
        call('add_variable', blueprint=BP, name='DemoPath', type_name='Vector', container_type='ARRAY')
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    for name, (params, code) in FNS.items():
        if name not in graphs:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    for name in ('DemoScan', 'DemoSpawn', 'DemoWalk', 'DemoAim', 'DemoStart', 'DemoRun', 'DemoTick'):
        call('write_graph_dsl', graph={'refPath': P + name}, code=FNS[name][1])
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    return out
