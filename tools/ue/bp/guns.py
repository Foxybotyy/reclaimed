"""Weapons and melee for the Game Director. G cycles unarmed -> knife -> pistol -> rifle (Weapon 0 / 3 / 1 / 2), X
reloads, left mouse fires (pistol semi-auto 12 + 36, rifle full-auto 30 + 90), stabs with the knife (3-hit combo, 0.5 damage) or punches unarmed (3 hits, 0.34), both authored by ue_strike_anims.py, Left Alt rolls (Kallari evade + a forward launch). The Lyra gun meshes (tags gunp / gunr, placed by
ue_weapons.py) are placed every frame by GunAlign (grip at hand_r, barrel along the crosshair); the arms play the retargeted clips on the UpperBody slot
(hold pose looped, equip / fire / reload) while motion matching keeps the legs. Shots trace from the
crosshair; the dogs have no collision, so a dog counts as hit when its body is within 55 cm of the line of fire and
nearer than the first wall. Melee hits dogs in front within 2.6 m. Both go through BP_FeralDog.TakeHit.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/guns.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'
SRC = '/Game/Reclaimed/Anims/Weapons/'
MELEE = '/Game/Reclaimed/Anims/Melee/'
SND = '/Game/Audio/Sounds/Weapons/'
MAG = {1: 12, 2: 30}
# grip position relative to the right-hand bone, in the aim frame (forward, up, right), cm
GRIP = {1: (6.0, -2.0, 0.0), 2: (6.0, -2.0, 0.0)}


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def V(n):
    return '(Variables|Default|Get%s)' % n


def toast(t, secs='2.0'):
    return '(Class|WBPHUD|ShowToast :self %s :T %s :Secs %s)' % (V('Hud'), t, secs)


AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
PISTOL = '(== %s 1)' % V('Weapon')


def by_gun(p, r):
    return '(select %s %s %s)' % (PISTOL, p, r)


def slot(asset, rate=1.0, slot_name='UpperBody'):
    return ('(Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "%s" :SlotNodeName "%s" '
            ':BlendInTime 0.1 :BlendOutTime 0.2 :InPlayRate %s :LoopCount 1)' % (AI, asset, slot_name, rate))


def play(clip_p, clip_r, loops=1):
    # clips play straight on the UpperBody slot as dynamic montages (Python can't set a montage asset's slot);
    # asset literals can't go through a select (it would make a string), so branch
    one = ('(Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "%s%s" :SlotNodeName "UpperBody" '
           ':BlendInTime 0.2 :BlendOutTime 0.2 :InPlayRate 1.0 :LoopCount %d)')
    return '(if %s %s (else %s))' % (PISTOL, one % (AI, SRC, clip_p, loops), one % (AI, SRC, clip_r, loops))


AMMO_TXT = ('(Utilities|String|Append (Utilities|String|Append (Utilities|String|Append %s (Utilities|String|ToString(Integer) %s)) " | ") '
            '(Utilities|String|ToString(Integer) %s))' % (by_gun('"Pistol  "', '"Rifle  "'), by_gun(V('AmmoP'), V('AmmoR')),
                                                          by_gun(V('ResP'), V('ResR'))))
VARS = [('Weapon', 'int'), ('AmmoP', 'int'), ('AmmoR', 'int'), ('ResP', 'int'), ('ResR', 'int'), ('FireT', 'float'), ('Take', 'int'), ('Combo', 'int'), ('RollT', 'float')]
OBJ = [('GunP', '/Script/Engine.Actor'), ('GunR', '/Script/Engine.Actor'), ('Knife', '/Script/Engine.Actor'), ('HeroBody', '/Script/Engine.SceneComponent')]
FNS = {}
FNS['FindHeroBody'] = ([], '''(fn FindHeroBody ()
  (Variables|Default|SetHeroBody (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))
  (for a (Actor|GetAttachedActors :self (Game|GetPlayerPawn 0))
    (for c (Actor|GetComponentsByClass :self a :ComponentClass "/Script/Engine.SkeletalMeshComponent")
      (if (Utilities|String|EqualExactly(String) (Utilities|GetObjectName c) "Body")
        (Variables|Default|SetHeroBody c)))))''')
FNS['Equip'] = (['W:int'], '''(fn Equip (W)
  (CallFunction|FindHeroBody)
  (Variables|Default|SetWeapon W)
  (Rendering|SetActorHiddenInGame :self %(gp)s :bNewHidden (!= W 1))
  (Rendering|SetActorHiddenInGame :self %(gr)s :bNewHidden (!= W 2))
  (Rendering|SetActorHiddenInGame :self %(kn)s :bNewHidden (!= W 3))
  (CallFunction|SetStrafe :On (or (or (== W 1) (== W 2)) (not (Variables|Default|GetThirdPerson))))
  (if (and (== W 3) (not (Variables|Default|GetThirdPerson)))
    (Transformation|DetachFromActor :self %(kn)s :LocationRule "KeepWorld" :RotationRule "KeepWorld" :ScaleRule "KeepWorld"))
  (if (and (== W 3) (Variables|Default|GetThirdPerson))
    (Transformation|AttachActorToComponent :self %(kn)s :Parent %(body)s :SocketName "hand_r" :LocationRule "SnapToTarget" :RotationRule "SnapToTarget" :ScaleRule "KeepWorld" :bWeldSimulatedBodies false)
    (Transformation|SetActorRelativeLocation :self %(kn)s :NewRelativeLocation (Math|Vector|MakeVector -11.3 -0.5 -2.0) :bSweep false :bTeleport true)
    (Transformation|SetActorRelativeRotation :self %(kn)s :NewRelativeRotation (Math|Rotator|MakeRotator :Roll 2.9 :Pitch 8.1 :Yaw -176.0) :bSweep false :bTeleport true))
  (if (or (== W 1) (== W 2))
    (CallFunction|GunAlign)
    %(equip)s
    %(ammo)s
    (else
      (Animation|Montage|MontageStop :self %(ai)s :InBlendOutTime 0.25))))''' % {
    'gp': V('GunP'), 'gr': V('GunR'), 'kn': V('Knife'), 'body': V('HeroBody'), 'ai': AI,
    'equip': play('MM_Pistol_Equip_UEFN', 'MM_Rifle_Equip_UEFN').replace(PISTOL, '(== W 1)'),
    'ammo': toast(AMMO_TXT.replace(PISTOL, '(== W 1)'))})
# guns are not attached: every frame the grip (the Lyra meshes' origin) goes to the heroine's right palm and the
# barrel (mesh +Y) points along the crosshair with mesh +Z up - a hand-bone attachment rolled them sideways, because
# the MetaHuman hand bone turns differently in every clip
FNS['GunAlign'] = ([], '''(fn GunAlign ()
  (bind aim (Math|Vector|GetForwardVector (Transformation|GetActorRotation :self (Game|GetPlayerController 0))))
  (bind up (Math|Vector|MakeVector 0.0 0.0 1.0))
  (bind right (Math|Vector|Normalize (Math|Vector|MakeVector (* (.y aim) -1.0) (.x aim) 0.0)))
  (bind hand (Transformation|GetSocketLocation :self %(body)s :InSocketName "hand_r"))
  (bind pistol (== %(w)s 1))
  (bind grip (+ (+ hand (* aim (select pistol %(pa)s %(ra)s))) (+ (* up (select pistol %(pu)s %(ru)s)) (* right (select pistol %(pr)s %(rr)s)))))
  (bind crot (Transformation|GetActorRotation :self (Game|GetPlayerController 0)))
  (bind cup (Math|Vector|GetUpVector crot))
  (bind view (+ (+ (Transformation|GetActorLocation :self %(cam)s) (* aim (select pistol 40.0 34.0))) (+ (* (Math|Vector|GetRightVector crot) (select pistol 15.0 14.0)) (* cup (select (> %(fire)s 0.4) -36.0 (select pistol -14.0 -15.0))))))
  (Transformation|SetActorLocationAndRotation :self (select pistol %(gp)s %(gr)s) :NewLocation (select (Variables|Default|GetThirdPerson) grip view) :NewRotation (Math|Rotator|MakeRotfromYZ :Y aim :Z up) :bSweep false :bTeleport true))''' % {
    'cam': V('TPCam'), 'fire': V('FireT'),
    'body': V('HeroBody'), 'w': V('Weapon'), 'gp': V('GunP'), 'gr': V('GunR'),
    'pa': GRIP[1][0], 'pu': GRIP[1][1], 'pr': GRIP[1][2], 'ra': GRIP[2][0], 'ru': GRIP[2][1], 'rr': GRIP[2][2]})
# GASP strafe mode while armed (the character faces the camera, like its own aim / strafe inputs do)
FNS['SetStrafe'] = (['On:bool'], '''(fn SetStrafe (On)
  (Utilities|Casting|CastToSandboxCharacter_CMC (Game|GetPlayerPawn 0)
    (:then
      (bind (sp wk st am cr) (Utilities|Struct|BreakSPlayerInputState (Class|SandboxCharacterCMC|GetCharacterInputState :self _assandbox_character_cmc)))
      (Class|SandboxCharacterCMC|SetCharacterInputState :self _assandbox_character_cmc :CharacterInputState (Utilities|Struct|MakeSPlayerInputState :WantsToSprint_1_840C190D4B23289C5C46E0B5A4C5C936 sp :WantsToWalk_3_78963B154975E3BDE244A3BE438473E3 wk :WantsToStrafe_5_64E842184F7691CD179DFCBA7158A4D9 On :WantsToAim_7_3A4AA0AA4DE529A3B213E68BECD246F8 am :WantsToCrouch_9_47D0791142F36BB93FFD9EA12F96F2B9 cr)))
    (:CastFailed)))''')
FNS['Shoot'] = ([], '''(fn Shoot ()
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind eye (Camera|GetCameraLocation :self cm))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (if %(pistol)s
    (Variables|Default|SetAmmoP (- %(ap)s 1))
    (else
      (Variables|Default|SetAmmoR (- %(ar)s 1))))
  (Variables|Default|SetFireT %(rate)s)
  %(fire)s
  (if %(pistol)s
    (Audio|PlaySoundatLocation :Sound "%(sndp)s" :Location eye :VolumeMultiplier 1.0 :PitchMultiplier 1.0)
    (else
      (Audio|PlaySoundatLocation :Sound "%(sndr)s" :Location eye :VolumeMultiplier 1.0 :PitchMultiplier 1.0)))
  (bind (hit ok) (Collision|LineTraceByChannel :Start eye :End (+ eye (* fwd 6000.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind %(HIT)s (Collision|BreakHitResult hit))
  (bind wall (select ok (Math|Vector|VectorLength (- la eye)) 6000.0))
  (for dog (Actor|GetAllActorswithTag :Tag "dog")
    (bind body (+ (Transformation|GetActorLocation :self dog) (Math|Vector|MakeVector 0.0 0.0 45.0)))
    (bind proj (Math|Vector|DotProduct :A (- body eye) :B fwd))
    (if (and (and (> proj 0.0) (< proj wall)) (< (Math|Vector|GetPointDistancetoLine :Point body :LineOrigin eye :LineDirection fwd) 55.0))
      (Utilities|Casting|CastToBP_FeralDog dog
        (:then
          (Class|BPFeralDog|TakeHit :self _asbp_feral_dog :Damage %(dmg)s))
        (:CastFailed)))))''' % {
    'pistol': PISTOL, 'ap': V('AmmoP'), 'ar': V('AmmoR'), 'rate': by_gun('0.28', '0.11'),
    'fire': play('MM_Pistol_Shot', 'MM_Rifle_Shot'), 'HIT': HIT.format('a'),
    'sndp': SND + 'Pistol/MSS_Weapons_Pistol_Fire', 'sndr': SND + 'Rifle/MSS_Weapons_Rifle_Fire',
    'dmg': by_gun('0.45', '0.3')})
FNS['ReloadGun'] = ([], '''(fn ReloadGun ()
  (bind need (- %(mag)s %(ammo)s))
  (Variables|Default|SetTake (select (< %(res)s need) %(res)s need))
  (if (> %(take)s 0)
    (if %(pistol)s
      (Variables|Default|SetAmmoP (+ %(ammo)s %(take)s))
      (Variables|Default|SetResP (- %(res)s %(take)s))
      (else
        (Variables|Default|SetAmmoR (+ %(ammo)s %(take)s))
        (Variables|Default|SetResR (- %(res)s %(take)s))))
    (Variables|Default|SetFireT 1.6)
    %(reload)s
    (Audio|PlaySound2D :Sound "%(clip)s" :VolumeMultiplier 0.8 :PitchMultiplier 1.0)
    %(txt)s
    (else
      %(none)s)))''' % {
    'ammo': by_gun(V('AmmoP'), V('AmmoR')), 'res': by_gun(V('ResP'), V('ResR')), 'mag': by_gun(MAG[1], MAG[2]),
    'take': V('Take'),
    'pistol': PISTOL, 'reload': play('MM_Pistol_Reload_UEFN', 'MM_Rifle_Reload_UEFN'),
    'clip': SND + 'Pistol/Weapons_Pistol_ClipIn_01', 'txt': toast(AMMO_TXT),
    'none': toast('"No spare ammo"')})
FNS['GunTick'] = (['Dt:float', 'Cycle:bool', 'FirePressed:bool', 'FireHeld:bool', 'Reload:bool'], '''(fn GunTick (Dt Cycle FirePressed FireHeld Reload)
  (Variables|Default|SetFireT (- %(firet)s Dt))
  (if Cycle
    (CallFunction|Equip :W (select (== %(w)s 0) 3 (select (== %(w)s 3) 1 (select (== %(w)s 1) 2 0)))))
  (bind armed (or (== %(w)s 1) (== %(w)s 2)))
  (if armed
    (CallFunction|GunAlign))
  (if (and (== %(w)s 3) (not (Variables|Default|GetThirdPerson)))
    (CallFunction|KnifeView))
  (if (and armed (not (Animation|Montage|IsAnyMontagePlaying :self %(ai)s)))
    %(hold)s)
  (if (and (and armed (<= %(firet)s 0.0)) %(trigger)s)
    (if (> %(ammo)s 0)
      (CallFunction|Shoot)
      (else
        (if FirePressed
          (Audio|PlaySound2D :Sound "%(dry)s" :VolumeMultiplier 0.8 :PitchMultiplier 1.0)
          (Variables|Default|SetFireT 0.3)
          %(empty)s))))
  (if (and armed Reload)
    (CallFunction|ReloadGun)))''' % {
    'firet': V('FireT'), 'w': V('Weapon'), 'ai': AI, 'hold': play('MF_Pistol_Idle_ADS_UEFN', 'MF_Rifle_Idle_ADS_UEFN', 1000),
    'trigger': by_gun('FirePressed', 'FireHeld'), 'ammo': by_gun(V('AmmoP'), V('AmmoR')),
    'dry': SND + 'Pistol/Weapons_Pistol_DryFire_01', 'empty': toast('"Out of ammo - press X to reload"')})
FNS['MeleeHit'] = ([], '''(fn MeleeHit ()
  (Variables|Default|SetCombo (select (>= %(combo)s 2) 0 (+ %(combo)s 1)))
  (if (== %(w)s 3)
    (if (== %(combo)s 0)
      %(stab_a)s
      (elif (== %(combo)s 1)
        %(stab_b)s
        (else
          %(stab_c)s)))
    (else
      (if (== %(combo)s 0)
        %(punch_a)s
        (elif (== %(combo)s 1)
          %(punch_b)s
          (else
            %(punch_c)s)))))
  (bind pawn (Game|GetPlayerPawn 0))
  (bind pl (Transformation|GetActorLocation :self pawn))
  (bind pf (Transformation|GetActorForwardVector :self pawn))
  (for dog (Actor|GetAllActorswithTag :Tag "dog")
    (bind rel (- (Transformation|GetActorLocation :self dog) pl))
    (bind dir (Math|Vector|Normalize (Math|Vector|MakeVector (.x rel) (.y rel) 0.0)))
    (if (and (< (Math|Vector|VectorLength rel) 260.0) (> (Math|Vector|DotProduct :A pf :B dir) 0.5))
      (Utilities|Casting|CastToBP_FeralDog dog
        (:then
          (Class|BPFeralDog|TakeHit :self _asbp_feral_dog :Damage (select (== %(w)s 3) 0.5 0.34)))
        (:CastFailed)))))''' % {
    'w': V('Weapon'), 'combo': V('Combo'), 'stab_a': slot(MELEE + 'MM_Stab_A'),
    'stab_b': slot(MELEE + 'MM_Stab_B'), 'stab_c': slot(MELEE + 'MM_Stab_C'),
    'punch_a': slot(MELEE + 'MM_Punch_A'), 'punch_b': slot(MELEE + 'MM_Punch_B'),
    'punch_c': slot(MELEE + 'MM_Punch_C')})
FNS['RollTick'] = (['Dt:float', 'Pressed:bool'], '''(fn RollTick (Dt Pressed)
  (Variables|Default|SetRollT (- %(rt)s Dt))
  (bind ch (Game|GetPlayerCharacter 0))
  (if (and (and Pressed (<= %(rt)s 0.0)) (Movement|IsMovingonGround :self (Actor|GetComponentbyClass :self ch :ComponentClass "/Script/Engine.CharacterMovementComponent")))
    (Variables|Default|SetRollT 1.0)
    %(roll)s
    (Character|LaunchCharacter :self ch :LaunchVelocity (* (Transformation|GetActorForwardVector :self ch) 750.0) :bXYOverride true :bZOverride false)))''' % {
    'rt': V('RollT'), 'roll': slot(MELEE + 'Evade_Fwd_Start_UEFN', 1.2, 'DefaultSlot')})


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
    return out
