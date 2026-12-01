"""Day-night clock for the Game Director. `Hour` (0-24) runs while the game runs: a whole day takes DayLen seconds
(0 or unset means 1200 = 20 minutes; the night, 20:00-05:00, lasts about 7.5 minutes). ApplyClock blends everything the old fixed presets
switched: the sun's height and bearing (up at 05:30, down at 19:45), sun and moon light, sky light and sky brightness,
the night post-process (fixed exposure), lit interiors, stars and moon, clouds, fog (a mist around 07:00), and the day
and night ambience. Dusk runs 19:00-20:00 and dawn 05:15-06:15 (NightF 0..1), both while the sun is still up: the night
exposure fading out before sunrise once left the street darker than the night itself. It is night (hordes, owls, flashlight
toast) while NightF is over a half. A toast warns at 18:00, and again when night falls and at dawn.
ApplyTime(I) now sets the hour for the menu's presets (0 golden hour 18:00, 1 bright afternoon 14:00, 2 misty morning
07:00, 3 night 22:00): sleeping (ApplyTime 2) wakes you at 07:00. TimeNow keeps the nearest preset for the save.
WeaponHud adds the time to the bottom-right readout, plus the game mode's wave / extraction distance and (F3) an FPS counter.
ClockTick is driven by BP_FinTicker (bp/finisher.py writes its graph). Run: python tools/ue/mcpcall.py --script
tools/ue/bp/clock.py, then bp/finisher.py."""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
LIGHT = '(Actor|GetComponentbyClass :self {0} :ComponentClass "/Script/Engine.DirectionalLightComponent")'
AMB = '(Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) (Actor|GetAllActorswithTag :Tag "{0}") 0) :ComponentClass "/Script/Engine.AudioComponent")'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


def V(n):
    return '(Variables|Default|Get%s)' % n


def C01(x):
    return '(Math|Float|Clamp(Float) :Value %s :Min 0.0 :Max 1.0)' % x


def LERP(a, b, t):
    return '(+ %s (* (- %s %s) %s))' % (a, b, a, t)


