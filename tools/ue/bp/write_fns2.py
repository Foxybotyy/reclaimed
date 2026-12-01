import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
P='/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
BP={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
def w(g, code):
    return execute_tool(BT+'write_graph_dsl', json.dumps({'graph':{'refPath':P+g},'code':code}))['returnValue']
LIGHT = '(Actor|GetComponentbyClass :self {0} :ComponentClass "/Script/Engine.DirectionalLightComponent")'
CODE = {}
CODE['ApplyTime'] = '''(fn ApplyTime (I)
  (bind night (== I 3))
  (Variables|Default|SetNight night)
  (bind pitch (select (== I 1) -47.9 (select (== I 2) -28.6 -18.0)))
  (bind yaw (select (== I 1) -56.5 (select (== I 2) -148.5 -5.7)))
  (Transformation|SetActorRotation :self (Variables|Default|GetSun) :NewRotation (Math|Rotator|MakeRotator 0.0 pitch yaw))
  (Rendering|Components|Light|SetIntensity :self ''' + LIGHT.format('(Variables|Default|GetSun)') + ''' :NewIntensity (select night 0.0 9.0))
  (Rendering|Components|Light|SetIntensity :self ''' + LIGHT.format('(Variables|Default|GetMoon)') + ''' :NewIntensity (select night 0.6 0.0))
  (bind fc (Actor|GetComponentbyClass :self (Variables|Default|GetFog) :ComponentClass "/Script/Engine.ExponentialHeightFogComponent"))
  (Rendering|Components|ExponentialHeightFog|SetFogDensity :self fc :Value (select night 0.03 (select (== I 1) 0.018 (select (== I 2) 0.09 0.035))))
  (Camera|SetPostProcessBlendWeight :self (Actor|GetComponentbyClass :self (Game|GetPlayerPawn 0) :ComponentClass "/Script/Engine.CameraComponent") :InPostProcessBlendWeight (select night 1.0 0.0))
  (Camera|SetPostProcessBlendWeight :self (Actor|GetComponentbyClass :self (Variables|Default|GetTPCam) :ComponentClass "/Script/Engine.CameraComponent") :InPostProcessBlendWeight (select night 1.0 0.0))
  (Variables|Default|SetFlashOn night)
  (Rendering|SetVisibility :self (Actor|GetComponentbyClass :self (Variables|Default|GetFlashlight) :ComponentClass "/Script/Engine.SpotLightComponent") :bNewVisibility night :bPropagateToChildren false))'''
CODE['FindTarget'] = '''(fn FindTarget ()
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind cl (+ (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)) (Math|Vector|MakeVector 0.0 0.0 64.0)))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (Variables|Default|SetTargetKind 0)
  (Variables|Default|SetBest (select (Variables|Default|GetThirdPerson) 0.6 0.86))
  (Variables|Default|SetNearest 100000000.0)
  (bind st (Variables|Default|GetStage))
  (if (== st 0)
    (for c (Variables|Default|GetCans)
      (Utilities|IsValid c
        (:"Is Valid"
          (CallFunction|TryTarget :A c :Kind 1 :CL cl :Fwd fwd))
        (:"Is Not Valid")))
    (elif (== st 1)
      (CallFunction|TryTarget :A (Variables|Default|GetGenerator) :Kind 2 :CL cl :Fwd fwd)
      (elif (== st 2)
        (CallFunction|TryTarget :A (Variables|Default|GetRadio) :Kind 3 :CL cl :Fwd fwd)))))'''
CODE['UpdateFlashlight'] = '''(fn UpdateFlashlight (Pressed)
  (bind fl (Variables|Default|GetFlashlight))
  (bind lc (Actor|GetComponentbyClass :self fl :ComponentClass "/Script/Engine.SpotLightComponent"))
  (bind rot (Camera|GetCameraRotation :self (Game|GetPlayerCameraManager 0)))
  (bind eye (+ (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)) (Math|Vector|MakeVector 0.0 0.0 46.0)))
  (Transformation|SetActorLocationAndRotation :self fl :NewLocation (+ eye (* (Math|Vector|GetForwardVector rot) 30.0)) :NewRotation rot :bSweep false :bTeleport true)
  (if Pressed
    (Variables|Default|SetFlashOn (not (Variables|Default|GetFlashOn)))
    (Rendering|SetVisibility :self lc :bNewVisibility (Variables|Default|GetFlashOn) :bPropagateToChildren false)))'''
CODE['Footsteps'] = '''(fn Footsteps (Dt)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind p (Transformation|GetActorLocation :self pawn))
  (bind vel (Transformation|GetVelocity :self pawn))
  (bind v (Math|Vector|VectorLengthXY vel))
  (Variables|Default|SetWalked (+ (Variables|Default|GetWalked) (* v Dt)))
  (bind gi (Math|Float|Truncate (/ (+ (/ (.x p) 100.0) 200.0) 4.0)))
  (bind gj (Math|Float|Truncate (/ (+ (/ (.y p) 100.0) 150.0) 4.0)))
  (bind inside (and (and (>= gi 0) (< gi 100)) (and (>= gj 0) (< gj 100))))
  (bind cell (+ (* gj 100) gi))
  (bind grass (and inside (Utilities|Array|Get(acopy) (Variables|Default|GetGrassGrid) cell)))
  (bind wet (or (< (.z p) -330.0) (and inside (Utilities|Array|Get(acopy) (Variables|Default|GetPuddleGrid) cell))))
  (if (and (> v 50.0) (and (< (.z vel) 30.0) (> (.z vel) -30.0)))
    (Variables|Default|SetStepAcc (+ (Variables|Default|GetStepAcc) (* v Dt)))
    (if (> (Variables|Default|GetStepAcc) (select (> v 600.0) 160.0 120.0))
      (Variables|Default|SetStepAcc 0.0)
      (bind (snd idx) (Utilities|Array|RandomArrayItem (select wet (Variables|Default|GetStepsWater) (select grass (Variables|Default|GetStepsGrass) (Variables|Default|GetSteps)))))
      (Audio|PlaySound2D :Sound snd :VolumeMultiplier (select wet 0.55 (select grass 0.4 0.45)) :PitchMultiplier (Math|Random|RandomFloatinRange 0.92 1.08)))))'''
CODE['FinishEnding'] = '''(fn FinishEnding ()
  (bind pc (Game|GetPlayerController 0))
  (bind pawn (Game|GetPlayerPawn 0))
  (Variables|Default|SetStage 4)
  (Variables|Default|SetThirdPerson false)
  (Class|WBPHUD|HideEnding :self (Variables|Default|GetHud))
  (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget pawn :BlendTime 1.5 :BlendFunc "VTBlend_EaseInOut" :BlendExp 2.0)
  (Input|EnableInput :self pawn :PlayerController pc)
  (CallFunction|UpdateObjective))'''
def run():
    r = {}
    for k, c in CODE.items():
        try:
            w(k, c); r[k] = 'ok'
        except Exception as e:
            r[k] = 'ERR ' + str(e)[:400]; break
    return r
