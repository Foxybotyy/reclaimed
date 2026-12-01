"""Game modes beyond the story (2026-11-09): HORDE SURVIVAL and NIGHT HUNT, picked on the home screen (bp/home.py PlayMode 2 / 3).
GameMode: 0 story / free roam, 1 horde survival, 2 night hunt. ModeTick runs from BP_FinTicker (bp/finisher.py writes it).
- Horde survival: endless night (clock frozen at 22:00). Waves of 4 + 3 x wave infected (36 at most) are brought in from out of
  sight (HordePass / BP_FeralDog.Summon, which also raises dead zombies in this mode). A wave is cleared when no infected is
  hunting for 2.5 s (or after 150 s); then 20 s to breathe, with spare ammo and a quarter of health back. Dying ends the run
  (best wave kept in the profile) and it starts again from wave 1.
- Night hunt: starts at 20:15; an extraction beacon (ExtractBeacon, tag extract, ue_modes.py) is put 130-220 m away on the
  navmesh and shown on the map. Reach it (4.5 m) before dawn (05:15) - the normal night hordes hunt you on the way. Best time
  kept in the profile. Dying or the dawn ends the run.
- F3 toggles an FPS counter on the HUD readout (smoothed).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/modes.py (before bp/horde.py, bp/clock.py, bp/dog.py, bp/home.py and bp/finisher.py)"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


def V(n):
    return '(Variables|Default|Get%s)' % n


def S(n, v):
    return '(Variables|Default|Set%s %s)' % (n, v)


def num(x):
    return '(Utilities|String|ToString(Integer) %s)' % x


def cat(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = '(Utilities|String|Append %s %s)' % (out, p)
    return out


def toast(t, secs='4.0'):
    return '(Class|WBPHUD|ShowToast :self %s :T %s :Secs %s)' % (V('Hud'), t, secs)


def clock(t):
    m = '(Math|Float|Truncate (/ %s 60.0))' % t
    s = '(- (Math|Float|Truncate %s) (* %s 60))' % (t, m)
    return cat(num(m), '":"', '(select (< %s 10) (Utilities|String|Append "0" %s) %s)' % (s, num(s), num(s)))


PAWN = '(Game|GetPlayerPawn 0)'
PL = '(Transformation|GetActorLocation :self %s)' % PAWN
BEACON_HIDE = '''(for b (Actor|GetAllActorswithTag :Tag "extract")
    (Rendering|SetActorHiddenInGame :self b :bNewHidden true))'''
CAND = V('Cand')
VARS = [('GameMode', 'int'), ('WaveN', 'int'), ('WaveLeft', 'int'), ('WaveT', 'float'), ('WaveBreak', 'bool'), ('ClearT', 'float'),
        ('CountT', 'float'), ('BestWave', 'int'), ('HuntT', 'float'), ('BestHunt', 'float'), ('ExtractLoc', 'Vector'),
        ('HuntFound', 'bool'), ('ShowFps', 'bool'), ('FpsS', 'float'), ('Cand', 'Vector'), ('SpawnPt', 'Vector')]
# GetRandomReachablePointinRadius is a pure node here: every use of its result draws a new point, so each draw is stored in Cand
# once and only Cand is tested and used (a failed draw is caught by the distance tests)
FNS = {}
FNS['GiveKit'] = ([], '''(fn GiveKit ()
  %s
  %s
  %s
  %s
  %s)''' % (S('AmmoP', '12'), S('ResP', '60'), S('AmmoR', '30'), S('ResR', '150'), S('Health', '1.0')))

FNS['StartSurvival'] = ([], '''(fn StartSurvival ()
  %(mode)s
  %(wave)s
  %(brk)s
  %(wt)s
  %(daylen)s
  (CallFunction|ApplyTime :I 3)
  (CallFunction|GiveKit)
  (CallFunction|Equip :W 2)
  %(toast)s)''' % {'mode': S('GameMode', '1'), 'wave': S('WaveN', '0'), 'brk': S('WaveBreak', 'true'), 'wt': S('WaveT', '6.0'),
                   'daylen': S('DayLen', '100000000.0'),
                   'toast': toast('"HORDE SURVIVAL - hold out as long as you can. The first wave comes in 6 seconds."', '5.0')})

FNS['StartHunt'] = ([], '''(fn StartHunt ()
  %(mode)s
  %(t)s
  %(daylen)s
  (CallFunction|ApplyTime :I 3)
  (CallFunction|SetClock :H 20.25)
  (CallFunction|GiveKit)
  (CallFunction|Equip :W 1)
  (bind pl %(pl)s)
  (bind feet (- pl (Math|Vector|MakeVector 0.0 0.0 90.0)))
  %(def)s
  %(nf)s
  (for z (Actor|GetAllActorswithTag :Tag "zombie")
    (if (not %(found)s)
      (bind (pt ok) (AI|Navigation|GetRandomReachablePointinRadius :Origin feet :Radius 22000.0))
      (Variables|Default|SetCand pt)
      (if (and (< (Math|Vector|VectorLengthXY (- %(cand)s pl)) 22100.0) (> (Math|Vector|VectorLengthXY (- %(cand)s pl)) (Math|Vector|VectorLengthXY (- %(ex)s pl))))
        %(set)s)
      %(yf)s))
  (for b (Actor|GetAllActorswithTag :Tag "extract")
    (Transformation|SetActorLocation :self b :NewLocation %(ex)s :bSweep false :bTeleport true)
    (Rendering|SetActorHiddenInGame :self b :bNewHidden false))
  %(toast)s)''' % {'mode': S('GameMode', '2'), 't': S('HuntT', '0.0'), 'daylen': S('DayLen', '0.0'), 'pl': PL,
                   'def': S('ExtractLoc', 'pl'), 'nf': S('HuntFound', 'false'), 'cand': CAND,
                   'found': V('HuntFound'), 'set': S('ExtractLoc', CAND), 'ex': V('ExtractLoc'),
                   'yf': S('HuntFound', '(> (Math|Vector|VectorLengthXY (- %s pl)) 13000.0)' % V('ExtractLoc')),
                   'toast': toast('"NIGHT HUNT - reach the extraction beacon before dawn (05:15). It is on your map (M)."', '6.0')})

FNS['SurvCount'] = ([], '''(fn SurvCount ()
  %s
  (for z (Actor|GetAllActorsofClass :ActorClass "/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog_C")
    (if (Actor|ActorHasTag :self z :Tag "zombie")
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (if (== (Class|BPFeralDog|GetState :self _asbp_feral_dog) 1)
            %s))
        (:CastFailed)))))''' % (S('WaveLeft', '0'), S('WaveLeft', '(+ %s 1)' % V('WaveLeft'))))

# one try per zombie, like HordePass, but a corpse that has lain for 6 s where the camera can't see it is raised too (BP_FeralDog.Raise)
FNS['SurvPass'] = (['Pl:Vector', 'Feet:Vector', 'Cf:Vector'], '''(fn SurvPass (Pl Feet Cf)
  (for z (Actor|GetAllActorsofClass :ActorClass "/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog_C")
    (if (and (< %(k)s %(want)s) (Actor|ActorHasTag :self z :Tag "zombie"))
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (bind st (Class|BPFeralDog|GetState :self _asbp_feral_dog))
          (bind far (> (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self z) Pl) 3000.0))
          (bind idle (and far (or (== st 0) (== st 4))))
          (bind corpse (and (== st 3) (and (> (Class|BPFeralDog|GetDeadT :self _asbp_feral_dog) 6.0) (not (Rendering|WasActorRecentlyRendered :self z :Tolerance 0.5)))))
          (if (or idle corpse)
            (bind (pt ok) (AI|Navigation|GetRandomReachablePointinRadius :Origin Feet :Radius 2600.0))
            (Variables|Default|SetCand pt)
            (bind rel (Math|Vector|MakeVector (- (.x %(cand)s) (.x Pl)) (- (.y %(cand)s) (.y Pl)) 0.0))
            (if (and (< (Math|Vector|VectorLengthXY rel) 2700.0) (and (> (Math|Vector|VectorLengthXY rel) 1300.0) (< (Math|Vector|DotProduct :A (Math|Vector|Normalize rel) :B Cf) 0.45)))
              %(k1)s
              (if corpse
                (Class|BPFeralDog|Raise :self _asbp_feral_dog :At %(cand)s)
                (else
                  (Class|BPFeralDog|Summon :self _asbp_feral_dog :At %(cand)s))))))
        (:CastFailed)))))''' % {'k': V('HordeK'), 'want': V('HordeWant'), 'k1': S('HordeK', '(+ %s 1)' % V('HordeK')), 'cand': CAND})

FNS['SurvWave'] = ([], '''(fn SurvWave ()
  (bind pl %(pl)s)
  (bind feet (- pl (Math|Vector|MakeVector 0.0 0.0 90.0)))
  (bind look (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self (Game|GetPlayerCameraManager 0))))
  (bind cf (Math|Vector|Normalize (Math|Vector|MakeVector (.x look) (.y look) 0.0)))
  (bind n (+ 4 (* %(wave)s 3)))
  (bind want (select (> n 36) 36 n))
  %(want)s
  %(k0)s
  (CallFunction|SurvPass :Pl pl :Feet feet :Cf cf)
  (CallFunction|SurvPass :Pl pl :Feet feet :Cf cf)
  (CallFunction|SurvPass :Pl pl :Feet feet :Cf cf)
  %(left)s
  (bind (snd si) (Utilities|Array|RandomArrayItem (Variables|Default|GetSndHorde)))
  (Audio|PlaySound2D :Sound snd :VolumeMultiplier 0.8 :PitchMultiplier 0.8)
  %(toast)s)''' % {'pl': PL, 'wave': V('WaveN'), 'want': S('HordeWant', 'want'), 'k0': S('HordeK', '0'), 'left': S('WaveLeft', V('HordeK')),
                   'toast': toast(cat('"WAVE "', num(V('WaveN')), '"  -  "', num(V('HordeK')), '" infected incoming"'), '4.0')})

FNS['SurvTick'] = (['Dt:float'], '''(fn SurvTick (Dt)
  %(wt)s
  %(ct)s
  (if (<= %(ctv)s 0.0)
    %(ct1)s
    (CallFunction|SurvCount))
  (if %(brk)s
    (if (<= %(wtv)s 0.0)
      %(wave)s
      %(nobrk)s
      %(wt150)s
      %(clear0)s
      (CallFunction|SurvWave))
    (else
      %(clear)s
      (if (or (> %(clearv)s 2.5) (<= %(wtv)s 0.0))
        %(yesbrk)s
        %(wt20)s
        %(best)s
        %(resp)s
        %(resr)s
        %(heal)s
        (CallFunction|SaveProfile)
        %(toast)s))))''' % {
    'wt': S('WaveT', '(- %s Dt)' % V('WaveT')), 'ct': S('CountT', '(- %s Dt)' % V('CountT')), 'ctv': V('CountT'), 'ct1': S('CountT', '1.0'),
    'brk': V('WaveBreak'), 'wtv': V('WaveT'), 'wave': S('WaveN', '(+ %s 1)' % V('WaveN')), 'nobrk': S('WaveBreak', 'false'),
    'wt150': S('WaveT', '150.0'), 'clear0': S('ClearT', '0.0'),
    'clear': S('ClearT', '(select (and (<= %s 0) (< %s 146.0)) (+ %s Dt) 0.0)' % (V('WaveLeft'), V('WaveT'), V('ClearT'))),
    'clearv': V('ClearT'), 'yesbrk': S('WaveBreak', 'true'), 'wt20': S('WaveT', '20.0'),
    'best': S('BestWave', '(select (> %s %s) %s %s)' % (V('WaveN'), V('BestWave'), V('WaveN'), V('BestWave'))),
    'resp': S('ResP', '(+ %s 12)' % V('ResP')), 'resr': S('ResR', '(+ %s 30)' % V('ResR')),
    'heal': S('Health', '(select (> (+ %s 0.25) 1.0) 1.0 (+ %s 0.25))' % (V('Health'), V('Health'))),
    'toast': toast(cat('"Wave "', num(V('WaveN')), '" cleared. Ammo and health topped up - next wave in 20 seconds."'), '5.0')})

FNS['HuntTick'] = (['Dt:float'], '''(fn HuntTick (Dt)
  %(t)s
  (bind d (Math|Vector|VectorLengthXY (- %(ex)s %(pl)s)))
  (bind h (Variables|Default|GetHour))
  (if (< d 450.0)
    %(m0)s
    %(best)s
    (CallFunction|SaveProfile)
    %(win)s
    %(hide)s
    (elif (and (>= h 5.25) (< h 12.0))
      %(m0)s
      %(lose)s
      %(hide)s)))''' % {
    't': S('HuntT', '(+ %s Dt)' % V('HuntT')), 'ex': V('ExtractLoc'), 'pl': PL, 'm0': S('GameMode', '0'),
    'best': S('BestHunt', '(select (or (<= %s 0.0) (< %s %s)) %s %s)' % (V('BestHunt'), V('HuntT'), V('BestHunt'), V('HuntT'), V('BestHunt'))),
    'win': toast(cat('"EXTRACTED in "', clock(V('HuntT')), '". You made it through the night.   Best: "', clock(V('BestHunt'))), '8.0'),
    'lose': toast('"Dawn broke before you reached the extraction. The run is over."', '8.0'), 'hide': BEACON_HIDE})

FNS['ModeTick'] = (['Dt:float'], '''(fn ModeTick (Dt)
  (CallFunction|DemoTick :Dt Dt)
  (if (Game|Player|WasInputKeyJustPressed :self (Game|GetPlayerController 0) :Key "F3")
    %(fps)s)
  %(fpss)s
  (if (and (== %(gm)s 1) (not (Variables|Default|GetMenuOpen)))
    (CallFunction|SurvTick :Dt Dt)
    (elif (and (== %(gm)s 2) (not (Variables|Default|GetMenuOpen)))
      (CallFunction|HuntTick :Dt Dt))))''' % {
    'fps': S('ShowFps', '(not %s)' % V('ShowFps')), 'gm': V('GameMode'),
    'fpss': S('FpsS', '(+ %s (* (- (/ 1.0 (select (> (Utilities|Time|GetWorldDeltaSeconds) 0.0001) (Utilities|Time|GetWorldDeltaSeconds) 0.016)) %s) 0.05))' % (V('FpsS'), V('FpsS')))})

FNS['CheckDeath'] = ([], '''(fn CheckDeath ()
  (if (<= %(hp)s 0.01)
    %(hp5)s
    %(hun)s
    %(thi)s
    (Transformation|SetActorLocation :self %(pawn)s :NewLocation %(rl)s :bSweep false :bTeleport true)
    (if (== %(gm)s 1)
      (bind feet (- %(rl)s (Math|Vector|MakeVector 0.0 0.0 90.0)))
      (for z (Actor|GetAllActorsofClass :ActorClass "/Game/Reclaimed/Blueprints/BP_FeralDog.BP_FeralDog_C")
        (Utilities|Casting|CastToBP_FeralDog z
          (:then
            (if (== (Class|BPFeralDog|GetState :self _asbp_feral_dog) 1)
              (Variables|Default|SetSpawnPt feet)
              (bind (q0 qo0) (AI|Navigation|GetRandomReachablePointinRadius :Origin feet :Radius 7000.0))
              (Variables|Default|SetCand q0)
              (if (and (< (Math|Vector|VectorLengthXY (- %(cand)s feet)) 7100.0) (> (Math|Vector|VectorLengthXY (- %(cand)s feet)) (Math|Vector|VectorLengthXY (- %(sp)s feet))))
                (Variables|Default|SetSpawnPt %(cand)s))
              (bind (q1 qo1) (AI|Navigation|GetRandomReachablePointinRadius :Origin feet :Radius 7000.0))
              (Variables|Default|SetCand q1)
              (if (and (< (Math|Vector|VectorLengthXY (- %(cand)s feet)) 7100.0) (> (Math|Vector|VectorLengthXY (- %(cand)s feet)) (Math|Vector|VectorLengthXY (- %(sp)s feet))))
                (Variables|Default|SetSpawnPt %(cand)s))
              (bind (q2 qo2) (AI|Navigation|GetRandomReachablePointinRadius :Origin feet :Radius 7000.0))
              (Variables|Default|SetCand q2)
              (if (and (< (Math|Vector|VectorLengthXY (- %(cand)s feet)) 7100.0) (> (Math|Vector|VectorLengthXY (- %(cand)s feet)) (Math|Vector|VectorLengthXY (- %(sp)s feet))))
                (Variables|Default|SetSpawnPt %(cand)s))
              (Class|BPFeralDog|Retire :self _asbp_feral_dog :At (select (> (Math|Vector|VectorLengthXY (- %(sp)s feet)) 2000.0) %(sp)s (Class|BPFeralDog|GetHome :self _asbp_feral_dog)))))
          (:CastFailed)))
      %(best)s
      (CallFunction|SaveProfile)
      %(survtoast)s
      %(w0)s
      %(brk)s
      %(wt)s
      %(hp1)s
      (elif (== %(gm)s 2)
        %(m0)s
        %(hunttoast)s
        %(hide)s
        (else
          %(toast)s)))))''' % {
    'cand': CAND, 'sp': V('SpawnPt'),
    'hp': V('Health'), 'hp5': S('Health', '0.5'), 'pawn': PAWN, 'rl': V('RespawnLoc'), 'gm': V('GameMode'),
    'hun': S('Hunger', '(select (< %s 0.35) 0.35 %s)' % (V('Hunger'), V('Hunger'))),
    'thi': S('Thirst', '(select (< %s 0.35) 0.35 %s)' % (V('Thirst'), V('Thirst'))),
    'best': S('BestWave', '(select (> %s %s) %s %s)' % (V('WaveN'), V('BestWave'), V('WaveN'), V('BestWave'))),
    'survtoast': toast(cat('"You fell on wave "', num(V('WaveN')), '".   Best: wave "', num(V('BestWave')), '".   Starting again..."'), '6.0'),
    'w0': S('WaveN', '0'), 'brk': S('WaveBreak', 'true'), 'wt': S('WaveT', '8.0'), 'hp1': S('Health', '1.0'), 'm0': S('GameMode', '0'),
    'hunttoast': toast('"You did not make it through the night. The run is over."', '6.0'), 'hide': BEACON_HIDE,
    'toast': toast('"You blacked out... and came to somewhere safe."', '4.0')})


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
    for name in ('GiveKit', 'SurvCount', 'SurvPass', 'SurvWave', 'StartSurvival', 'StartHunt', 'SurvTick', 'HuntTick', 'ModeTick', 'CheckDeath'):
        call('write_graph_dsl', graph={'refPath': P + name}, code=FNS[name][1])
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    return out