def cat(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = '(Utilities|String|Append %s %s)' % (out, p)
    return out


def pad2(x):
    s = '(Utilities|String|ToString(Integer) %s)' % x
    return '(select (< %s 10) (Utilities|String|Append "0" %s) %s)' % (x, s, s)


VARS = [('Hour', 'float'), ('DayLen', 'float'), ('ClockT', 'float'), ('NightF', 'float'), ('WasNight', 'bool'), ('DuskWarned', 'bool'), ('ClockInit', 'bool')]
FNS = {}
# a fresh game (no save set the time) starts at 15:00: dusk is about four minutes away
FNS['ClockTick'] = (['Dt:float'], '''(fn ClockTick (Dt)
  (if (not (Variables|Default|GetClockInit))
    (Variables|Default|SetClockInit true)
    (Development|PrintString :InString "Reclaimed clock started" :bPrintToScreen false :bPrintToLog true :Duration 1.0)
    (if (< %(h)s 0.01)
      (CallFunction|SetClock :H 15.0)))
  (if (not (Variables|Default|GetMenuOpen))
    (bind len (select (> %(len)s 10.0) %(len)s 1200.0))
    (bind h (+ %(h)s (* Dt (/ 24.0 len))))
    (Variables|Default|SetHour (select (>= h 24.0) (- h 24.0) h))
    (Variables|Default|SetClockT (- %(ct)s Dt))
    (if (<= %(ct)s 0.0)
      (Variables|Default|SetClockT 0.5)
      (CallFunction|ApplyClock))))''' % {'len': V('DayLen'), 'h': V('Hour'), 'ct': V('ClockT')})

FNS['ApplyTime'] = (['I:int'], '''(fn ApplyTime (I)
  (Variables|Default|SetHour (select (== I 1) 14.0 (select (== I 2) 7.0 (select (== I 3) 22.0 18.0))))
  (Variables|Default|SetWasNight false)
  (Variables|Default|SetDuskWarned (or (== I 0) (== I 3)))
  (Variables|Default|SetFlashOn false)
  (Rendering|SetVisibility :self (Actor|GetComponentbyClass :self (Variables|Default|GetFlashlight) :ComponentClass "/Script/Engine.SpotLightComponent") :bNewVisibility false :bPropagateToChildren false)
  (CallFunction|ApplyClock))''')

FNS['ApplyClock'] = ([], '''(fn ApplyClock ()
  (bind h %(h)s)
  (bind n (select (>= h 12.0) %(up)s %(dn)s))
  (Variables|Default|SetNightF n)
  (bind night (> n 0.5))
  (bind fr (/ (- h 5.5) 14.25))
  (bind el (* 55.0 (Math|Trig|Sin(Degrees) (* 180.0 fr))))
  (Transformation|SetActorRotation :self (Variables|Default|GetSun) :NewRotation (Math|Rotator|MakeRotator 0.0 (* -1.0 (select (< el 4.0) 4.0 el)) (+ -150.0 (* 145.0 %(fr01)s))))
  (Rendering|Components|Light|SetIntensity :self %(sun)s :NewIntensity (* 9.0 %(el01)s))
  (Rendering|Components|Light|SetIntensity :self %(moon)s :NewIntensity n)
  (Rendering|Components|SkyLight|SetIntensity :self (Class|SkyLight|GetLightComponent :self (Actor|GetActorOfClass :ActorClass "/Script/Engine.SkyLight")) :NewIntensity %(sky)s)
  (Rendering|SetSkyLuminanceFactor :self (Actor|GetComponentbyClass :self (Actor|GetActorOfClass :ActorClass "/Script/Engine.SkyAtmosphere") :ComponentClass "/Script/Engine.SkyAtmosphereComponent") :NewValue (Math|Color|MakeColor :R %(lum)s :G %(lum)s :B %(lumb)s :A 1.0))
  (Rendering|SetActorHiddenInGame :self (Actor|GetActorOfClass :ActorClass "/Script/Engine.VolumetricCloud") :bNewHidden night)
  (Rendering|Material|SetScalarParameterValue :Collection "/Game/Reclaimed/UI/MPC_Time" :ParameterName "InteriorMul" :ParameterValue %(interior)s)
  (for a (Actor|GetAllActorswithTag :Tag "nightsky")
    (Rendering|SetActorHiddenInGame :self a :bNewHidden (< n 0.6)))
  (for a (Actor|GetAllActorswithTag :Tag "nightpp")
    (Utilities|Casting|CastToPostProcessVolume a
      (:then
        (Class|PostProcessVolume|SetBlendWeight :self _aspost_process_volume :BlendWeight n))
      (:CastFailed)))
  (bind mist %(mist)s)
  (Rendering|Components|ExponentialHeightFog|SetFogDensity :self (Actor|GetComponentbyClass :self (Variables|Default|GetFog) :ComponentClass "/Script/Engine.ExponentialHeightFogComponent") :Value %(fog)s)
  (Class|AudioComponent|SetVolumeMultiplier :self %(ambday)s :VolumeMultiplier (* 0.3 (- 1.0 n)))
  (Class|AudioComponent|SetVolumeMultiplier :self %(ambnight)s :VolumeMultiplier (* 0.45 n))
  (Variables|Default|SetTimeNow (select night 3 (select (< h 10.0) 2 (select (< h 17.0) 1 0))))
  (Variables|Default|SetNight night)
  (if (and night (not %(was)s))
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "Night. Press F for your flashlight. The dead hunt in packs until dawn." :Secs 4.0))
  (if (and (not night) %(was)s)
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "Dawn. You made it through the night." :Secs 4.0))
  (Variables|Default|SetWasNight night)
  (if (< h 17.0)
    (Variables|Default|SetDuskWarned false))
  (if (and (and (>= h 18.0) (< h 19.0)) (not %(warned)s))
    (Variables|Default|SetDuskWarned true)
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "The sun is going down. Night falls in about an hour - get ready or get inside." :Secs 5.0)))''' % {
    'h': V('Hour'), 'up': C01('(- h 19.0)'), 'dn': C01('(- 6.25 h)'), 'fr01': C01('fr'), 'el01': C01('(/ el 10.0)'),
    'sun': LIGHT.format('(Variables|Default|GetSun)'), 'moon': LIGHT.format('(Variables|Default|GetMoon)'),
    'sky': LERP('1.0', '40.0', 'n'), 'lum': LERP('1.0', '0.04', 'n'), 'lumb': LERP('1.0', '0.052', 'n'), 'interior': LERP('1.0', '0.05', 'n'),
    'mist': C01('(- 1.0 (/ (select (> h 7.0) (- h 7.0) (- 7.0 h)) 2.0))'),
    'fog': LERP('(+ 0.025 (* 0.065 mist))', '0.012', 'n'),
    'ambday': AMB.format('ambday'), 'ambnight': AMB.format('ambnight'), 'was': V('WasNight'), 'warned': V('DuskWarned')})

# jump to an hour (tests, and anything that passes time: SetClock then the lighting follows at once)
FNS['SetClock'] = (['H:float'], '''(fn SetClock (H)
  (Variables|Default|SetHour H)
  (CallFunction|ApplyClock))''')
HOUR = '(Math|Float|Truncate %s)' % V('Hour')
MIN = '(Math|Float|Truncate (* (- %s (Math|Float|Truncate %s)) 60.0))' % (V('Hour'), V('Hour'))
WEAPON = ('(select (== %(w)s 1) %(pistol)s (select (== %(w)s 2) %(rifle)s (select (== %(w)s 3) "KNIFE" "UNARMED")))' % {
    'w': V('Weapon'),
    'pistol': cat('"PISTOL     "', '(Utilities|String|ToString(Integer) %s)' % V('AmmoP'), '" / "', '(Utilities|String|ToString(Integer) %s)' % V('ResP')),
    'rifle': cat('"RIFLE     "', '(Utilities|String|ToString(Integer) %s)' % V('AmmoR'), '" / "', '(Utilities|String|ToString(Integer) %s)' % V('ResR'))})
# game modes (bp/modes.py): the wave and what is left of it, or the distance to the extraction, and the F3 FPS counter, on the
# weapon box's second line (WBP_HUD.ModeText, bp/hud_mode.py)
NUM = lambda x: '(Utilities|String|ToString(Integer) %s)' % x  # noqa: E731
MODE = ('(select (== %(gm)s 1) %(surv)s (select (== %(gm)s 2) %(hunt)s ""))' % {
    'gm': V('GameMode'),
    'surv': cat('"WAVE "', NUM(V('WaveN')), '(select %s "   -   get ready" %s)' % (V('WaveBreak'), cat('"   -   "', NUM(V('WaveLeft')), '" LEFT"'))),
    'hunt': cat('"EXTRACTION   "', NUM('(Math|Float|Round (/ (Math|Vector|VectorLengthXY (- %s (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))) 100.0))' % V('ExtractLoc')), '" m"')})
FPS = '(select %s %s "")' % (V('ShowFps'), cat('(select (!= %s 0) "      " "")' % V('GameMode'), NUM('(Math|Float|Round %s)' % V('FpsS')), '" FPS"'))
FNS['WeaponHud'] = ([], '''(fn WeaponHud ()
  (Class|WBPHUD|SetWeaponText :self %s :T %s)
  (Class|WBPHUD|SetModeText :self %s :T %s))''' % (
    V('Hud'), cat(WEAPON, '"        "', pad2(HOUR), '":"', pad2(MIN), '(select (Variables|Default|GetNight) "  NIGHT" "")'),
    V('Hud'), cat(MODE, FPS)))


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
    for name in ('ClockTick', 'ApplyClock', 'ApplyTime', 'SetClock', 'WeaponHud'):
        call('write_graph_dsl', graph={'refPath': P + name}, code=FNS[name][1])
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    return out
