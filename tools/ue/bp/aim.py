"""Aiming (2026-11-09, the user's choice: lowered gun, aim on right-click, quick smooth turn). Replaces the old setup in which a
gun forced the aiming hold onto the upper body over the walk and turned the body with the camera, which twisted the torso
when the view turned and jerked it at every shot.
- Carrying (third person, right mouse up): the gun is held low (MF_*_LowReady, ue_lowready.py), no strafing, the camera
  turns freely and she walks and runs like normal, facing where she goes.
- Aiming (hold right mouse; first person always aims): the ADS hold, strafe + the sample's aim state (WantsToAim: its
  over-the-shoulder aim camera), and the sample turns her to face the aim smoothly; no controller-yaw snap in third person.
- Firing without aiming raises the gun first (0.12 s; the click's shot is queued and fires once it is up) and keeps it up
  1.2 s after the last shot.
- Shots no longer play a body clip on the upper-body slot (that blend in and out was the jerk): the gun kicks back in the
  hand (GunAlign) and the view kicks up a little.
SetWalkDefault (every frame) owns the input state now: walk / Shift jog, strafe = aiming or first person, aim = aiming.
AimTick runs from BP_FinTicker (bp/finisher.py writes that graph). Run: mcpcall --script tools/ue/bp/aim.py, then bp/finisher.py."""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
W = '/Game/Reclaimed/Anims/Weapons/'
AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
HIT = '(ba ioa ta da la ipa na ina pma haa hca hba bna hia eia fia tsa tea)'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


def V(n):
    return '(Variables|Default|Get%s)' % n


def hold(clip):
    return ('(Animation|Montage|PlaySlotAnimationasDynamicMontage :self %s :Asset "%s%s" :SlotNodeName "UpperBody" '
            ':BlendInTime 0.18 :BlendOutTime 0.2 :InPlayRate 1.0 :LoopCount 1000)' % (AI, W, clip))


VARS = [('AimOn', 'bool'), ('AimT', 'float'), ('AimHold', 'float'), ('Kick', 'float'), ('HeldW', 'int'), ('HeldAim', 'bool'), ('ShotQueued', 'bool')]
FNS = {}
FNS['PlayHold'] = ([], '''(fn PlayHold ()
  (Variables|Default|SetHeldW %(w)s)
  (Variables|Default|SetHeldAim %(aim)s)
  (if (== %(w)s 1)
    (if %(aim)s
      %(pa)s
      (else
        %(pl)s))
    (elif (== %(w)s 2)
      (if %(aim)s
        %(ra)s
        (else
          %(rl)s)))))''' % {'w': V('Weapon'), 'aim': V('AimOn'), 'pa': hold('MF_Pistol_Idle_ADS_UEFN'), 'pl': hold('MF_Pistol_LowReady'),
                            'ra': hold('MF_Rifle_Idle_ADS_UEFN'), 'rl': hold('MF_Rifle_LowReady')})

FNS['AimTick'] = (['Dt:float'], '''(fn AimTick (Dt)
  (bind w %(w)s)
  (bind armed (or (== w 1) (== w 2)))
  (bind rmb (Game|Player|IsInputKeyDown :self (Game|GetPlayerController 0) :Key "RightMouseButton"))
  (Variables|Default|SetAimHold (- %(hold)s Dt))
  (Variables|Default|SetKick (select (> %(kick)s 0.0) (- %(kick)s (* Dt 9.0)) 0.0))
  (bind want (and (and armed (not (Variables|Default|GetFinishing))) (or (or rmb (> %(hold)s 0.0)) (not (Variables|Default|GetThirdPerson)))))
  (if (!= want %(on)s)
    (Variables|Default|SetAimOn want)
    (Variables|Default|SetAimT 0.0))
  (Variables|Default|SetAimT (+ %(t)s Dt))
  (if (and armed (or (!= w %(hw)s) (!= %(on)s %(ha)s)))
    (CallFunction|PlayHold)))''' % {'w': V('Weapon'), 'hold': V('AimHold'), 'kick': V('Kick'), 'on': V('AimOn'), 't': V('AimT'),
                                     'hw': V('HeldW'), 'ha': V('HeldAim')})

