"""BP_FeralDog (Animal Variety Pack wolf, set up by tools/ue/ue_dogs.py): a pack roams around its den; within 20 m of
the player it growls and charges (6 m/s, a sprinting player can just outrun it), bites every 1.1 s in reach (5% health
through the director's HurtPlayer), and gives up past 45 m and trots home. The player's swing (left mouse) staggers and
knocks back a dog in front within 2.6 m; three hits kill it (the director calls TakeHit for swings and gunshots). Movement follows navigation paths (ue_nav.py builds the navmesh; re-planned every 0.5-0.8 s in a chase, 2 s otherwise), follows the ground and steers around walls; a ground hit that starts inside a collider, or a step over 60 cm, is ignored and they keep walking at the same height (it once lifted them up towers)
(traces against the city colliders); animation is the single-node player switching between the wolf clips.
Variety (2026-11-09): each one gets its own pace (0.84-1.16 x its speeds; the clip rate follows the speed, so the feet still
plant) and size (0.95-1.05), and a looping clip starts at a random point, so a crowd never walks in step.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/dog.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog'}
P = '/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog:'
DBP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
DP = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'
# tunable per class so BP_Zombie_* children can reuse this behaviour; ue_zombies.py sets the dog's values (2000, 4500, 600, 310, 120, 190, 0.05)
AGGRO, GIVEUP, CHASE, TROT, WALK, REACH, BITE = [('(Variables|Default|Get%s)' % _n) for _n in ('AggroR', 'GiveUpR', 'ChaseSpd', 'TrotSpd', 'WalkSpd', 'ReachR', 'BiteAmt')]
# animation slots (ue_dogs.py ANIMS): 0 idle, 1 walk, 2 run, 3 run bite, 4 jump bite, 5 hit, 6 death, 7 howl,
# 8 aggressive idle, 9 bite; root-motion speeds of the clips: run 445 cm/s, walk 93 cm/s


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def V(n):
    return '(Variables|Default|Get%s)' % n


def FLAT(v):
    return '(Math|Vector|MakeVector (.x %s) (.y %s) 0.0)' % (v, v)


def dot(a, b):
    return '(+ (+ (* (.x {0}) (.x {1})) (* (.y {0}) (.y {1}))) (* (.z {0}) (.z {1})))'.format(a, b)


SKEL = '(Actor|GetComponentbyClass :self self :ComponentClass "/Script/Engine.SkeletalMeshComponent")'
DIRECTOR = '(Actor|GetActorOfClass :ActorClass "/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector_C")'
VARS = [('Sink', 'bool'), ('SlotLat', 'float'), ('Sep', 'vector'), ('Home', 'vector'), ('Goal', 'vector'), ('State', 'int'), ('Wait', 'float'), ('HP', 'float'), ('AtkT', 'float'),
        ('Bit', 'bool'), ('Cur', 'int'), ('HitT', 'float'), ('Spd', 'float'),
        ('AggroR', 'float'), ('GiveUpR', 'float'), ('ChaseSpd', 'float'), ('TrotSpd', 'float'), ('WalkSpd', 'float'), ('ReachR', 'float'), ('BiteAmt', 'float'), ('BiteR', 'float'),
        ('AtkTime', 'float'), ('AtkLock', 'float'), ('BiteHi', 'float'), ('BiteLo', 'float'), ('RingR', 'float'), ('ClipRun', 'float'), ('ClipWalk', 'float'), ('PushDist', 'float'),
        ('GroundZ', 'float'), ('MaxHP', 'float'), ('CrowdSpd', 'float'), ('RunAbove', 'float'), ('RespawnT', 'float'), ('DeadT', 'float'), ('GroanEvery', 'float'), ('GroanT', 'float'),
        ('PathPts', 'vector[]'), ('PathI', 'int'), ('RepathT', 'float'), ('Wp', 'vector'), ('Stuck', 'bool')]
OBJ = [('Anims', '/Script/Engine.AnimSequence'), ('Barks', '/Script/Engine.SoundBase')] + [('Snd' + _r, '/Script/Engine.SoundBase') for _r in ('Pain', 'Idle', 'Alert', 'Attack', 'Death')]
# voices (filled by ue_creature_audio.py): 0 pain, 1 idle (groan / howl), 2 alert (spotted you), 3 attack, 4 death; Barks is the older single list

EVENTS = '''(event EventBeginPlay
  (Variables|Default|SetHome (Transformation|GetActorLocation :self self))
  (Variables|Default|SetGoal (Transformation|GetActorLocation :self self))
  (Variables|Default|SetWait (Math|Random|RandomFloatinRange :Min 0.5 :Max 4.0))
  (Variables|Default|SetHP (Variables|Default|GetMaxHP))
  (Variables|Default|SetGroanT (Math|Random|RandomFloatinRange :Min 1.0 :Max 8.0))
  (Variables|Default|SetSlotLat (Math|Random|RandomFloatinRange :Min -1.2 :Max 1.2))
  (Variables|Default|SetCur -1)
  (Variables|Default|SetPathI 9999)
  (Variables|Default|SetRepathT (Math|Random|RandomFloatinRange :Min 0.0 :Max 1.5))
  (bind pace (Math|Random|RandomFloatinRange :Min 0.84 :Max 1.16))
  (Variables|Default|SetWalkSpd (* (Variables|Default|GetWalkSpd) pace))
  (Variables|Default|SetTrotSpd (* (Variables|Default|GetTrotSpd) pace))
  (Variables|Default|SetChaseSpd (* (Variables|Default|GetChaseSpd) pace))
  (Variables|Default|SetRunAbove (* (Variables|Default|GetRunAbove) pace))
  (Variables|Default|SetCrowdSpd (* (Variables|Default|GetCrowdSpd) pace))
  (bind size (Math|Random|RandomFloatinRange :Min 0.95 :Max 1.05))
  (Transformation|SetActorScale3D :self self :NewScale3D (* (Transformation|GetActorScale3D :self self) size))
  (Variables|Default|SetGroundZ (* (Variables|Default|GetGroundZ) size))
  (for c (Actor|GetComponentsByClass :self self :ComponentClass "/Script/Engine.SkeletalMeshComponent")
    (if (Components|ComponentHasTag :self c :Tag "follow")
      (Components|SkinnedMesh|SetLeaderPoseComponent :self c :NewLeaderBoneComponent (Actor|GetComponentbyClass :self self :ComponentClass "/Script/Engine.SkeletalMeshComponent") :bForceUpdate false :bInFollowerShouldTickPose false))
    (if (Components|ComponentHasTag :self c :Tag "grip")
      (Transformation|AttachComponentToComponent :self c :Parent (Actor|GetComponentbyClass :self self :ComponentClass "/Script/Engine.SkeletalMeshComponent") :SocketName "hand_r" :LocationRule "KeepRelative" :RotationRule "KeepRelative" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false))))

(event EventTick (DeltaSeconds)
  (Utilities|IsValid (Game|GetPlayerPawn 0)
    (:"Is Valid"
      (bind far (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self self) (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0))))
      (Actor|Tick|SetActorTickInterval :self self :TickInterval (select (> far 6000.0) 0.5 (select (> far 3000.0) 0.12 0.0)))
      (if (!= %s 3)
        (CallFunction|Think :Dt DeltaSeconds)
        (CallFunction|Move :Dt DeltaSeconds)
        (else
          (CallFunction|DeadTick :Dt DeltaSeconds))))
    (:"Is Not Valid")))''' % V('State')

FNS = {}
FNS['Voice'] = (['Role:int', 'Vol:float'], '''(fn Voice (Role Vol)
  (bind (snd idx) (Utilities|Array|RandomArrayItem (select (== Role 0) %s (select (== Role 1) %s (select (== Role 2) %s (select (== Role 3) %s %s))))))
  (Audio|PlaySoundatLocation :Sound snd :Location (Transformation|GetActorLocation :self self) :VolumeMultiplier Vol :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.88 :Max 1.08)))''' % tuple(V('Snd' + _r) for _r in ('Pain', 'Idle', 'Alert', 'Attack', 'Death')))


def VOICE(role, vol):
    return '(CallFunction|Voice :Role %d :Vol %s)' % (role, vol)


FNS['Think'] = (['Dt:float'], '''(fn Think (Dt)
  (bind me (Transformation|GetActorLocation :self self))
  (bind pawn (Game|GetPlayerPawn 0))
  (bind pl (Transformation|GetActorLocation :self pawn))
  (bind dist (Math|Vector|Distance(Vector) me pl))
  (bind away (Math|Vector|Normalize %(flataway)s))
  (bind (losh losb) (Collision|LineTraceByChannel :Start (+ me (Math|Vector|MakeVector 0.0 0.0 40.0)) :End (+ pl (Math|Vector|MakeVector 0.0 0.0 30.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind clear (not losb))
  (Variables|Default|SetWait (- %(wait)s Dt))
  (Variables|Default|SetAtkT (- %(atk)s Dt))
  (Variables|Default|SetHitT (- %(hitt)s Dt))
  (bind st %(state)s)
  (if (and (== st 0) (< dist %(AGGRO)s))
    (Variables|Default|SetState 1)
    %(growl)s
    (elif (and (== st 1) (> dist %(GIVEUP)s))
      (Variables|Default|SetState 4)
      (elif (and (== st 4) (< (Math|Vector|Distance(Vector) me %(home)s) 200.0))
        (Variables|Default|SetState 0)
        (Variables|Default|SetGoal me))))
  (if (and (and (== %(state)s 1) clear) (and (< dist %(REACH)s) (<= %(atk)s 0.0)))
    (Variables|Default|SetAtkT (Variables|Default|GetAtkTime))
    (Variables|Default|SetBit false)
    %(snarl)s)
  (if (and (and (== %(state)s 1) (not %(bit)s)) (and (< %(atk)s (Variables|Default|GetBiteHi)) (> %(atk)s (Variables|Default|GetBiteLo))))
    (if (and clear (< dist (Variables|Default|GetBiteR)))
      (Variables|Default|SetBit true)
      (CallFunction|Bite :Amount %(BITE)s)))
  (if (and (== %(state)s 0) (<= %(wait)s 0.0))
    (if (< (Math|Vector|Distance(Vector) %(flatme)s %(flatgoal)s) 60.0)
      (Variables|Default|SetWait (select (< (Math|Random|RandomFloat) 0.5) (Math|Random|RandomFloatinRange :Min 2.0 :Max 7.0) 0.0))
      (Variables|Default|SetGoal (+ %(home)s (* %(rnd)s (Math|Random|RandomFloatinRange :Min 100.0 :Max 800.0))))))
  (if (> (Variables|Default|GetGroanEvery) 0.0)
    (Variables|Default|SetGroanT (- (Variables|Default|GetGroanT) Dt))
    (if (and (<= (Variables|Default|GetGroanT) 0.0) (< dist 3500.0))
      (Variables|Default|SetGroanT (* (Variables|Default|GetGroanEvery) (Math|Random|RandomFloatinRange :Min 0.6 :Max 1.6)))
      %(groan)s)))''' % {
    'flataway': FLAT('(- me pl)'), 'wait': V('Wait'), 'atk': V('AtkT'), 'hitt': V('HitT'), 'hp': V('HP'),
    'skel': SKEL, 'anims': V('Anims'),
    'state': V('State'), 'home': V('Home'), 'bit': V('Bit'), 'AGGRO': AGGRO, 'GIVEUP': GIVEUP, 'REACH': REACH,
    'BITE': BITE, 'flatme': FLAT('me'), 'flatgoal': FLAT(V('Goal')), 'rnd': FLAT('(Math|Random|RandomUnitVector)'),
    'growl': VOICE(2, '1.0'), 'groan': VOICE(1, '0.8'), 'snarl': VOICE(3, '0.9')})
# a hit that would kill goes to the director first: TryFinisher may take the kill over (it sets State 3 through Claim), and
# Hurt then does nothing
FNS['TakeHit'] = (['Damage:float'], '''(fn TakeHit (Damage)
  (if (and (!= %(state)s 3) (<= (- %(hp)s Damage) 0.0))
    (Utilities|Casting|CastToBP_GameDirector %(director)s
      (:then
        (Class|BPGameDirector|TryFinisher :self _asbp_game_director :At (Transformation|GetActorLocation :self self))
        (CallFunction|Hurt :Damage Damage))
      (:CastFailed
        (CallFunction|Hurt :Damage Damage)))
    (else
      (CallFunction|Hurt :Damage Damage))))''' % {'state': V('State'), 'hp': V('HP'), 'director': DIRECTOR})
FNS['Hurt'] = (['Damage:float'], '''(fn Hurt (Damage)
  (bind me (Transformation|GetActorLocation :self self))
  (bind pl (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (bind away (Math|Vector|Normalize %(flataway)s))
  (if (!= %(state)s 3)
    (Variables|Default|SetHP (- %(hp)s Damage))
    (Variables|Default|SetHitT 0.55)
    (Variables|Default|SetAtkT 0.9)
    (Transformation|SetActorLocation :self self :NewLocation (+ me (* away (Variables|Default|GetPushDist))) :bSweep false :bTeleport false)
    (Variables|Default|SetState 1)
    (if (<= %(hp)s 0.0)
      (Variables|Default|SetState 3)
      (Variables|Default|SetDeadT 0.0)
      (Variables|Default|SetSink (Actor|ActorHasTag :self self :Tag "zombie"))
      %(death)s
      (Components|Animation|PlayAnimation :self %(skel)s :NewAnimToPlay (Utilities|Array|Get(acopy) %(anims)s 6) :bLooping false)
      (Utilities|Casting|CastToBP_GameDirector %(director)s
        (:then
          (Class|BPGameDirector|AddKill :self _asbp_game_director))
        (:CastFailed))
      (else
        %(yelp)s))))''' % {
    'flataway': FLAT('(- me pl)'), 'state': V('State'), 'hp': V('HP'), 'skel': SKEL, 'anims': V('Anims'),
    'yelp': VOICE(0, '0.9'), 'death': VOICE(4, '1.0'), 'director': DIRECTOR})
# finishers (bp/finisher.py): the director takes the kill over and plays the victim's clip (zombies 10-12 FinA / FinB / FinC,
# the wolves 4 JumpBite then 6 Death)
FNS['PlayClip'] = (['Clip:int'], '''(fn PlayClip (Clip)
  (Components|Animation|PlayAnimation :self %s :NewAnimToPlay (Utilities|Array|Get(acopy) %s Clip) :bLooping false))''' % (SKEL, V('Anims')))
FNS['Claim'] = (['Clip:int'], '''(fn Claim (Clip)
  (Variables|Default|SetSink false)
  (Variables|Default|SetState 3)
  (Variables|Default|SetHP 0.0)
  (Variables|Default|SetDeadT 0.0)
  (Variables|Default|SetCur -1)
  (CallFunction|PlayClip :Clip Clip)
  (Utilities|Casting|CastToBP_GameDirector %s
    (:then
      (Class|BPGameDirector|AddKill :self _asbp_game_director))
    (:CastFailed)))''' % DIRECTOR)
# night hordes (bp/horde.py): an idle or homeward zombie is brought to At and set hunting
FNS['Summon'] = (['At:Vector'], '''(fn Summon (At)
  (if (or (== %(st)s 0) (== %(st)s 4))
    (Transformation|SetActorLocation :self self :NewLocation (+ At (Math|Vector|MakeVector 0.0 0.0 (Variables|Default|GetGroundZ))) :bSweep false :bTeleport true)
    (Variables|Default|SetHome At)
    (Variables|Default|SetGoal At)
    (Variables|Default|SetState 1)
    (Variables|Default|SetWait 0.0)
    (Variables|Default|SetCur -1)
    (Variables|Default|SetPathI 9999)
    (Variables|Default|SetRepathT 0.0)
    %(alert)s))''' % {'st': V('State'), 'alert': VOICE(2, '1.0')})
# horde survival (bp/modes.py): a corpse nobody is looking at is brought back up at At, at full health, already hunting
FNS['Raise'] = (['At:Vector'], '''(fn Raise (At)
  (Variables|Default|SetHP (Variables|Default|GetMaxHP))
  (Variables|Default|SetDeadT 0.0)
  (Variables|Default|SetAtkT 0.0)
  (Variables|Default|SetHitT 0.0)
  (Variables|Default|SetState 0)
  (CallFunction|Summon :At At))''')
# horde survival: when the player falls, the wave's hunters are sent off to At and go idle, so the restart isn't a spawn kill
FNS['Retire'] = (['At:Vector'], '''(fn Retire (At)
  (Transformation|SetActorLocation :self self :NewLocation (+ At (Math|Vector|MakeVector 0.0 0.0 (Variables|Default|GetGroundZ))) :bSweep false :bTeleport true)
  (Variables|Default|SetHome At)
  (Variables|Default|SetGoal At)
  (Variables|Default|SetState 0)
  (Variables|Default|SetWait 2.0)
  (Variables|Default|SetCur -1)
  (Variables|Default|SetPathI 9999)
  (Variables|Default|SetRepathT 0.0)
  (Variables|Default|SetAtkT 0.0)
  (Variables|Default|SetHitT 0.0)
  (Variables|Default|SetHP (Variables|Default|GetMaxHP)))''')
# zombies get back up after a while, out of the player's sight; RespawnT 0 (dogs) means dead stays dead
# the zombies' Collapse clip ends propped on one hand with the body ~30 cm up (shadow apart from the body): ease the
# corpse 25 cm down onto the ground once it has fallen (2026-11-11); finisher clips (Claim) and wolves lie flat already
FNS['DeadTick'] = (['Dt:float'], '''(fn DeadTick (Dt)
  (if (and (Variables|Default|GetSink) (and (> (Variables|Default|GetDeadT) 1.3) (< (Variables|Default|GetDeadT) 1.8)))
    (Transformation|AddActorWorldOffset :self self :DeltaLocation (Math|Vector|MakeVector 0.0 0.0 (* Dt -50.0)) :bSweep false :bTeleport true))
  (if (> (Variables|Default|GetRespawnT) 0.0)
    (Variables|Default|SetDeadT (+ (Variables|Default|GetDeadT) Dt))
    (if (and (> (Variables|Default|GetDeadT) (Variables|Default|GetRespawnT)) (> (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self self) (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0))) 4000.0))
      (Variables|Default|SetDeadT 0.0)
      (Variables|Default|SetHP (Variables|Default|GetMaxHP))
      (Variables|Default|SetState 0)
      (Variables|Default|SetCur -1)
      (Variables|Default|SetAtkT 0.0)
      (Variables|Default|SetHitT 0.0)
      (Variables|Default|SetGoal (Variables|Default|GetHome))
      (Transformation|SetActorLocation :self self :NewLocation (Variables|Default|GetHome) :bSweep false :bTeleport true))))''')
# scavengers (tag "human", ue_scavengers.py) shoot instead: 60% of shots hit up close, fewer further off
FNS['Bite'] = (['Amount:float'], '''(fn Bite (Amount)
  (bind human (Actor|ActorHasTag :self self :Tag "human"))
  (bind dist (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self self) (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0))))
  (if (or (not human) (< (Math|Random|RandomFloat) (- 0.6 (/ dist 4000.0))))
    (Utilities|Casting|CastToBP_GameDirector %s
      (:then
        (if human
          (Class|BPGameDirector|ShotPlayer :self _asbp_game_director :Amount Amount)
          (else
            (Class|BPGameDirector|HurtPlayer :self _asbp_game_director :Amount Amount))))
      (:CastFailed))))''' % DIRECTOR)
# Speed eases (FInterpTo) and the heading turns smoothly (RInterpTo): snapping both every frame made them jitter against
# obstacles. A player standing more than 1.1 m above them within 4.5 m (on a container) is waited for, not pushed at.
# Crowd separation looks up BP_FeralDog actors by class (a hashed list) instead of by tag (a walk over every actor in the
# city, thousands, per chasing zombie per frame).
# Tick LOD: beyond 30 m they think and move 8 times a second, beyond 60 m twice (out of sight, it never shows; Move and
# Think use the real elapsed time); the full-AI count each frame dropped from every zombie and dog to the ones nearby.
# Unreachable goals (most building interiors on the navmesh) end the path at the wall: they stop there and crowd it instead of
# walking through. Bites and lunges need a clear line to the player, so nothing bites through a wall.
# Move re-plans its path at the very end: IsValid only exists as a branching macro here, and statements after it would run on one
# branch only (it once skipped the whole movement on re-plan frames)
FNS['Move'] = (['Dt:float'], '''(fn Move (Dt)
  (bind me (Transformation|GetActorLocation :self self))
  (bind pl (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (bind st %(state)s)
  (bind locked (or (> %(hitt)s 0.15) (> %(atk)s (Variables|Default|GetAtkLock))))
  (bind bear (Math|Vector|Normalize %(flataway)s))
  (bind ring (+ pl (* (Math|Vector|Normalize (+ bear (* (Math|Vector|MakeVector (* (.y bear) -1.0) (.x bear) 0.0) %(lat)s))) (Variables|Default|GetRingR))))
  (bind goal (select (== st 1) ring (select (== st 4) %(home)s %(goal)s)))
  (Variables|Default|SetSep (Math|Vector|MakeVector 0.0 0.0 0.0))
  (if (== st 1)
    (for o (Actor|GetAllActorsofClass :ActorClass "/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog_C")
      (bind apart (- me (Transformation|GetActorLocation :self o)))
      (bind dl (Math|Vector|VectorLengthXY apart))
      (if (and (> dl 1.0) (< dl 190.0))
        (Variables|Default|SetSep (+ %(sep)s (* (Math|Vector|Normalize (Math|Vector|MakeVector (.x apart) (.y apart) 0.0)) (/ (- 190.0 dl) 190.0)))))))
  (bind want (select locked 0.0 (select (== st 1) %(CHASE)s (select (== st 4) %(TROT)s (select (<= %(wait)s 0.0) %(WALK)s 0.0)))))
  (bind gd (Math|Vector|VectorLengthXY (- goal me)))
  (bind np_ (Utilities|Array|Length (Variables|Default|GetPathPts)))
  (bind hasp (and (> np_ 0) (< (Variables|Default|GetPathI) np_)))
  (Variables|Default|SetWp goal)
  (if hasp
    (Variables|Default|SetWp (Utilities|Array|Get(acopy) (Variables|Default|GetPathPts) (Variables|Default|GetPathI)))
    (if (< (Math|Vector|VectorLengthXY (- (Variables|Default|GetWp) me)) 70.0)
      (Variables|Default|SetPathI (+ (Variables|Default|GetPathI) 1))))
  (Variables|Default|SetStuck false)
  (if (and (> np_ 0) (>= (Variables|Default|GetPathI) np_))
    (if (> (Math|Vector|VectorLengthXY (- (Utilities|Array|Get(acopy) (Variables|Default|GetPathPts) (- np_ 1)) goal)) 150.0)
      (Variables|Default|SetStuck true)
      (Variables|Default|SetWp (Utilities|Array|Get(acopy) (Variables|Default|GetPathPts) (- np_ 1)))))
  (bind wp (Variables|Default|GetWp))
  (bind dir0 (Math|Vector|Normalize (Math|Vector|MakeVector (.x (- wp me)) (.y (- wp me)) 0.0)))
  (bind crowded (and (not locked) (> (Math|Vector|VectorLengthXY %(sep)s) 0.05)))
  (bind spd0 (select (or (< gd 50.0) (and (Variables|Default|GetStuck) (< (Math|Vector|VectorLengthXY (- wp me)) 70.0))) 0.0 want))
  (bind spdraw (select (and crowded (< spd0 (Variables|Default|GetCrowdSpd))) (Variables|Default|GetCrowdSpd) spd0))
  (bind above (and (== st 1) (and (> (- (.z pl) (.z me)) 110.0) (< (Math|Vector|VectorLengthXY (- pl me)) 450.0))))
  (Variables|Default|SetSpd (Math|Interpolation|FInterpTo :Current (Variables|Default|GetSpd) :Target (select above 0.0 spdraw) :DeltaTime Dt :InterpSpeed 5.0))
  (bind spd (select locked 0.0 (Variables|Default|GetSpd)))
  (bind eye (+ me (Math|Vector|MakeVector 0.0 0.0 55.0)))
  (bind (wh wok) (Collision|LineTraceByChannel :Start eye :End (+ eye (* dir0 110.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind side (Math|Vector|MakeVector (* (.y dir0) -1.0) (.x dir0) 0.0))
  (bind dir1 (select wok (Math|Vector|Normalize (+ (* dir0 0.3) side)) dir0))
  (bind dir (Math|Vector|Normalize (+ (* dir1 (select (< gd 50.0) 0.0 1.0)) (* %(sep)s 2.0))))
  (bind np (+ me (* dir (* spd Dt))))
  (bind (gh gok) (Collision|LineTraceByChannel :Start (+ np (Math|Vector|MakeVector 0.0 0.0 90.0)) :End (- np (Math|Vector|MakeVector 0.0 0.0 400.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind %(HIT)s (Collision|BreakHitResult gh))
  (bind feet (- (.z me) (Variables|Default|GetGroundZ)))
  (bind gsafe (and (and gok (not iog)) (< (- (.z lg) feet) 60.0)))
  (bind fp (select gsafe (Math|Vector|MakeVector (.x np) (.y np) (+ (.z lg) (Variables|Default|GetGroundZ))) (Math|Vector|MakeVector (.x np) (.y np) (.z me))))
  (bind face (select (== st 1) (Math|Vector|Normalize %(flatpl)s) dir))
  (Transformation|SetActorLocationAndRotation :self self :NewLocation fp :NewRotation (Math|Interpolation|RInterpTo :Current (Transformation|GetActorRotation :self self) :Target (Math|Rotator|MakeRotfromX (select (> spd 20.0) dir face)) :DeltaTime Dt :InterpSpeed 8.0) :bSweep false :bTeleport false)
  (if (and (== st 0) (and wok (> want 1.0)))
    (Variables|Default|SetGoal me))
  (bind idx (select (> %(hitt)s 0.15) 5 (select (> %(atk)s (Variables|Default|GetAtkLock)) 9 (select (> spd (Variables|Default|GetRunAbove)) 2 (select (> spd 12.0) 1 (select (== st 1) 8 0))))))
  (if (!= idx %(cur)s)
    (Variables|Default|SetCur idx)
    (bind clip (Utilities|Array|Get(acopy) %(anims)s idx))
    (Components|Animation|PlayAnimation :self %(skel)s :NewAnimToPlay clip :bLooping (and (!= idx 5) (!= idx 9)))
    (if (or (or (== idx 0) (== idx 1)) (or (== idx 2) (== idx 8)))
      (Components|Animation|SetPosition :self %(skel)s :InPos (* (Math|Random|RandomFloat) (Animation|GetPlayLength :self clip)) :bFireNotifies false)))
  (Components|Animation|SetPlayRate :self %(skel)s :Rate (select (== idx 2) (/ spd (Variables|Default|GetClipRun)) (select (== idx 1) (/ spd (Variables|Default|GetClipWalk)) 1.0)))
  (Variables|Default|SetRepathT (- (Variables|Default|GetRepathT) Dt))
  (if (and (<= (Variables|Default|GetRepathT) 0.0) (> gd 120.0))
    (Variables|Default|SetRepathT (select (== st 1) (Math|Random|RandomFloatinRange :Min 0.45 :Max 0.8) (Math|Random|RandomFloatinRange :Min 1.5 :Max 2.5)))
    (Variables|Default|SetPathI 9999)
    (bind pth (AI|Navigation|FindPathtoLocationSynchronously :PathStart (- me (Math|Vector|MakeVector 0.0 0.0 (Variables|Default|GetGroundZ))) :PathEnd goal))
    (Utilities|IsValid pth
      (:"Is Valid"
        (Variables|Default|SetPathPts (Class|NavigationPath|GetPathPoints :self pth))
        (Variables|Default|SetPathI 1))
      (:"Is Not Valid"))))''' % {
    'state': V('State'), 'hitt': V('HitT'), 'atk': V('AtkT'), 'home': V('Home'), 'goal': V('Goal'), 'wait': V('Wait'),
    'CHASE': CHASE, 'TROT': TROT, 'WALK': WALK, 'flatgoal': FLAT('(- goal me)'), 'flatpl': FLAT('(- pl me)'),
    'flataway': FLAT('(- me pl)'), 'lat': V('SlotLat'), 'sep': V('Sep'),
    'HIT': HIT.format('g'), 'cur': V('Cur'), 'skel': SKEL, 'anims': V('Anims')})

DFNS = {}
# nothing hurts the player during a finisher (bp/finisher.py) or while the home screen is up (the game runs behind it)
DFNS['HurtPlayer'] = (['Amount:float'], '''(fn HurtPlayer (Amount)
  (if (and (not (Variables|Default|GetFinishing)) (not (Variables|Default|GetHomeOpen)))
    (bind h (- (Variables|Default|GetHealth) Amount))
    (Variables|Default|SetHealth (select (< h 0.0) 0.0 h))
    (if (and (> Amount 0.0) (> (- (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetHurtAt)) 0.45))
      (Variables|Default|SetHurtAt (Utilities|Time|GetGameTimeinSeconds))
      (bind (snd idx) (Utilities|Array|RandomArrayItem (Variables|Default|GetSndHurt)))
      (Audio|PlaySound2D :Sound snd :VolumeMultiplier 0.8 :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.94 :Max 1.06)))
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "You've been bitten!" :Secs 1.5)))''')
DFNS['ShotPlayer'] = (['Amount:float'], '''(fn ShotPlayer (Amount)
  (CallFunction|HurtPlayer :Amount Amount)
  (if (not (Variables|Default|GetFinishing))
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "You've been shot!" :Secs 1.5)))''')
DVARS = [('HurtAt', 'float'), ('WasAir', 'bool'), ('AirT', 'float')]
DOBJ = [('SndHurt', '/Script/Engine.SoundBase'), ('SndJump', '/Script/Engine.SoundBase'), ('SndLand', '/Script/Engine.SoundBase')]
# jump and landing: a breath on take-off (most jumps), the GASP sneaker thump on landing after 0.35 s in the air, louder after a long drop
DFNS['PlayerSounds'] = (['Dt:float'], '''(fn PlayerSounds (Dt)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind air (not (Movement|IsMovingonGround :self (Actor|GetComponentbyClass :self pawn :ComponentClass "/Script/Engine.CharacterMovementComponent"))))
  (bind was (Variables|Default|GetWasAir))
  (bind t (Variables|Default|GetAirT))
  (Variables|Default|SetWasAir air)
  (Variables|Default|SetAirT (select air (+ t Dt) 0.0))
  (if (and (and air (not was)) (and (> (.z (Transformation|GetVelocity :self pawn)) 200.0) (< (Math|Random|RandomFloat) 0.7)))
    (bind (js ji) (Utilities|Array|RandomArrayItem (Variables|Default|GetSndJump)))
    (Audio|PlaySound2D :Sound js :VolumeMultiplier 0.5 :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.95 :Max 1.05)))
  (if (and (and (not air) was) (> t 0.35))
    (bind (ls li) (Utilities|Array|RandomArrayItem (Variables|Default|GetSndLand)))
    (Audio|PlaySound2D :Sound ls :VolumeMultiplier (select (> t 0.9) 1.0 0.6) :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.95 :Max 1.05))))''')


def write(bp, prefix, vars_, objs, fns, events=None):
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=bp)}
    for n, t in vars_:
        if n not in have:
            if t.endswith('[]'):
                call('add_variable', blueprint=bp, name=n, type_name=t[:-2], container_type='ARRAY')
            else:
                call('add_variable', blueprint=bp, name=n, type_name=t)
    for n, c in objs:
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': bp, 'name': n, 'object_class': {'refPath': c}, 'container_type': 'ARRAY'}))
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=bp)}
    for name, (params, code) in fns.items():
        if name not in graphs:
            call('add_function_graph', blueprint=bp, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': prefix + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in fns.items():
        call('write_graph_dsl', graph={'refPath': prefix + name}, code=code)
        out[name] = 'ok'
    if events:
        call('write_graph_dsl', graph={'refPath': prefix + 'EventGraph'}, code=events)
        out['events'] = 'ok'
    call('compile_blueprint', blueprint=bp)
    return out


def run():
    out = write(DBP, DP, DVARS, DOBJ, DFNS)
    out.update(write(BP, P, VARS, OBJ, FNS, EVENTS))
    return out
