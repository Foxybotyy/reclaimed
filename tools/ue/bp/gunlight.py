"""Weapon light and gunshots (2026-11-09).
- UpdateFlashlight: with a gun out the flashlight is a weapon light: it sits 40 cm ahead of the gun hand and shines where
  the gun aims (level in third person, as GunAlign aims), at 250 lm instead of 160 (900 was blinding, 2026-11-09); drawing a gun at night switches it on.
  In the video autopilot (bp/demo.py, DemoLight) it is 70 lm: 250 blew close zombies out to white under the night's fixed exposure.
  Unarmed it stays the old head torch along the camera. In third person the old light followed the camera, which looks
  down at the player, so it only lit a circle round her feet.
- Shoot: the gunshot is two real recordings, a random "punch" (the crack) and a random exterior "noise" (the tail), from
  SndShotP / SndShotR (ue_gunsounds.py fills them). The Lyra MetaSound presets it used need the sound-modulation classes this
  project doesn't have (the cook warns about them), so they were likely silent in the packaged game.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/gunlight.py, then ue_gunsounds.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
HIT = '(ba ioa ta da la ipa na ina pma haa hca hba bna hia eia fia tsa tea)'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


UPDATE = '''(fn UpdateFlashlight (Pressed)
  (bind fl (Variables|Default|GetFlashlight))
  (bind lc (Actor|GetComponentbyClass :self fl :ComponentClass "/Script/Engine.SpotLightComponent"))
  (bind rot (Camera|GetCameraRotation :self (Game|GetPlayerCameraManager 0)))
  (bind look (Math|Vector|GetForwardVector rot))
  (bind eye (+ (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)) (Math|Vector|MakeVector 0.0 0.0 46.0)))
  (bind w (Variables|Default|GetWeapon))
  (bind gun (or (== w 1) (== w 2)))
  (bind aim (select (Variables|Default|GetThirdPerson) (Math|Vector|Normalize (Math|Vector|MakeVector (.x look) (.y look) -0.06)) look))
  (if gun
    (Transformation|SetActorLocationAndRotation :self fl :NewLocation (+ (Transformation|GetSocketLocation :self (Variables|Default|GetHeroBody) :InSocketName "hand_r") (* aim 40.0)) :NewRotation (Math|Rotator|MakeRotfromX aim) :bSweep false :bTeleport true)
    (else
      (Transformation|SetActorLocationAndRotation :self fl :NewLocation (+ eye (* look 30.0)) :NewRotation rot :bSweep false :bTeleport true)))
  (Rendering|Components|Light|SetIntensity :self lc :NewIntensity (select (and (> (Variables|Default|GetDemoShot) 0) (Variables|Default|GetDemoLight)) 70.0 (select gun 250.0 160.0)))
  (if Pressed
    (Variables|Default|SetFlashOn (not (Variables|Default|GetFlashOn)))
    (Rendering|SetVisibility :self lc :bNewVisibility (Variables|Default|GetFlashOn) :bPropagateToChildren false))
  (if (and (and gun (Variables|Default|GetNight)) (and (not (Variables|Default|GetFlashOn)) (not (Variables|Default|GetGunLightAuto))))
    (Variables|Default|SetGunLightAuto true)
    (Variables|Default|SetFlashOn true)
    (Rendering|SetVisibility :self lc :bNewVisibility true :bPropagateToChildren false))
  (if (not gun)
    (Variables|Default|SetGunLightAuto false)))'''

SHOOT = '''(fn Shoot ()
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind eye (Camera|GetCameraLocation :self cm))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (bind pistol (== (Variables|Default|GetWeapon) 1))
  (if pistol
    (Variables|Default|SetAmmoP (- (Variables|Default|GetAmmoP) 1))
    (else
      (Variables|Default|SetAmmoR (- (Variables|Default|GetAmmoR) 1))))
  (Variables|Default|SetFireT (select pistol 0.28 0.11))
  (if pistol
    (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %(ai)s :Asset "/Game/Reclaimed/Anims/Weapons/MM_Pistol_Shot" :SlotNodeName "UpperBody" :BlendInTime 0.02 :BlendOutTime 0.0 :InPlayRate 1.0 :LoopCount 1)
    (else
      (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %(ai)s :Asset "/Game/Reclaimed/Anims/Weapons/MM_Rifle_Shot" :SlotNodeName "UpperBody" :BlendInTime 0.02 :BlendOutTime 0.0 :InPlayRate 1.0 :LoopCount 1)))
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
        (:CastFailed)))))''' % {'ai': AI, 'HIT': HIT}


def run():
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    if 'GunLightAuto' not in have:
        call('add_variable', blueprint=BP, name='GunLightAuto', type_name='bool')
    for n in ('SndShotP', 'SndShotR', 'SndShotTailP', 'SndShotTailR'):
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': BP, 'name': n, 'object_class': {'refPath': '/Script/Engine.SoundBase'}, 'container_type': 'ARRAY'}))
    call('write_graph_dsl', graph={'refPath': P + 'UpdateFlashlight'}, code=UPDATE)
    call('compile_blueprint', blueprint=BP)
    return {'UpdateFlashlight': 'ok'}
