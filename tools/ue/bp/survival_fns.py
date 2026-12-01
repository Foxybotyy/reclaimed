"""Survival logic on the director (needs, scavenging, backpack + crafting, base).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/survival_fns.py

Items (index): 0 Canned food, 1 Water bottle, 2 Dirty water, 3 Cloth, 4 Scrap metal, 5 Batteries, 6 Bandage,
7 Water filter, 8 Metal pipe, 9 Base kit. Loot groups: 0 home, 1 kitchen, 2 work / shops, 3 industry / transport.
"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HIT = '(b{0} io{0} t{0} d{0} l{0} ip{0} n{0} in{0} pm{0} ha{0} hc{0} hb{0} bn{0} hi{0} ei{0} fi{0} ts{0} te{0})'


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


V = lambda n: '(Variables|Default|Get%s)' % n  # noqa: E731
HUD = V('Hud')
CL = lambda e, lo='0.0', hi='1.0': '(Math|Float|Clamp(Float) :Value %s :Min %s :Max %s)' % (e, lo, hi)  # noqa: E731
ITEM = lambda i: '(Utilities|Array|Get(acopy) %s %s)' % (V('Items'), i)  # noqa: E731
TOAST = lambda t, s='3.0': '(Class|WBPHUD|ShowToast :self %s :T %s :Secs %s)' % (HUD, t, s)  # noqa: E731
N = lambda i: '(Utilities|String|ToString(Integer) %s)' % ITEM(i)  # noqa: E731


def cat(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = '(Utilities|String|Append %s %s)' % (out, p)
    return out


FNS = {}
FNS['AddItem'] = (['I:int', 'D:int'], '''(fn AddItem (I D)
  (Utilities|Array|SetArrayElem :TargetArray %s :Index I :Item (+ %s D) :bSizeToFit false))''' % (V('Items'), '(Utilities|Array|Get(acopy) %s I)' % V('Items')))

FNS['CountItems'] = ([], '''(fn CountItems ()
  (Variables|Default|SetTotal 0)
  (for c %s
    (Variables|Default|SetTotal (+ %s c))))''' % (V('Items'), V('Total')))

FNS['SurvivalTick'] = (['Dt:float'], '''(fn SurvivalTick (Dt)
  (bind sprint (> (Math|Vector|VectorLengthXY (Transformation|GetVelocity :self (Game|GetPlayerPawn 0))) 550.0))
  (Variables|Default|SetHunger %s)
  (Variables|Default|SetThirst %s)
  (bind starving (or (<= %s 0.0) (<= %s 0.0)))
  (bind fed (and (> %s 0.5) (> %s 0.5)))
  (Variables|Default|SetHealth %s)
  (Variables|Default|SetBattery %s)
  (Class|WBPHUD|SetNeeds :self %s :H %s :T %s :Hp %s :B %s)
  (if (and (<= %s 0.0) %s)
    (Variables|Default|SetFlashOn false)
    (Rendering|SetVisibility :self (Actor|GetComponentbyClass :self %s :ComponentClass "/Script/Engine.SpotLightComponent") :bNewVisibility false :bPropagateToChildren false)
    %s))''' % (
    CL('(- %s (* Dt (select sprint 0.00065 0.00037)))' % V('Hunger')),
    CL('(- %s (* Dt (select sprint 0.0011 0.00055)))' % V('Thirst')),
    V('Hunger'), V('Thirst'), V('Hunger'), V('Thirst'),
    CL('(+ %s (* Dt (select starving -0.006 (select fed 0.0015 0.0))))' % V('Health')),
    CL('(- %s (* Dt (select %s 0.0009 0.0)))' % (V('Battery'), V('FlashOn'))),
    HUD, V('Hunger'), V('Thirst'), V('Health'), V('Battery'),
    V('Battery'), V('FlashOn'), V('Flashlight'),
    TOAST('"Flashlight battery is dead. Fit new batteries from the backpack (I)."')))

# the first place the player stands is where they come to if they black out before setting up a base
FNS['InitRespawn'] = ([], '''(fn InitRespawn ()
  (if (== %s (Math|Vector|MakeVector 0.0 0.0 0.0))
    (Variables|Default|SetRespawnLoc (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))))''' % V('RespawnLoc'))
# SurvivalTick runs first and regenerates a fed player, so a hit to exactly 0 would be back above 0 by now
FNS['CheckDeath'] = ([], '''(fn CheckDeath ()
  (if (<= %s 0.01)
    (Variables|Default|SetHealth 0.5)
    (Variables|Default|SetHunger %s)
    (Variables|Default|SetThirst %s)
    (Transformation|SetActorLocation :self (Game|GetPlayerPawn 0) :NewLocation %s :bSweep false :bTeleport true)
    %s))''' % (V('Health'), CL(V('Hunger'), '0.35'), CL(V('Thirst'), '0.35'), V('RespawnLoc'),
              TOAST('"You blacked out... and came to somewhere safe."', '4.0')))

GIVE = '''(Variables|Default|SetRoll (Math|Random|RandomFloat))
  (bind r (Variables|Default|GetRoll))
  (Variables|Default|SetPick (select (== K 1)
    (select (< r 0.45) 0 (select (< r 0.7) 1 (select (< r 0.8) 2 (select (< r 0.9) 3 -1))))
    (select (== K 2)
      (select (< r 0.3) 5 (select (< r 0.55) 4 (select (< r 0.7) 3 (select (< r 0.8) 1 -1))))
      (select (== K 3)
        (select (< r 0.45) 4 (select (< r 0.55) 3 (select (< r 0.7) 0 (select (< r 0.8) 1 (select (< r 0.9) 5 -1)))))
        (select (< r 0.3) 3 (select (< r 0.5) 0 (select (< r 0.65) 1 (select (< r 0.8) 5 (select (< r 0.9) 6 -1)))))))))
  (bind it (Variables|Default|GetPick))
  (CallFunction|CountItems)'''
GIVE_IF = '''(if (and (>= it 0) (< %s 30))
    (CallFunction|AddItem :I it :D 1)
    (Variables|Default|SetFoundTxt %s))''' % (V('Total'), cat(V('FoundTxt'), '"\n   + "', '(Utilities|Array|Get(acopy) %s it)' % V('ItemNames')))
FNS['GiveRandom'] = (['K:int'], '(fn GiveRandom (K)\n  %s\n  %s)' % (GIVE, GIVE_IF))
FNS['GiveMaybe'] = (['K:int'], '''(fn GiveMaybe (K)
  (if (< (Math|Random|RandomFloat) 0.45)
    (CallFunction|GiveRandom :K K)))''')

FNS['Search'] = (['I:int'], '''(fn Search (I)
  (if (not (Utilities|Array|Get(acopy) %s I))
    (Utilities|Array|SetArrayElem :TargetArray %s :Index I :Item true :bSizeToFit false)
    (Variables|Default|SetFoundTxt "")
    (CallFunction|GiveRandom :K (Utilities|Array|Get(acopy) %s I))
    (CallFunction|GiveMaybe :K (Utilities|Array|Get(acopy) %s I))
    (Audio|PlaySound2D :Sound %s :VolumeMultiplier 0.45 :PitchMultiplier 1.1)
    %s
    (CallFunction|RefreshInv)))''' % (
    V('LootSearched'), V('LootSearched'), V('LootKind'), V('LootKind'), V('SndPickup'),
    TOAST('(select (>= %s 30) "Your backpack is full (30 items)." (select (Utilities|String|IsEmpty %s) "Nothing useful here." %s))' % (V('Total'), V('FoundTxt'), cat('"Found:"', V('FoundTxt'))), '3.5')))

FNS['LootTick'] = (['Pressed:bool'], '''(fn LootTick (Pressed)
  (bind cm (Game|GetPlayerCameraManager 0))
  (bind fwd (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self cm)))
  (bind cl (Camera|GetCameraLocation :self cm))
  (bind reach (Math|Vector|DotProduct (- (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)) cl) fwd))
  (bind start (+ cl (* fwd (select %s reach 5.0))))
  (bind (hit ok) (Collision|LineTraceByChannel :Start start :End (+ start (* fwd 260.0)) :TraceChannel "TraceTypeQuery1" :bTraceComplex false :DrawDebugType "None" :bIgnoreSelf true))
  (bind %s (Collision|BreakHitResult hit))
  (bind idx (select (and (and ok (== %s 0)) (== hal %s)) hil -1))
  (Variables|Default|SetLootIdx idx)
  (if (>= idx 0)
    (Class|WBPHUD|SetPrompt :self %s :T (select (Utilities|Array|Get(acopy) %s idx) "Already searched" "[E]  Search"))
    (if Pressed
      (CallFunction|Search :I idx))))''' % (V('ThirdPerson'), HIT.format('l'), V('TargetKind'), V('LootActor'), HUD, V('LootSearched')))

FNS['BaseTick'] = (['Pressed:bool'], '''(fn BaseTick (Pressed)
  (bind near (and %s (< (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)) %s) 300.0)))
  (if (and (and near (== %s 0)) (< %s 0))
    (Class|WBPHUD|SetPrompt :self %s :T "[E]  Sleep until morning")
    (if Pressed
      (CallFunction|Sleep))))''' % (V('BaseSet'), V('BaseLoc'), V('TargetKind'), V('LootIdx'), HUD))

FNS['Sleep'] = ([], '''(fn Sleep ()
  (CallFunction|ApplyTime :I 2)
  (Variables|Default|SetHunger %s)
  (Variables|Default|SetThirst %s)
  (Variables|Default|SetHealth %s)
  (Variables|Default|SetRespawnLoc (+ %s (Math|Vector|MakeVector 0.0 0.0 100.0)))
  %s)''' % (CL('(- %s 0.12)' % V('Hunger')), CL('(- %s 0.18)' % V('Thirst')), CL('(+ %s 0.35)' % V('Health')), V('BaseLoc'),
           TOAST('"You slept until morning. You will wake up here if you black out."', '4.5')))

FNS['PlaceBase'] = ([], '''(fn PlaceBase ()
  (if (> %s 0)
    (CallFunction|AddItem :I 9 :D -1)
    (bind pawn (Game|GetPlayerPawn 0))
    (bind loc (Transformation|GetActorLocation :self pawn))
    (bind p (+ (+ loc (* (Transformation|GetActorForwardVector :self pawn) 160.0)) (Math|Vector|MakeVector 0.0 0.0 -95.0)))
    (Transformation|SetActorLocationAndRotation :self %s :NewLocation p :NewRotation (Transformation|GetActorRotation :self pawn) :bSweep false :bTeleport true)
    (Transformation|SetActorLocation :self %s :NewLocation (+ p (* (Transformation|GetActorRightVector :self pawn) 170.0)) :bSweep false :bTeleport true)
    (Rendering|SetActorHiddenInGame :self %s :bNewHidden false)
    (Rendering|SetActorHiddenInGame :self %s :bNewHidden false)
    (Variables|Default|SetBaseSet true)
    (Variables|Default|SetBaseLoc p)
    (Variables|Default|SetRespawnLoc loc)
    %s
    (CallFunction|RefreshInv)))''' % (ITEM(9), V('BaseBed'), V('BaseCrate'), V('BaseBed'), V('BaseCrate'),
                                       TOAST('"Base set up. Sleep in the bedroll to skip the night; you will wake up here if you black out."', '5.0')))

INV = cat(
    '"BACKPACK   "', '(Utilities|String|ToString(Integer) %s)' % V('Total'), '" / 30\n\n"',
    '"Canned food  x"', N(0), '"        [1] eat\n"',
    '"Water bottle  x"', N(1), '"       [2] drink\n"',
    '"Dirty water  x"', N(2), '"        [3] drink (risky)    [7] purify with the filter\n"',
    '"Bandage  x"', N(6), '"            [4] use\n"',
    '"Batteries  x"', N(5), '"          [0] fit in the flashlight\n"',
    '"Cloth  x"', N(3), '"     Scrap metal  x"', N(4), '"     Water filter  x"', N(7), '"\n"',
    '"Metal pipe  x"', N(8), '"     Base kit  x"', N(9), '"     [B] set up base here\n\n"',
    '"CRAFT\n"',
    '"[5] Bandage  (2 cloth)\n"',
    '"[6] Water filter  (1 cloth, 2 scrap)\n"',
    '"[8] Metal pipe  (3 scrap)  - fight off dogs\n"',
    '"[9] Base kit  (3 cloth, 2 scrap)\n\n"',
    '"I  close"')
FNS['RefreshInv'] = ([], '''(fn RefreshInv ()
  (CallFunction|CountItems)
  (Class|WBPHUD|SetInventory :self %s :S %s :Show %s))''' % (HUD, INV, V('InvOpen')))


def use(n, cond, body, msg):
    return (n, cond, body, msg)


# number key -> (condition, effects, toast)
USES = [
    (1, '(> %s 0)' % ITEM(0), '(CallFunction|AddItem :I 0 :D -1)\n      (Variables|Default|SetHunger %s)' % CL('(+ %s 0.4)' % V('Hunger')), '"Ate a can of food."'),
    (2, '(> %s 0)' % ITEM(1), '(CallFunction|AddItem :I 1 :D -1)\n      (Variables|Default|SetThirst %s)' % CL('(+ %s 0.45)' % V('Thirst')), '"Drank a bottle of water."'),
    (3, '(> %s 0)' % ITEM(2), '(CallFunction|AddItem :I 2 :D -1)\n      (Variables|Default|SetThirst %s)\n      (Variables|Default|SetHealth %s)' % (CL('(+ %s 0.3)' % V('Thirst')), CL('(- %s 0.12)' % V('Health'))), '"The water tasted foul. You feel sick."'),
    (4, '(> %s 0)' % ITEM(6), '(CallFunction|AddItem :I 6 :D -1)\n      (Variables|Default|SetHealth %s)' % CL('(+ %s 0.3)' % V('Health')), '"Bandaged your wounds."'),
    (5, '(>= %s 2)' % ITEM(3), '(CallFunction|AddItem :I 3 :D -2)\n      (CallFunction|AddItem :I 6 :D 1)', '"Crafted a bandage."'),
    (6, '(and (>= %s 1) (>= %s 2))' % (ITEM(3), ITEM(4)), '(CallFunction|AddItem :I 3 :D -1)\n      (CallFunction|AddItem :I 4 :D -2)\n      (CallFunction|AddItem :I 7 :D 1)', '"Crafted a water filter."'),
    (7, '(and (> %s 0) (> %s 0))' % (ITEM(2), ITEM(7)), '(CallFunction|AddItem :I 2 :D -1)\n      (CallFunction|AddItem :I 1 :D 1)', '"Filtered the dirty water into a clean bottle."'),
    (8, '(>= %s 3)' % ITEM(4), '(CallFunction|AddItem :I 4 :D -3)\n      (CallFunction|AddItem :I 8 :D 1)', '"Made a metal pipe. Click to swing it at dogs."'),
    (9, '(and (>= %s 3) (>= %s 2))' % (ITEM(3), ITEM(4)), '(CallFunction|AddItem :I 3 :D -3)\n      (CallFunction|AddItem :I 4 :D -2)\n      (CallFunction|AddItem :I 9 :D 1)', '"Packed a base kit. Press B to set it up."'),
    (0, '(> %s 0)' % ITEM(5), '(CallFunction|AddItem :I 5 :D -1)\n      (Variables|Default|SetBattery 1.0)', '"Fitted fresh batteries."'),
]


def use_chain():
    s = ''
    for i, (n, cond, body, msg) in enumerate(USES):
        head = '(if' if i == 0 else '(elif'
        s += '\n    %s (and (== N %d) %s)\n      %s\n      %s' % (head, n, cond, body, TOAST(msg))
    s += '\n      (else\n        %s)' % TOAST('"You don\'t have what that needs."')
    s += ')' * len(USES)
    return s


FNS['UseItem'] = (['N:int'], '(fn UseItem (N)%s\n  )' % use_chain())

KEYS = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine']
KP = lambda k: '(Game|Player|WasInputKeyJustPressed :self pc :Key "%s")' % k  # noqa: E731


def key_chain():
    s = ''
    for i, n in enumerate([1, 2, 3, 4, 5, 6, 7, 8, 9, 0]):
        head = '(if' if i == 0 else '(elif'
        s += '\n      %s %s\n        (CallFunction|UseItem :N %d)\n        (CallFunction|RefreshInv)' % (head, KP(KEYS[n]), n)
    s += '\n        (elif %s\n          (CallFunction|PlaceBase))' % KP('B')
    s += ')' * 10
    return s


FNS['InvTick'] = (['Toggle:bool'], '''(fn InvTick (Toggle)
  (bind pc (Game|GetPlayerController 0))
  (if Toggle
    (Variables|Default|SetInvOpen (not %s))
    (CallFunction|RefreshInv)
    (elif %s%s)))''' % (V('InvOpen'), V('InvOpen'), key_chain()))


def run():
    out = {}
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    # create every graph first: the functions call each other
    for name, (params, code) in FNS.items():
        g = {'refPath': P + name}
        if name not in have:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph=g, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in FNS.items():
        g = {'refPath': P + name}
        try:
            call('write_graph_dsl', graph=g, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:600]
    call('compile_blueprint', blueprint=BP)
    return out