FNS['SetWalkDefault'] = ([], '''(fn SetWalkDefault ()
  (Utilities|Casting|CastToSandboxCharacter_CMC (Game|GetPlayerPawn 0)
    (:then
      (bind (sp wk st am cr) (Utilities|Struct|BreakSPlayerInputState (Class|SandboxCharacterCMC|GetCharacterInputState :self _assandbox_character_cmc)))
      (bind jog (or (Game|Player|IsInputKeyDown :self (Game|GetPlayerController 0) :Key "LeftShift") (or (Variables|Default|GetDemoJog) (and (Variables|Default|GetDemoFight) (Variables|Default|GetDemoFast)))))
      (bind fp (not (Variables|Default|GetThirdPerson)))
      (bind aim (Variables|Default|GetAimOn))
      (Class|Pawn|SetUseControllerRotationYaw :self _assandbox_character_cmc :bUseControllerRotationYaw fp)
      (Class|SandboxCharacterCMC|SetCharacterInputState :self _assandbox_character_cmc :CharacterInputState (Utilities|Struct|MakeSPlayerInputState :WantsToSprint_1_840C190D4B23289C5C46E0B5A4C5C936 false :WantsToWalk_3_78963B154975E3BDE244A3BE438473E3 (not jog) :WantsToStrafe_5_64E842184F7691CD179DFCBA7158A4D9 (or aim fp) :WantsToAim_7_3A4AA0AA4DE529A3B213E68BECD246F8 (and aim (not fp)) :WantsToCrouch_9_47D0791142F36BB93FFD9EA12F96F2B9 cr)))
    (:CastFailed)))''')

# strafe now comes from SetWalkDefault every frame; Equip / ToggleTP still call SetStrafe, which only resets the hold
FNS['SetStrafe'] = (['On:bool'], '''(fn SetStrafe (On)
  (Variables|Default|SetHeldW -1))''')

# the guns ride on the hero's right hand at a fixed offset, measured from Ada's hand while aiming (ue: gunrel.py): the grip
# stays in her palm in every pose (lowered, walking, aiming); placing them along the aim from the hand position left the
# pistol floating under the hand when lowered. The kick slides the gun back along its barrel (mesh +Y).
GRIP_P = ((-11.28, -0.62, -2.95), (-16.24, 2.4, 93.85))
GRIP_R = ((-11.04, 2.72, -2.66), (-16.96, 17.95, 80.61))


def _rel(g):
    (x, y, z), (roll, pitch, yaw) = g
    return ('(Math|Transform|MakeTransform :Location (Math|Vector|MakeVector %s %s %s) :Rotation (Math|Rotator|MakeRotator :Roll %s :Pitch %s :Yaw %s) '
            ':Scale (Math|Vector|MakeVector 1.0 1.0 1.0))' % (x, y, z, roll, pitch, yaw))


FNS['GunAlign'] = ([], '''(fn GunAlign ()
  (bind pistol (== (Variables|Default|GetWeapon) 1))
  (bind hand (Transformation|GetSocketTransform :self (Variables|Default|GetHeroBody) :InSocketName "hand_r" :TransformSpace "RTS_World"))
  (bind gun (select pistol (Variables|Default|GetGunP) (Variables|Default|GetGunR)))
  (Transformation|SetActorTransform :self gun :NewTransform (Math|Transform|ComposeTransforms :A (select pistol %s %s) :B hand) :bSweep false :bTeleport true)
  (Transformation|AddActorLocalOffset :self gun :DeltaLocation (Math|Vector|MakeVector 0.0 (* (Variables|Default|GetKick) -4.0) 0.0) :bSweep false :bTeleport true))''' % (_rel(GRIP_P), _rel(GRIP_R)))

