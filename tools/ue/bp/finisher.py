"""Finishers for the Game Director: when a hit would kill a zombie or a dog close by, BP_FeralDog.TakeHit hands it to
TryFinisher (its position: these tools can't pass an actor into a function), which picks the move by weapon and target:
  1 A Wall Pin (knife, a wall 1-3 m behind the zombie)   2 B Knee Breaker (knife or fists)   3 C Shove and Shoot (pistol)
  4 E Forearm Catch (a dog, knife or fists)               5 F Mid-Air Shot (a dog, pistol or rifle)
The rifle on a zombie, and any scavenger (tag human), is a normal kill. FinStart lines the two bodies up (the zombie faces the player, or the wall for A;
the player is moved back from the wall for A), switches to a third-person body for the shot, plays the player's clip on
the FullBody slot (ue_finisher_anims.py) and the victim's (FinA / FinB / FinC, or the wolf's JumpBite then Death), and
cuts to the finisher camera (a CameraActor tagged fincam) which dollies on a side with room. FinisherTick, driven every
frame by BP_FinTicker (which also drives bp/horde.py's HordeTick, bp/clock.py's ClockTick and bp/aim.py's AimTick and bp/modes.py's ModeTick), slows time around the blow, keeps the guns and melee quiet, carries the dogs through their leap,
and FinEnd puts the view, the weapon and the input back. While Finishing the player can't be hurt (HurtPlayer, dog.py).
Kind, chance and cooldown: FinChance (0.75), 6 s between finishers. FinTest 1 plays them 5x slower (for captures).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/finisher.py (before dog.py, which calls TryFinisher)"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
TK = {'refPath': '/Game/Reclaimed/Blueprints/BP_FinTicker.BP_FinTicker'}
TP_ = '/Game/Reclaimed/Blueprints/BP_FinTicker.BP_FinTicker:'
FIN = '/Game/Reclaimed/Anims/Finishers/'
PUNCH = '/Game/Audio/Foley/MetaSounds/Presets/MSS_FoleySound_Punch'
SND = '/Game/Audio/Sounds/Weapons/'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'
DIRECTOR = '(Actor|GetActorOfClass :ActorClass "/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector_C")'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


def V(n):
    return '(Variables|Default|Get%s)' % n


K = V('FinKind')


def SEL(*vals):
    """a value per finisher kind 1..5"""
    out = str(vals[-1])
    for k in range(len(vals) - 1, 0, -1):
        out = '(select (== %s %d) %s %s)' % (K, k, vals[k - 1], out)
    return out


def VEC(x, y, z):
    return '(Math|Vector|MakeVector %s %s %s)' % (x, y, z)


def CLAMP01(x):
    return '(select (> %s 1.0) 1.0 (select (< %s 0.0) 0.0 %s))' % (x, x, x)


AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'


def full(asset):
    return ('(Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "%s%s" :SlotNodeName "FullBody" '
            ':BlendInTime 0.12 :BlendOutTime 0.3 :InPlayRate 1.0 :LoopCount 1)' % (AI, FIN, asset))


def dog(stmt):
    return '''(Utilities|Casting|CastToBP_FeralDog %s
      (:then
        %s)
      (:CastFailed))''' % (V('FinVictim'), stmt)


VARS = [('Finishing', 'bool'), ('FinKind', 'int'), ('FinG', 'float'), ('FinCD', 'float'), ('FinStep', 'int'), ('FinWasTP', 'bool'),
        ('FinPl', 'Vector'), ('FinFwd', 'Vector'), ('FinV0', 'Vector'), ('FinDist', 'float'), ('FinSide', 'float'), ('FinFound', 'bool'),
        ('FinChance', 'float'), ('FinTest', 'float')]
OBJ = [('FinVictim', '/Script/Engine.Actor'), ('FinCam', '/Script/Engine.Actor')]

FNS = {}
FNS['TryFinisher'] = (['At:Vector'], '''(fn TryFinisher (At)
  (bind pl (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (bind d (Math|Vector|VectorLengthXY (- At pl)))
  (bind w %(w)s)
  (bind gun (or (== w 1) (== w 2)))
  (Variables|Default|SetFinFound false)
  (if (not %(fin)s)
    (for a (Actor|GetAllActorswithTag :Tag "dog")
      (if (< (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self a) At) 5.0)
        (Variables|Default|SetFinVictim a)
        (Variables|Default|SetFinFound true))))
  (if %(found)s
    (bind isz (Actor|ActorHasTag :self %(vic)s :Tag "zombie"))
    (bind range (select (Actor|ActorHasTag :self %(vic)s :Tag "human") 0.0 (select isz (select (== w 1) 450.0 (select (== w 2) 0.0 260.0)) (select gun 650.0 260.0))))
    (if (and (and (<= %(cd)s 0.0) (< d range)) (< (Math|Random|RandomFloat) %(chance)s))
      (Variables|Default|SetFinKind (select isz (select (== w 1) 3 2) (select gun 5 4)))
      (CallFunction|FinStart))))''' % {'w': V('Weapon'), 'fin': V('Finishing'), 'found': V('FinFound'), 'vic': V('FinVictim'),
                                         'cd': V('FinCD'), 'chance': V('FinChance')})

FNS['FinStart'] = ([], '''(fn FinStart ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind pc (Game|GetPlayerController 0))
  (bind pl0 (Transformation|GetActorLocation :self pawn))
  (bind vl (Transformation|GetActorLocation :self %(vic)s))
  (bind fwd (Math|Vector|Normalize %(flat)s))
  (bind (wh wok) (Collision|LineTraceByChannel :Start (+ pl0 (* fwd 60.0)) :End (+ pl0 (* fwd 260.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind %(HIT)s (Collision|BreakHitResult wh))
  (if (and (and wok (not iow)) (and (== %(w)s 3) (== %(k)s 2)))
    (Variables|Default|SetFinKind 1))
  (bind ba (- (+ 60.0 dw) 120.0))
  (bind sg (select (> ba 0.0) 36.0 -36.0))
  (bind (mh mok) (Collision|LineTraceByChannel :Start (+ pl0 (* fwd sg)) :End (+ pl0 (* fwd (+ ba sg))) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (if (and (== %(k)s 1) mok)
    (Variables|Default|SetFinKind 2))
  (bind d0 (Math|Vector|VectorLengthXY (- vl pl0)))
  (bind vd (select (== %(k)s 1) (- (+ 60.0 dw) 50.0) (select (== %(k)s 2) 72.0 (select (== %(k)s 3) 75.0 (select (== %(k)s 4) 170.0 (select (< d0 330.0) 330.0 d0))))))
  (bind pt (+ pl0 (* fwd (select (== %(k)s 1) ba 0.0))))
  (bind vp (Math|Vector|MakeVector (.x (+ pl0 (* fwd vd))) (.y (+ pl0 (* fwd vd))) (.z vl)))
  (bind vpw (Math|Vector|MakeVector (.x vp) (.y vp) (.z pt)))
  (bind (ch cok) (Collision|LineTraceByChannel :Start (+ pt (* fwd 36.0)) :End vpw :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind (ch2 cok2) (Collision|LineTraceByChannel :Start (+ (+ pt (* fwd 36.0)) %(up40)s) :End (+ vpw %(up40)s) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (if (or cok cok2)
    (Variables|Default|SetFinKind 0))
  (Variables|Default|SetFinFwd fwd)
  (Variables|Default|SetFinPl pt)
  (Variables|Default|SetFinV0 vp)
  (Variables|Default|SetFinDist (Math|Vector|VectorLengthXY (- vp pt)))
  (if (> %(k)s 0)
    (CallFunction|FinGo)))''' % {
    'vic': V('FinVictim'), 'flat': VEC('(.x (- vl pl0))', '(.y (- vl pl0))', '0.0'), 'up40': VEC(0.0, 0.0, 40.0),
    'HIT': HIT.format('w'), 'w': V('Weapon'), 'k': K})

# the bodies are lined up: the player at FinPl facing FinFwd, the victim at FinV0
FNS['FinGo'] = ([], '''(fn FinGo ()
  (bind pawn (Game|GetPlayerPawn 0))
  (bind pc (Game|GetPlayerController 0))
  (bind fwd (Variables|Default|GetFinFwd))
  (bind vp (Variables|Default|GetFinV0))
  (Transformation|SetActorLocation :self pawn :NewLocation (Variables|Default|GetFinPl) :bSweep true :bTeleport true)
  (bind pl (Transformation|GetActorLocation :self pawn))
  (Variables|Default|SetFinPl pl)
  (Variables|Default|SetFinDist (Math|Vector|VectorLengthXY (- vp pl)))
  (Transformation|SetActorLocationAndRotation :self %(vic)s :NewLocation vp :NewRotation (Math|Rotator|MakeRotfromX (select (== %(k)s 1) fwd (* fwd -1.0))) :bSweep false :bTeleport true)
  (Transformation|SetActorRotation :self pawn :NewRotation (Math|Rotator|MakeRotfromX fwd) :bTeleportPhysics true)
  (Pawn|SetControlRotation :self pc :NewRotation (Math|Rotator|MakeRotfromX fwd))
  (bind mid (+ (+ pl (* fwd (* (Variables|Default|GetFinDist) 0.5))) %(up40)s))
  (bind side (Math|Vector|MakeVector (* (.y fwd) -1.0) (.x fwd) 0.0))
  (bind (sh sok) (Collision|LineTraceByChannel :Start mid :End (+ mid (* side 240.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (Variables|Default|SetFinSide (select sok -1.0 1.0))
  (Variables|Default|SetFinWasTP (Variables|Default|GetThirdPerson))
  (Variables|Default|SetThirdPerson true)
  (CallFunction|FindHeroBody)
  (if (== %(w)s 3)
    (CallFunction|Equip :W 3))
  (Input|SetIgnoreMoveInput :self pc :bNewMoveInput true)
  (Input|SetIgnoreLookInput :self pc :bNewLookInput true)
  (if (== %(k)s 1)
    %(fa)s
    (elif (== %(k)s 2)
      (if (== %(w)s 3)
        %(fb)s
        (else
          %(fbf)s))
      (elif (== %(k)s 3)
        %(fc)s
        (elif (== %(k)s 4)
          %(fe)s))))
  (Variables|Default|SetFinishing true)
  (Variables|Default|SetFinG 0.0)
  (Variables|Default|SetFinStep 0)
  (for c (Actor|GetAllActorswithTag :Tag "fincam")
    (Variables|Default|SetFinCam c))
  (CallFunction|FinCamPlace)
  (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget %(cam)s :BlendTime 0.12 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
  %(claim)s)''' % {
    'vic': V('FinVictim'), 'flat': VEC('(.x (- vl pl0))', '(.y (- vl pl0))', '0.0'), 'up20': VEC(0.0, 0.0, 20.0), 'up40': VEC(0.0, 0.0, 40.0),
    'HIT': HIT.format('w'), 'w': V('Weapon'), 'k': K, 'cam': V('FinCam'),
    'fa': full('MM_Fin_A'), 'fb': full('MM_Fin_B'), 'fbf': full('MM_Fin_B_Fist'), 'fc': full('MM_Fin_C'), 'fe': full('MM_Fin_E'),
    'claim': dog('''(Class|BPFeralDog|Claim :self _asbp_feral_dog :Clip %s)
        (Class|BPFeralDog|Voice :self _asbp_feral_dog :Role 0 :Vol 1.0)''' % SEL(10, 11, 12, 4, 4))})

# camera offsets from the player (side, forward, up) at the start and the end of each move, and the height looked at
CAM0 = [(300, -40, 110), (310, 30, 40), (130, -170, 85), (300, 50, 40), (420, 120, 30)]
CAM1 = [(240, 10, 80), (250, 40, 55), (170, -120, 65), (240, 70, 50), (360, 150, 40)]
LOOK = [15, -15, 10, -5, 5]
FNS['FinCamPlace'] = ([], '''(fn FinCamPlace ()
  (bind u (Math|Float|FInterpEaseinOut :A 0.0 :B 1.0 :Alpha %(u)s :Exponent 2.0))
  (bind fwd %(fwd)s)
  (bind side (* (Math|Vector|MakeVector (* (.y fwd) -1.0) (.x fwd) 0.0) %(sd)s))
  (bind s (+ %(s0)s (* (- %(s1)s %(s0)s) u)))
  (bind f (+ %(f0)s (* (- %(f1)s %(f0)s) u)))
  (bind z (+ %(z0)s (* (- %(z1)s %(z0)s) u)))
  (bind cam (+ (+ %(pl)s (* side s)) (+ (* fwd f) (Math|Vector|MakeVector 0.0 0.0 z))))
  (bind tgt (+ (+ %(pl)s (* fwd (* %(dist)s 0.5))) (Math|Vector|MakeVector 0.0 0.0 %(look)s)))
  (Utilities|IsValid %(cam)s
    (:"Is Valid"
      (Transformation|SetActorLocationAndRotation :self %(cam)s :NewLocation cam :NewRotation (Math|Rotator|FindLookatRotation :Start cam :Target tgt) :bSweep false :bTeleport true))
    (:"Is Not Valid")))''' % {
    'u': CLAMP01('(/ %s %s)' % (V('FinG'), SEL(1.95, 1.85, 1.6, 1.55, 1.3))), 'fwd': V('FinFwd'), 'sd': V('FinSide'), 'pl': V('FinPl'),
    'dist': V('FinDist'), 'cam': V('FinCam'),
    's0': SEL(*[c[0] for c in CAM0]), 's1': SEL(*[c[0] for c in CAM1]), 'f0': SEL(*[c[1] for c in CAM0]), 'f1': SEL(*[c[1] for c in CAM1]),
    'z0': SEL(*[c[2] for c in CAM0]), 'z1': SEL(*[c[2] for c in CAM1]), 'look': SEL(*LOOK)})

# E: the dog leaps from 1.7 m onto the raised forearm (0-0.3 s), hangs there, is stabbed at 0.7 and dropped to the side;
# F: it leaps up to 1.2 m at the player from at least 3.3 m (stopping 1.5 m short) and is shot at the top of the leap (0.35 s), carrying on to the ground
FNS['FinDogPlace'] = ([], '''(fn FinDogPlace ()
  (bind g %(g)s)
  (bind e (== %(k)s 4))
  (bind u1 %(u1)s)
  (bind u2 %(u2)s)
  (bind lp (- %(dist)s 150.0))
  (bind leap (select (> lp 120.0) 120.0 (select (< lp 0.0) 0.0 lp)))
  (bind dist (select e (+ (+ 170.0 (* -95.0 u1)) (* 20.0 u2)) (- (- %(dist)s (* leap u1)) (* 40.0 u2))))
  (bind lift (* (* (select e 50.0 85.0) (* u1 (- 2.0 u1))) (- 1.0 u2)))
  (bind fwd %(fwd)s)
  (bind side (* (Math|Vector|MakeVector (* (.y fwd) -1.0) (.x fwd) 0.0) (* %(sd)s (select e (* 45.0 u2) 0.0))))
  (bind p (+ (+ %(pl)s (* fwd dist)) side))
  (Transformation|SetActorLocation :self %(vic)s :NewLocation (Math|Vector|MakeVector (.x p) (.y p) (+ (.z %(v0)s) lift)) :bSweep false :bTeleport true))''' % {
    'g': V('FinG'), 'k': K, 'u1': CLAMP01('(/ g (select e 0.3 0.35))'), 'u2': CLAMP01('(/ (- g (select e 0.7 0.35)) (select e 0.3 0.45))'),
    'dist': V('FinDist'), 'fwd': V('FinFwd'), 'sd': V('FinSide'), 'pl': V('FinPl'), 'vic': V('FinVictim'), 'v0': V('FinV0')})

FNS['FinImpact'] = ([], '''(fn FinImpact ()
  (bind at (Transformation|GetActorLocation :self %(vic)s))
  (if (== %(k)s 5)
    (if (== %(w)s 1)
      (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %(ai)s :Asset "/Game/Reclaimed/Anims/Weapons/MM_Pistol_Shot" :SlotNodeName "UpperBody" :BlendInTime 0.05 :BlendOutTime 0.2 :InPlayRate 1.0 :LoopCount 1)
      (else
        (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %(ai)s :Asset "/Game/Reclaimed/Anims/Weapons/MM_Rifle_Shot" :SlotNodeName "UpperBody" :BlendInTime 0.05 :BlendOutTime 0.2 :InPlayRate 1.0 :LoopCount 1))))
  (if (or (== %(k)s 3) (and (== %(k)s 5) (== %(w)s 1)))
    (Audio|PlaySoundatLocation :Sound "%(pistol)s" :Location %(pl)s :VolumeMultiplier 1.1 :PitchMultiplier 0.92)
    (elif (== %(k)s 5)
      (Audio|PlaySoundatLocation :Sound "%(rifle)s" :Location %(pl)s :VolumeMultiplier 1.1 :PitchMultiplier 0.92)
      (else
        (Audio|PlaySoundatLocation :Sound "%(punch)s" :Location at :VolumeMultiplier 1.4 :PitchMultiplier 0.8))))
  %(death)s)''' % {
    'vic': V('FinVictim'), 'k': K, 'w': V('Weapon'), 'ai': AI, 'pl': V('FinPl'),
    'death': dog('''(Class|BPFeralDog|Voice :self _asbp_feral_dog :Role 4 :Vol 1.0)
        (if (>= %s 4)
          (Class|BPFeralDog|PlayClip :self _asbp_feral_dog :Clip 6))''' % K),
    'pistol': SND + 'Pistol/MSS_Weapons_Pistol_Fire', 'rifle': SND + 'Rifle/MSS_Weapons_Rifle_Fire', 'punch': PUNCH})

FNS['FinEnd'] = ([], '''(fn FinEnd ()
  (bind pc (Game|GetPlayerController 0))
  (Utilities|Time|SetGlobalTimeDilation :TimeDilation 1.0)
  (Variables|Default|SetFinishing false)
  (Variables|Default|SetFinCD 6.0)
  (Input|ResetIgnoreInputFlags :self pc)
  (Variables|Default|SetThirdPerson (Variables|Default|GetFinWasTP))
  (CallFunction|FindHeroBody)
  (CallFunction|SetStrafe :On (or (or (== %(w)s 1) (== %(w)s 2)) (not (Variables|Default|GetThirdPerson))))
  (if (== %(w)s 3)
    (CallFunction|Equip :W 3))
  (if (Variables|Default|GetThirdPerson)
    (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget (Game|GetPlayerPawn 0) :BlendTime 0.35 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
    (else
      (CallFunction|UpdateFPCam)
      (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget (Variables|Default|GetTPCam) :BlendTime 0.35 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0))))''' % {
    'w': V('Weapon')})

# the blow lands at `hit` (game seconds into the move); time runs at a quarter around it (F: a longer, slower window)
FNS['FinisherTick'] = (['Dt:float'], '''(fn FinisherTick (Dt)
  (Variables|Default|SetFinCD (- %(cd)s Dt))
  (if %(fin)s
    (Variables|Default|SetFinG (+ %(g)s Dt))
    (Variables|Default|SetFireT 0.3)
    (Variables|Default|SetActionT 0.3)
    (bind g %(g)s)
    (bind hit %(hit)s)
    (bind slow (select (== %(k)s 5) (and (> g 0.12) (< g 0.62)) (and (> g (- hit 0.12)) (< g (+ hit 0.2)))))
    (Utilities|Time|SetGlobalTimeDilation :TimeDilation (/ (select slow (select (== %(k)s 5) 0.18 0.25) 1.0) (+ 1.0 (* 4.0 (Variables|Default|GetFinTest)))))
    (CallFunction|FinCamPlace)
    (if (>= %(k)s 4)
      (CallFunction|FinDogPlace))
    (if (and (== %(step)s 0) (>= g hit))
      (Variables|Default|SetFinStep 1)
      (CallFunction|FinImpact))
    (if (>= g %(len)s)
      (CallFunction|FinEnd))))''' % {
    'cd': V('FinCD'), 'fin': V('Finishing'), 'g': V('FinG'), 'k': K, 'step': V('FinStep'),
    'hit': SEL(0.75, 1.0, 0.55, 0.7, 0.35), 'len': SEL(1.95, 1.85, 1.6, 1.55, 1.3)})

TICK = '''(event EventTick (DeltaSeconds)
  (Utilities|Casting|CastToBP_GameDirector %s
    (:then
      (Class|BPGameDirector|FinisherTick :self _asbp_game_director :Dt DeltaSeconds)
      (Class|BPGameDirector|HordeTick :self _asbp_game_director :Dt DeltaSeconds)
      (Class|BPGameDirector|ClockTick :self _asbp_game_director :Dt DeltaSeconds)
      (Class|BPGameDirector|AimTick :self _asbp_game_director :Dt DeltaSeconds)
      (Class|BPGameDirector|ModeTick :self _asbp_game_director :Dt DeltaSeconds))
    (:CastFailed)))''' % DIRECTOR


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
        call('write_graph_dsl', graph={'refPath': P + name}, code=code)
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    call('write_graph_dsl', graph={'refPath': TP_ + 'EventGraph'}, code=TICK)
    call('compile_blueprint', blueprint=TK)
    out['ticker'] = 'ok'
    return out
