"""Saving. BP_ReclaimedSave (a SaveGame, created by ue_save.py) holds the story, inventory, searched loot, ammo, needs, base,
time of day and where you stand; slot "reclaimed". SaveProgress autosaves at every story step (BeginQuest), every fuel can, every
60 s on the ground (QuestTick) and when you quit from the menu. LoadProgress is the menu's CONTINUE; NEW GAME deletes the slot and
reloads the map (those two buttons live in bp/menu_graph.py, run after this). A save made during the final hold resumes just before it (Quest 5); one made during the ending resumes after it.
Run after bp/story.py: python tools/ue/mcpcall.py --script tools/ue/bp/save_game.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
SAVE = {'refPath': '/Game/Reclaimed/Blueprints/BP_ReclaimedSave.BP_ReclaimedSave'}
MENU = {'refPath': '/Game/Reclaimed/UI/WBP_Menu.WBP_Menu'}
MP = '/Game/Reclaimed/UI/WBP_Menu.WBP_Menu:'
SLOT = '"reclaimed"'
SAVE_CLASS = '"/Game/Reclaimed/Blueprints/BP_ReclaimedSave.BP_ReclaimedSave_C"'
INTS = ['Stage', 'Quest', 'Found', 'AmmoP', 'AmmoR', 'ResP', 'ResR', 'Weapon', 'TimeNow', 'CanGone', 'Kills']
FLOATS = ['Health', 'Hunger', 'Thirst', 'Battery', 'PlayTime', 'Walked', 'Yaw', 'BedYaw']
BOOLS = ['BaseSet', 'LightOn', 'ThirdPerson']
VECS = ['PlayerLoc', 'BaseLoc', 'CrateLoc', 'RespawnLoc']
ARRAYS = [('Items', 'int'), ('LootSearched', 'bool')]
DIR_VARS = [('TimeNow', 'int'), ('SaveT', 'float'), ('CanI', 'int'), ('Mask', 'int')]


def V(n):
    return '(Variables|Default|Get%s)' % n


def S(n):
    return '(Class|BPReclaimedSave|Get%s :self sv)' % n


def put(n, val):
    return '(Class|BPReclaimedSave|Set%s :self sv :%s %s)' % (n, n, val)


BIT = '(select (== %(i)s 0) 1 (select (== %(i)s 1) 2 (select (== %(i)s 2) 4 8)))' % {'i': V('CanI')}
BIT1 = '(select (== %(i)s 1) 1 (select (== %(i)s 2) 2 (select (== %(i)s 3) 4 8)))' % {'i': V('CanI')}  # the same bit, counted after the step
SAVE_FIELDS = '\n  '.join(
    [put(n, V(n)) for n in INTS if n != 'CanGone'] + [put(n, V(n)) for n in FLOATS if n not in ('Yaw', 'BedYaw')] + [put(n, V(n)) for n in BOOLS] +
    [put(n, V(n)) for n in ('BaseLoc', 'RespawnLoc')] + [put(n, V(n)) for n, _ in ARRAYS] + [
        put('PlayerLoc', '(Transformation|GetActorLocation :self (Game|GetPlayerPawn 0))'),
        put('Yaw', '(.yaw (Transformation|GetActorRotation :self (Game|GetPlayerController 0)))'),
        put('BedYaw', '(.yaw (Transformation|GetActorRotation :self %s))' % V('BaseBed')),
        put('CrateLoc', '(Transformation|GetActorLocation :self %s)' % V('BaseCrate')),
        put('CanGone', V('Mask'))])
FNS = {}
FNS['SaveProgress'] = (['Note:bool'], '''(fn SaveProgress (Note)
  (if (or (not (Variables|Default|GetStarted)) (Variables|Default|GetFreeRoam))
    (return))
  (Variables|Default|SetMask 0)
  (Variables|Default|SetCanI 0)
  (for c %(cans)s
    (Variables|Default|SetCanI (+ %(cani)s 1))
    (Utilities|IsValid c
      (:"Is Valid")
      (:"Is Not Valid"
        (Variables|Default|SetMask (+ %(mask)s %(bit)s)))))
  (bind sv (Utilities|Casting|CastToBP_ReclaimedSave (SaveGame|CreateSaveGameObject :SaveGameClass %(cls)s)))
  %(fields)s
  (SaveGame|SaveGametoSlot :SaveGameObject sv :SlotName %(slot)s :UserIndex 0)
  (Variables|Default|SetSaveT 60.0)
  (if Note
    (Class|WBPHUD|ShowToast :self %(hud)s :T "Progress saved" :Secs 2.0)))''' % {
    'cans': V('Cans'), 'mask': V('Mask'), 'bit': BIT1, 'cani': V('CanI'), 'cls': SAVE_CLASS, 'fields': SAVE_FIELDS, 'slot': SLOT, 'hud': V('Hud')})
FNS['HasSave'] = ([], None)
LOAD_FIELDS = '\n    '.join(
    ['(Variables|Default|Set%s %s)' % (n, S(n)) for n in ('Found', 'AmmoP', 'AmmoR', 'ResP', 'ResR', 'TimeNow', 'Kills')] +
    ['(Variables|Default|Set%s %s)' % (n, S(n)) for n in ('Health', 'Hunger', 'Thirst', 'Battery', 'PlayTime', 'Walked')] +
    ['(Variables|Default|Set%s %s)' % (n, S(n)) for n in ('BaseSet', 'RespawnLoc', 'BaseLoc')] +
    ['(Variables|Default|Set%s %s)' % (n, S(n)) for n, _ in ARRAYS])
FNS['LoadProgress'] = ([], '''(fn LoadProgress ()
  (if (SaveGame|DoesSaveGameExist :SlotName %(slot)s :UserIndex 0)
    (bind sv (Utilities|Casting|CastToBP_ReclaimedSave (SaveGame|LoadGamefromSlot :SlotName %(slot)s :UserIndex 0)))
    (bind st %(sst)s)
    (Variables|Default|SetStage (select (== st 3) 4 st))
    %(fields)s
    (Variables|Default|SetMask %(scan)s)
    (Variables|Default|SetCanI 0)
    (for c %(cans)s
      (if (> (- %(mask)s (* (/ %(mask)s (* %(bit)s 2)) (* %(bit)s 2))) (- %(bit)s 1))
        (Actor|DestroyActor :self c))
      (Variables|Default|SetCanI (+ %(cani)s 1)))
    (if (>= st 2)
      (Variables|Default|SetLightOn true)
      (Audio|SpawnSoundatLocation :Sound %(genloop)s :Location (Transformation|GetActorLocation :self %(gen)s) :VolumeMultiplier 0.9))
    (if (or (>= st 3) (>= %(squest)s 5))
      (Rendering|Components|Light|SetIntensity :self (Actor|GetComponentbyClass :self (Utilities|Array|Get(acopy) (Actor|GetAllActorswithTag :Tag "qlight") 0) :ComponentClass "/Script/Engine.PointLightComponent") :NewIntensity 600.0)
      (Rendering|SetActorHiddenInGame :self (Utilities|Array|Get(acopy) (Actor|GetAllActorswithTag :Tag "qmast") 0) :bNewHidden false))
    (if %(sbase)s
      (Transformation|SetActorLocationAndRotation :self %(bed)s :NewLocation %(sbaseloc)s :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw %(sbedyaw)s) :bSweep false :bTeleport true)
      (Transformation|SetActorLocation :self %(crate)s :NewLocation %(scrate)s :bSweep false :bTeleport true)
      (Rendering|SetActorHiddenInGame :self %(bed)s :bNewHidden false)
      (Rendering|SetActorHiddenInGame :self %(crate)s :bNewHidden false))
    (CallFunction|ApplyTime :I %(stime)s)
    (if (!= %(stp)s %(tp)s)
      (CallFunction|ToggleTP :Pressed true))
    (CallFunction|Equip :W %(sw)s)
    (Transformation|SetActorLocation :self (Game|GetPlayerPawn 0) :NewLocation (+ %(sloc)s (Math|Vector|MakeVector 0.0 0.0 20.0)) :bSweep false :bTeleport true)
    (Pawn|SetControlRotation :self (Game|GetPlayerController 0) :NewRotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw %(syaw)s))
    (CallFunction|RefreshInv)
    (if (== st 2)
      (CallFunction|BeginQuest :Q (select (== %(squest)s 6) 5 %(squest)s))
      (else
        (CallFunction|UpdateObjective)))
    (Class|WBPHUD|ShowToast :self %(hud)s :T "Welcome back." :Secs 3.0)))''' % {
    'slot': SLOT, 'sst': S('Stage'), 'fields': LOAD_FIELDS, 'scan': S('CanGone'), 'cans': V('Cans'), 'mask': V('Mask'), 'bit': BIT, 'cani': V('CanI'),
    'genloop': V('SndGenLoop'), 'gen': V('Generator'), 'squest': S('Quest'), 'sbase': S('BaseSet'), 'bed': V('BaseBed'), 'crate': V('BaseCrate'),
    'sbaseloc': S('BaseLoc'), 'sbedyaw': S('BedYaw'), 'scrate': S('CrateLoc'), 'stime': S('TimeNow'), 'stp': S('ThirdPerson'), 'tp': V('ThirdPerson'),
    'sw': S('Weapon'), 'sloc': S('PlayerLoc'), 'syaw': S('Yaw'), 'hud': V('Hud')})
del FNS['HasSave']
# the menu: CONTINUE when a save exists and the game has not started, NEW GAME whenever there is something to start over from
HAS = '(SaveGame|DoesSaveGameExist :SlotName %s :UserIndex 0)' % SLOT
MFNS = {'SetStarted': (['B:bool'], '''(fn SetStarted (B)
  (bind has %s)
  (Widget|SetText(Text) :self (Variables|WBP_Menu|GetTxtPlay) :InText (Utilities|Text|ToText(String) (select B "RESUME" (select has "CONTINUE" "ENTER THE CITY"))))
  (if (or B has)
    (Widget|SetVisibility :self (Variables|WBP_Menu|GetBtnNew) :InVisibility "Visible")
    (else
      (Widget|SetVisibility :self (Variables|WBP_Menu|GetBtnNew) :InVisibility "Collapsed"))))''' % HAS)}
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
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=SAVE)}
    for names, t in ((INTS, 'int'), (FLOATS, 'float'), (BOOLS, 'bool'), (VECS, 'Vector')):
        for n in names:
            if n not in have:
                call('add_variable', blueprint=SAVE, name=n, type_name=t)
    for n, t in ARRAYS:
        if n not in have:
            call('add_variable', blueprint=SAVE, name=n, type_name=t, container_type='ARRAY')
    call('compile_blueprint', blueprint=SAVE)
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in DIR_VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    out.update(graphs(BP, P, FNS))
    call('compile_blueprint', blueprint=BP)
    out.update(graphs(MENU, MP, MFNS))
    call('compile_blueprint', blueprint=MENU)
    return out
