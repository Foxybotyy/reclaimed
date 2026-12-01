"""The main story, on top of the opening job (Stage 0 fuel cans, Stage 1 generator). Stage 2 is the story, Quest its step:
0 use the radio; 1 army amplifier, Scrapyard; 2 battery pack, factory hall; 3 antenna cable, a North Quarter flat; 4 rig the mast
on the tall tower's roof; 5 back to the radio; 6 hold the relay while the signal sends (waves of zombies moved in from far away,
progress only within 20 m of the radio), then StartEnding (Stage 3) as before. Props are placed by ue_quest.py (tags qamp, qbatt, qcable, qmast).
FlashTick: the muzzle flash (actor tag mflash) when the loaded ammo drops, and the crosshair: a dot always, ticks with a gun, opening
as you fire. Called from FPPlace (bp/fp_arms.py). QuestTick is called from MapTick (bp/map_fns.py), so run this before those two.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/story.py   (BUILD_WIDGETS = False on re-runs)"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
HP = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'
UMG = 'UMGToolSet.UMGToolSet.'
BUILD_WIDGETS = False
TICKS = ['CrossT', 'CrossB', 'CrossL', 'CrossR']
HOLD_SECS, HOLD_RADIUS, WAVE_SECS, WAVE_SIZE = 70.0, 2000.0, 12.0, 3
VARS = [('Quest', 'int'), ('HoldT', 'float'), ('HoldWave', 'float'), ('WaveN', 'int'), ('WaveLeft', 'int'), ('HoldWarn', 'float'), ('LastAmmo', 'int'), ('FlashT', 'float'), ('CrossGap', 'float')]
OBJ = [('QuestActor', '/Script/Engine.Actor'), ('MFlash', '/Script/Engine.Actor')]


def V(n):
    return '(Variables|Default|Get%s)' % n


def H(n):
    return '(Variables|WBP_HUD|Get%s)' % n


HUD = V('Hud')
PAWN = '(Game|GetPlayerPawn 0)'
PLOC = '(Transformation|GetActorLocation :self %s)' % PAWN


def toast(t, secs='7.0'):
    return '(Class|WBPHUD|ShowToast :self %s :T %s :Secs %s)' % (HUD, t, secs)


def nested(var, items, last):
    out = last
    for k, val in reversed(items):
        out = '(select (== %s %d) %s %s)' % (var, k, val, out)
    return out


LINES = {
    1: 'Army amplifier. Its cells are dead: the factory halls south of the old town should have a battery pack.',
    2: 'Heavy, but it holds a charge. Now antenna cable: the North Quarter flats were wired for the old network.',
    3: 'Enough cable for the mast on the tall tower. Nothing else clears the skyline. Find the stairs.',
    4: 'The mast is live. Get back to the relay radio and send the signal.',
}
OBJECTIVES = {
    0: 'Use the radio at the relay camp',
    1: 'Find the army signal amplifier in the Scrapyard',
    2: 'Find a battery pack in the factory halls',
    3: 'Find antenna cable in a North Quarter flat',
    4: 'Climb the tall tower and rig the antenna on the roof',
    5: 'Return to the relay radio and send the signal',
}
PROMPTS = {1: '[E]  Take the signal amplifier', 2: '[E]  Take the battery pack', 3: '[E]  Take the antenna cable', 4: '[E]  Rig the antenna'}
FNS = {}
FNS['BeginQuest'] = (['Q:int'], '''(fn BeginQuest (Q)
  (Variables|Default|SetQuest Q)
  (if (and (>= Q 1) (<= Q 4))
    (bind tagged (Actor|GetAllActorswithTag :Tag (Utilities|String|StringToName %s)))
    (Variables|Default|SetQuestActor (Utilities|Array|Get(acopy) tagged 0))
    (Rendering|SetActorHiddenInGame :self %s :bNewHidden false))
  (CallFunction|UpdateObjective)
  (CallFunction|SaveProgress :Note (> Q 0)))''' % (nested('Q', [(1, '"qamp"'), (2, '"qbatt"'), (3, '"qcable"')], '"qmast"'), V('QuestActor')))
# for testing: jump the story to a stage and step (no key is bound to it)
FNS['StoryJump'] = (['S:int', 'Q:int'], '''(fn StoryJump (S Q)
  (Variables|Default|SetStage S)
  (Variables|Default|SetFound (select (> S 0) 4 0))
  (CallFunction|BeginQuest :Q Q))''')
FNS['UpdateObjective'] = ([], '''(fn UpdateObjective ()
  (bind st %(stage)s)
  (Class|WBPHUD|SetObjective :self %(hud)s :T (select (== st 0) (Utilities|String|Append (Utilities|String|Append "Find fuel for the relay generator (" (Utilities|String|ToString(Integer) %(found)s)) "/4)")
    (select (== st 1) "Bring the fuel to the relay camp on the canal bridge"
      (select (== st 2) %(quest)s "Explore the city")))))''' % {
    'stage': V('Stage'), 'hud': HUD, 'found': V('Found'),
    'quest': nested(V('Quest'), [(k, '"%s"' % v) for k, v in OBJECTIVES.items()], '"Hold the relay while the signal sends"')})
FNS['FindTarget'] = ([], '''(fn FindTarget ()
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind cl (+ %(ploc)s (Math|Vector|MakeVector 0.0 0.0 64.0)))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (Variables|Default|SetTargetKind 0)
  (Variables|Default|SetBest (select %(tp)s 0.6 0.86))
  (Variables|Default|SetNearest 100000000.0)
  (bind st %(stage)s)
  (bind q %(quest)s)
  (if (== st 0)
    (for c %(cans)s
      (Utilities|IsValid c
        (:"Is Valid"
          (CallFunction|TryTarget :A c :Kind 1 :CL cl :Fwd fwd))
        (:"Is Not Valid")))
    (elif (== st 1)
      (CallFunction|TryTarget :A %(gen)s :Kind 2 :CL cl :Fwd fwd)
      (elif (== st 2)
        (if (or (== q 0) (== q 5))
          (CallFunction|TryTarget :A %(radio)s :Kind 3 :CL cl :Fwd fwd)
          (elif (and (>= q 1) (<= q 4))
            (CallFunction|TryTarget :A %(qa)s :Kind 4 :CL cl :Fwd fwd)))))))''' % {
    'ploc': PLOC, 'tp': V('ThirdPerson'), 'stage': V('Stage'), 'quest': V('Quest'), 'cans': V('Cans'), 'gen': V('Generator'), 'radio': V('Radio'), 'qa': V('QuestActor')})
FNS['UpdatePrompt'] = ([], '''(fn UpdatePrompt ()
  (bind tk %(kind)s)
  (bind near %(nearest)s)
  (Class|WBPHUD|SetDistance :self %(hud)s :T (select (< near 10000000.0) (Utilities|String|Append (Utilities|String|Append (select (== %(stage)s 0) "FUEL   " "OBJECTIVE   ") (Utilities|String|ToString(Integer) (Math|Float|Truncate (/ near 100.0)))) " m") ""))
  (Class|WBPHUD|SetPrompt :self %(hud)s :T %(prompt)s))''' % {
    'kind': V('TargetKind'), 'nearest': V('Nearest'), 'hud': HUD, 'stage': V('Stage'),
    'prompt': nested('tk', [(1, '"[E]  Pick up fuel can"'), (2, '"[E]  Fuel the generator"'), (3, '(select (== %s 0) "[E]  Use the radio" "[E]  Send the signal")' % V('Quest')),
                            (4, nested(V('Quest'), [(k, '"%s"' % v) for k, v in PROMPTS.items() if k < 4], '"%s"' % PROMPTS[4]))], '""')})
FNS['Interact'] = ([], '''(fn Interact ()
  (bind tk %(kind)s)
  (if (== tk 1)
    (Actor|DestroyActor :self %(target)s)
    (Variables|Default|SetFound (+ %(found)s 1))
    (Audio|PlaySound2D :Sound %(pick)s :VolumeMultiplier 0.8)
    (Variables|Default|SetStage (select (>= %(found)s 4) 1 0))
    %(cantoast)s
    (CallFunction|UpdateObjective)
    (CallFunction|SaveProgress :Note false)
    (elif (== tk 2)
      (Variables|Default|SetStage 2)
      (Audio|PlaySoundatLocation :Sound %(genstart)s :Location (Transformation|GetActorLocation :self %(gen)s))
      (Audio|SpawnSoundatLocation :Sound %(genloop)s :Location (Transformation|GetActorLocation :self %(gen)s) :VolumeMultiplier 0.9)
      (Variables|Default|SetLightOn true)
      %(gentoast)s
      (CallFunction|BeginQuest :Q 0)
      (elif (== tk 3)
        (if (== %(quest)s 0)
          %(radiotoast)s
          (Audio|PlaySound2D :Sound %(pick)s :VolumeMultiplier 0.6)
          (CallFunction|BeginQuest :Q 1)
          (else
            (Variables|Default|SetResP (+ %(resp)s 24))
            (Variables|Default|SetResR (+ %(resr)s 60))
            (Variables|Default|SetHoldT 0.0)
            (Variables|Default|SetHoldWave 3.0)
            (Variables|Default|SetWaveN 0)
            %(holdtoast)s
            (CallFunction|BeginQuest :Q 6)))
        (elif (== tk 4)
          (CallFunction|QuestTake))))))''' % {
    'kind': V('TargetKind'), 'target': V('Target'), 'found': V('Found'), 'pick': V('SndPickup'), 'gen': V('Generator'), 'genstart': V('SndGenStart'), 'genloop': V('SndGenLoop'),
    'quest': V('Quest'), 'resp': V('ResP'), 'resr': V('ResR'),
    'cantoast': toast('(select (>= %s 4) "That should be enough fuel." (Utilities|String|Append (Utilities|String|Append "Fuel can " (Utilities|String|ToString(Integer) %s)) "/4"))' % (V('Found'), V('Found')), '3.5'),
    'gentoast': toast('"The generator coughs, then catches. The radio lights up."', '5.0'),
    'radiotoast': toast('"A voice under the static: relay too weak... army amplifier... the convoy at the scrapyard..."', '9.0'),
    'holdtoast': toast('"It is sending. Spare ammo in the relay crate. The noise carries: they are coming. Stay close."', '8.0')})
FNS['QuestTake'] = ([], '''(fn QuestTake ()
  (bind q %(quest)s)
  (Rendering|SetActorHiddenInGame :self %(qa)s :bNewHidden (!= q 4))
  (Audio|PlaySound2D :Sound %(pick)s :VolumeMultiplier 0.8)
  %(line)s
  (if (== q 4)
    (Rendering|Components|Light|SetIntensity :self (Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) (Actor|GetAllActorswithTag :Tag "qlight") 0) :ComponentClass "/Script/Engine.PointLightComponent") :NewIntensity 600.0))
  (CallFunction|WakeNear :R 2500.0)
  (CallFunction|BeginQuest :Q (+ q 1)))''' % {
    'quest': V('Quest'), 'qa': V('QuestActor'), 'pick': V('SndPickup'),
    'line': toast(nested('q', [(k, '"%s"' % v) for k, v in LINES.items() if k < 4], '"%s"' % LINES[4]), '9.0')})
FNS['WakeNear'] = (['R:float'], '''(fn WakeNear (R)
  (bind p %s)
  (for z (Actor|GetAllActorswithTag :Tag "zombie")
    (if (< (Math|Vector|VectorLength (- (Transformation|GetActorLocation :self z) p)) R)
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (if (!= (Class|BPFeralDog|GetState :self _asbp_feral_dog) 3)
            (Class|BPFeralDog|SetState :self _asbp_feral_dog :State 1)))
        (:CastFailed)))))''' % PLOC)
# zombies more than 45 m from the player walk in from the ends of the bridge
FNS['Wave'] = ([], '''(fn Wave ()
  (bind p %(ploc)s)
  (Variables|Default|SetWaveLeft %(size)d)
  (for z (Actor|GetAllActorswithTag :Tag "zombie")
    (if (and (> %(left)s 0) (> (Math|Vector|VectorLength (- (Transformation|GetActorLocation :self z) p)) 4500.0))
      (Utilities|Casting|CastToBP_FeralDog z
        (:then
          (if (!= (Class|BPFeralDog|GetState :self _asbp_feral_dog) 3)
            (Variables|Default|SetWaveN (+ %(n)s 1))
            (Variables|Default|SetWaveLeft (- %(left)s 1))
            (Transformation|SetActorLocation :self z :NewLocation (Math|Vector|MakeVector %(x)s %(y)s 30.0) :bSweep false :bTeleport true)
            (Class|BPFeralDog|SetState :self _asbp_feral_dog :State 1)))
        (:CastFailed)))))''' % {
    'ploc': PLOC, 'size': WAVE_SIZE, 'left': V('WaveLeft'), 'n': V('WaveN'),
    'x': nested('(Math|Integer|% %s 6)' % V('WaveN') if False else '(- %s (* (/ %s 6) 6))' % (V('WaveN'), V('WaveN')), [(0, '-500.0'), (1, '500.0'), (2, '0.0'), (3, '-900.0'), (4, '900.0')], '-800.0'),
    'y': nested('(- %s (* (/ %s 6) 6))' % (V('WaveN'), V('WaveN')), [(0, '-1500.0'), (1, '-1500.0'), (2, '-900.0'), (3, '-2200.0'), (4, '-6700.0')], '-6700.0')})
FNS['CalmAll'] = ([], '''(fn CalmAll ()
  (for z (Actor|GetAllActorswithTag :Tag "zombie")
    (Utilities|Casting|CastToBP_FeralDog z
      (:then
        (if (== (Class|BPFeralDog|GetState :self _asbp_feral_dog) 1)
          (Class|BPFeralDog|SetState :self _asbp_feral_dog :State 4)))
      (:CastFailed))))''')
FNS['QuestTick'] = (['Dt:float'], '''(fn QuestTick (Dt)
  (CallFunction|PlayerSounds :Dt Dt)
  (Variables|Default|SetSaveT (- (Variables|Default|GetSaveT) Dt))
  (if (and (<= (Variables|Default|GetSaveT) 0.0) (and (!= %(stage)s 3) (not (and (== %(stage)s 2) (== %(quest)s 6)))))
    (if (Movement|IsMovingonGround :self (Actor|GetComponentbyClass :self %(pawn)s :ComponentClass "/Script/Engine.CharacterMovementComponent"))
      (CallFunction|SaveProgress :Note false)))
  (if (and (== %(stage)s 2) (== %(quest)s 6))
    (bind inrange (< (Math|Vector|VectorLength (- (Transformation|GetActorLocation :self %(radio)s) %(ploc)s)) %(R)s))
    (Variables|Default|SetHoldT (+ %(hold)s (select inrange Dt 0.0)))
    (Variables|Default|SetHoldWave (- %(wave)s Dt))
    (Variables|Default|SetHoldWarn (- %(warn)s Dt))
    (if (<= %(wave)s 0.0)
      (Variables|Default|SetHoldWave %(W)s)
      (CallFunction|Wave))
    (if (and (not inrange) (<= %(warn)s 0.0))
      (Variables|Default|SetHoldWarn 6.0)
      %(warntoast)s)
    (Class|WBPHUD|SetObjective :self %(hud)s :T (Utilities|String|Append (Utilities|String|Append (select inrange "Hold the relay: signal " "Back to the radio! Signal ") (Utilities|String|ToString(Integer) (Math|Float|Truncate (* (/ %(hold)s %(S)s) 100.0)))) "%%"))
    (if (>= %(hold)s %(S)s)
      (CallFunction|CalmAll)
      (CallFunction|StartEnding))))''' % {
    'stage': V('Stage'), 'quest': V('Quest'), 'radio': V('Radio'), 'ploc': PLOC, 'pawn': PAWN, 'R': HOLD_RADIUS, 'hold': V('HoldT'), 'wave': V('HoldWave'), 'warn': V('HoldWarn'), 'W': WAVE_SECS,
    'S': HOLD_SECS, 'hud': HUD, 'warntoast': toast('"The signal only holds while you stay by the radio."', '4.0')})
GUN = '(select (== %s 1) %s %s)' % (V('Weapon'), V('GunP'), V('GunR'))
FNS['FlashTick'] = ([], '''(fn FlashTick ()
  (bind dt (Utilities|Time|GetWorldDeltaSeconds))
  (bind w %(w)s)
  (bind armed (or (== w 1) (== w 2)))
  (bind tot (+ %(ap)s %(ar)s))
  (if (< tot %(last)s)
    (Variables|Default|SetFlashT 0.055)
    (Variables|Default|SetCrossGap (+ %(gap)s 7.0)))
  (Variables|Default|SetLastAmmo tot)
  (Variables|Default|SetFlashT (- %(ft)s dt))
  (bind g0 (- %(gap)s (* dt 30.0)))
  (Variables|Default|SetCrossGap (select (< g0 0.0) 0.0 (select (> g0 16.0) 16.0 g0)))
  (Class|WBPHUD|SetCross :self %(hud)s :Gap %(gap)s :Armed armed)
  (Utilities|IsValid %(fl)s
    (:"Is Valid"
      (Rendering|SetActorHiddenInGame :self %(fl)s :bNewHidden (or (not armed) (<= %(ft)s 0.0)))
      (if (and armed (> %(ft)s 0.0))
        (bind gun %(gun)s)
        (bind sk (Utilities|Casting|CastToSkeletalMeshComponent (Actor|GetComponentbyClass :self gun :ComponentClass "/Script/Engine.SkeletalMeshComponent")))
        (bind big (select (== w 1) 0.8 1.2))
        (Transformation|SetActorLocationAndRotation :self %(fl)s :NewLocation (Transformation|GetSocketLocation :self sk :InSocketName "Muzzle") :NewRotation (Math|Rotator|MakeRotfromX (Transformation|GetActorRightVector :self gun)) :bSweep false :bTeleport true)
        (Transformation|SetActorScale3D :self %(fl)s :NewScale3D (Math|Vector|MakeVector (* big (Math|Random|RandomFloatinRange :Min 0.28 :Max 0.4)) (* big (Math|Random|RandomFloatinRange :Min 0.13 :Max 0.18)) (* big (Math|Random|RandomFloatinRange :Min 0.13 :Max 0.18))))))
    (:"Is Not Valid"
      (Variables|Default|SetMFlash (Utilities|Array|Get(acopy) (Actor|GetAllActorswithTag :Tag "mflash") 0)))))''' % {
    'w': V('Weapon'), 'ap': V('AmmoP'), 'ar': V('AmmoR'), 'last': V('LastAmmo'), 'gap': V('CrossGap'), 'ft': V('FlashT'), 'hud': HUD, 'fl': V('MFlash'), 'gun': GUN})
HFNS = {}
_tick = '''  (Widget|Transform|SetRenderTranslation :self %s :Translation (Math|Vector2D|MakeVector2D :X %s :Y %s))
  (Widget|SetRenderOpacity :self %s :InOpacity (select Armed 1.0 0.0))'''
HFNS['SetCross'] = (['Gap:float', 'Armed:bool'], '(fn SetCross (Gap Armed)\n%s)' % '\n'.join([
    _tick % (H('CrossT'), '0.0', '(* Gap -1.0)', H('CrossT')), _tick % (H('CrossB'), '0.0', 'Gap', H('CrossB')),
    _tick % (H('CrossL'), '(* Gap -1.0)', '0.0', H('CrossL')), _tick % (H('CrossR'), 'Gap', '0.0', H('CrossR'))]))


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def graphs(bp, prefix, fns):
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=bp)}
    for name, (params, code) in fns.items():
        if name not in have:
            call('add_function_graph', blueprint=bp, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': prefix + name}, param_name=pn, param_type=pt, input_param=True)
    out = {}
    for name, (params, code) in fns.items():
        try:
            call('write_graph_dsl', graph={'refPath': prefix + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:700]
    return out


def run():
    if BUILD_WIDGETS:
        for name in TICKS:
            execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': {'refPath': '/Script/UMG.Image'}, 'widgetDisplayName': name, 'parentWidget': {'refPath': HP + 'WidgetTree.Root'}, 'childIndex': -1}))
            execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': {'refPath': HP + 'WidgetTree.' + name}, 'bIsVariable': True}))
        execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    out = graphs(WBP, HP, HFNS)
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    for n, c in OBJ:
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': BP, 'name': n, 'object_class': {'refPath': c}}))
    out.update(graphs(BP, P, FNS))
    call('compile_blueprint', blueprint=BP)
    return out