# GunTick: G cycles fists, pistol, rifle (the knife was removed, 2026-11-11); a save holding the knife (3) goes back to fists
FNS['GunTick'] = (['Dt:float', 'Cycle:bool', 'FirePressed:bool', 'FireHeld:bool', 'Reload:bool'], '''(fn GunTick (Dt Cycle FirePressed FireHeld Reload)
  (Variables|Default|SetFireT (- %(firet)s Dt))
  (if Cycle
    (CallFunction|Equip :W (select (== %(w)s 0) 1 (select (== %(w)s 1) 2 0))))
  (if (== %(w)s 3)
    (CallFunction|Equip :W 0))
  (bind armed (or (== %(w)s 1) (== %(w)s 2)))
  (if armed
    (CallFunction|GunAlign))
  (if (and armed (not (Animation|Montage|IsAnyMontagePlaying :self %(ai)s)))
    (CallFunction|PlayHold))
  (bind pressed (select (== %(w)s 1) FirePressed FireHeld))
  (if (and armed pressed)
    (Variables|Default|SetAimHold 1.2))
  (bind ready (and (Variables|Default|GetAimOn) (>= (Variables|Default|GetAimT) 0.12)))
  (if (and (and armed FirePressed) (not ready))
    (Variables|Default|SetShotQueued true))
  (bind trigger (or pressed (Variables|Default|GetShotQueued)))
  (if (and (and (and armed (<= %(firet)s 0.0)) trigger) ready)
    (Variables|Default|SetShotQueued false)
    (if (> %(ammo)s 0)
      (CallFunction|Shoot)
      (elif FirePressed
        (Audio|PlaySound2D :Sound "%(dry)s" :VolumeMultiplier 0.8 :PitchMultiplier 1.0)
        (Variables|Default|SetFireT 0.3)
        (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "Out of ammo - press X to reload" :Secs 2.0))))
  (if (and armed Reload)
    (CallFunction|ReloadGun)))''' % {
    'firet': V('FireT'), 'w': V('Weapon'), 'ai': AI, 'ammo': '(select (== %s 1) %s %s)' % (V('Weapon'), V('AmmoP'), V('AmmoR')),
    'dry': '/Game/Audio/Sounds/Weapons/Pistol/Weapons_Pistol_DryFire_01'})

FNS['Shoot'] = ([], '''(fn Shoot ()
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind eye (Camera|GetCameraLocation :self cm))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (bind pistol (== (Variables|Default|GetWeapon) 1))
  (if pistol
    (Variables|Default|SetAmmoP (- (Variables|Default|GetAmmoP) 1))
    (else
      (Variables|Default|SetAmmoR (- (Variables|Default|GetAmmoR) 1))))
  (Variables|Default|SetFireT (select pistol 0.28 0.11))
  (Variables|Default|SetKick 1.0)
  (Pawn|Input|AddControllerPitchInput :self (Game|GetPlayerPawn 0) :Val (select pistol -0.35 -0.12))
  (bind (crack ci) (Utilities|Array|RandomArrayItem (select pistol (Variables|Default|GetSndShotP) (Variables|Default|GetSndShotR))))
  (bind (tail ti) (Utilities|Array|RandomArrayItem (select pistol (Variables|Default|GetSndShotTailP) (Variables|Default|GetSndShotTailR))))
  (Audio|PlaySound2D :Sound crack :VolumeMultiplier 1.0 :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.96 :Max 1.04))
  (Audio|PlaySoundatLocation :Sound tail :Location eye :VolumeMultiplier 0.9 :PitchMultiplier 1.0)
  (bind (hit ok) (Collision|LineTraceByChannel :Start eye :End (+ eye (* fwd 6000.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind %(HIT)s (Collision|BreakHitResult hit))
  (bind wall (select ok (Math|Vector|VectorLength (- la eye)) 6000.0))
  (for dog (Actor|GetAllActorswithTag :Tag "dog")
    (bind body (+ (Transformation|GetActorLocation :self dog) (Math|Vector|MakeVector 0.0 0.0 45.0)))
    (bind proj (Math|Vector|DotProduct :A (- body eye) :B fwd))
    (if (and (and (> proj 0.0) (< proj wall)) (< (Math|Vector|GetPointDistancetoLine :Point body :LineOrigin eye :LineDirection fwd) 55.0))
      (Utilities|Casting|CastToBP_FeralDog dog
        (:then
          (Class|BPFeralDog|TakeHit :self _asbp_feral_dog :Damage (select pistol 0.45 0.3)))
        (:CastFailed)))))''' % {'HIT': HIT})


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
    for name in ('PlayHold', 'AimTick', 'SetWalkDefault', 'SetStrafe', 'GunAlign', 'Shoot', 'GunTick'):
        call('write_graph_dsl', graph={'refPath': P + name}, code=FNS[name][1])
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    return out
