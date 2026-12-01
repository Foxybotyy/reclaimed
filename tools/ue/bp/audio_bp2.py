import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
BP={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P='/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
def w(g, code):
    return execute_tool(BT+'write_graph_dsl', json.dumps({'graph':{'refPath':P+g},'code':code}))['returnValue']
LIGHT = '(Actor|GetComponentbyClass :self {0} :ComponentClass "/Script/Engine.DirectionalLightComponent")'
AMB = '(Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) (Actor|GetAllActorswithTag :Tag "{0}") 0) :ComponentClass "/Script/Engine.AudioComponent")'
BIRDS = '''(fn BirdSong (Dt)
  (Variables|Default|SetNextBird (- (Variables|Default|GetNextBird) Dt))
  (if (<= (Variables|Default|GetNextBird) 0.0)
    (bind night (Variables|Default|GetNight))
    (Variables|Default|SetNextBird (select night (Math|Random|RandomFloatinRange 9.0 22.0) (Math|Random|RandomFloatinRange 2.0 7.0)))
    (bind p (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
    (bind (snd idx) (Utilities|Array|RandomArrayItem (select night (Variables|Default|GetOwls) (Variables|Default|GetBirds))))
    (bind a (Math|Random|RandomFloatinRange 0.0 360.0))
    (bind r (Math|Random|RandomFloatinRange 1200.0 4500.0))
    (bind off (Math|Vector|MakeVector (* r (Math|Trig|Cos(Degrees) a)) (* r (Math|Trig|Sin(Degrees) a)) (Math|Random|RandomFloatinRange 600.0 2200.0)))
    (Audio|PlaySoundatLocation :Sound snd :Location (+ p off) :VolumeMultiplier (select night 0.7 0.9) :PitchMultiplier (Math|Random|RandomFloatinRange 0.92 1.08))))'''
APPLY = '''(fn ApplyTime (I)
  (bind night (== I 3))
  (Variables|Default|SetTimeNow I)
  (Variables|Default|SetNight night)
  (bind pitch (select (== I 1) -47.9 (select (== I 2) -28.6 -18.0)))
  (bind yaw (select (== I 1) -56.5 (select (== I 2) -148.5 -5.7)))
  (Transformation|SetActorRotation :self (Variables|Default|GetSun) :NewRotation (Math|Rotator|MakeRotator 0.0 pitch yaw))
  (Rendering|Components|Light|SetIntensity :self ''' + LIGHT.format('(Variables|Default|GetSun)') + ''' :NewIntensity (select night 0.0 9.0))
  (Rendering|Components|Light|SetIntensity :self ''' + LIGHT.format('(Variables|Default|GetMoon)') + ''' :NewIntensity (select night 1.0 0.0))
  (Rendering|Components|SkyLight|SetIntensity :self (Class|SkyLight|GetLightComponent :self (Actor|GetActorOfClass :ActorClass "/Script/Engine.SkyLight")) :NewIntensity (select night 40.0 1.0))
  (Rendering|SetSkyLuminanceFactor :self (Actor|GetComponentbyClass :self (Actor|GetActorOfClass :ActorClass "/Script/Engine.SkyAtmosphere") :ComponentClass "/Script/Engine.SkyAtmosphereComponent") :NewValue (select night (Math|Color|MakeColor :R 0.04 :G 0.04 :B 0.052 :A 1.0) (Math|Color|MakeColor :R 1.0 :G 1.0 :B 1.0 :A 1.0)))
  (Rendering|SetActorHiddenInGame :self (Actor|GetActorOfClass :ActorClass "/Script/Engine.VolumetricCloud") :bNewHidden night)
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/Reclaimed/UI/MPC_Time" :ParameterName "InteriorMul" :ParameterValue (select night 0.05 1.0))
  (for a (Actor|GetAllActorswithTag :Tag "nightsky")
    (Rendering|SetActorHiddenInGame :self a :bNewHidden (not night)))
  (for a (Actor|GetAllActorswithTag :Tag "nightpp")
    (Utilities|Casting|CastToPostProcessVolume a
      (:then
        (Class|PostProcessVolume|SetBlendWeight :self _aspost_process_volume :BlendWeight (select night 1.0 0.0)))
      (:CastFailed)))
  (bind fc (Actor|GetComponentbyClass :self (Variables|Default|GetFog) :ComponentClass "/Script/Engine.ExponentialHeightFogComponent"))
  (Rendering|Components|ExponentialHeightFog|SetFogDensity :self fc :Value (select night 0.012 (select (== I 1) 0.018 (select (== I 2) 0.09 0.035))))
  (Rendering|Components|ExponentialHeightFog|SetFogInscatteringColor :self fc :Value (select night (Math|Color|MakeColor :R 0.0 :G 0.0 :B 0.0 :A 1.0) (Math|Color|MakeColor :R 0.0 :G 0.0 :B 0.0 :A 1.0)))
  (Class|AudioComponent|SetVolumeMultiplier :self ''' + AMB.format('ambday') + ''' :VolumeMultiplier (select night 0.0 0.3))
  (Class|AudioComponent|SetVolumeMultiplier :self ''' + AMB.format('ambnight') + ''' :VolumeMultiplier (select night 0.45 0.0))
  (Variables|Default|SetFlashOn false)
  (Rendering|SetVisibility :self (Actor|GetComponentbyClass :self (Variables|Default|GetFlashlight) :ComponentClass "/Script/Engine.SpotLightComponent") :bNewVisibility false :bPropagateToChildren false)
  (if night
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "Night. Press F for your flashlight." :Secs 3.0)))'''
def run():
    r = {}
    for g, c in [('BirdSong', BIRDS), ('ApplyTime', APPLY)]:
        try:
            w(g, c); r[g] = 'ok'
        except Exception as e:
            r[g] = 'ERR ' + str(e)[:400]; break
    call = lambda n, **kw: execute_tool(BT+n, json.dumps(kw))['returnValue']
    call('compile_blueprint', blueprint=BP)
    return r
