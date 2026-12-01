"""Home screen and Survivors screen, part 4: the logic (assets: ue_home_setup.py, ue_home_stage.py; widgets: bp/home_widgets.py,
ue_home_ui.py). At start OpenMenu shows the home screen instead of the old menu: the game keeps running (a paused game never moved the
view to the stage: the Game Animation Sample's camera kept rendering), the player can't be hurt (HurtPlayer), the camera is BP_MenuStage's,
spawned down the sunlit alley, where the picked hero idles (MenuClips: loop, glances, a gesture when picked); its parts tick while
paused. Modes: STORY (continue the save or start), FREE ROAM (no objective, nothing saved), HORDE SURVIVAL / NIGHT HUNT (bp/modes.py,
their best runs are kept in the profile). SURVIVORS opens the roster (hidden since 2026-11-09: Ada is the only survivor, ue_ada_only.py); the pick is saved in slot "reclaimed_profile" and put on the pawn's VisualOverride child actor
when you play. SETTINGS opens the old menu over the home screen (its main button reads BACK). The ESC / TAB menu in play is unchanged.
The player controller (full tick) and camera manager keep ticking while paused, or the paused
camera never moves to the stage and the home page shows the view from the world origin. The player's own body (spawned
between the stage camera and the hero) is hidden while the home page is up; HeroFade shows it again in play.
Run after bp/save_game.py and bp/menu_graph.py (it rewrites the menu's BtnPlay): python tools/ue/mcpcall.py --script tools/ue/bp/home.py"""
import json

BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'
DBP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
DP = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
HOME = {'refPath': '/Game/Reclaimed/UI/WBP_Home.WBP_Home'}
HP = '/Game/Reclaimed/UI/WBP_Home.WBP_Home:'
SURV = {'refPath': '/Game/Reclaimed/UI/WBP_Survivors.WBP_Survivors'}
SP = '/Game/Reclaimed/UI/WBP_Survivors.WBP_Survivors:'
MENU = {'refPath': '/Game/Reclaimed/UI/WBP_Menu.WBP_Menu'}
MP = '/Game/Reclaimed/UI/WBP_Menu.WBP_Menu:'
SAVE_CLASS = '"/Game/Reclaimed/Blueprints/BP_ReclaimedSave.BP_ReclaimedSave_C"'
DIR_CLASS = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector_C'


def V(n):
    return '(Variables|Default|Get%s)' % n


def S(n, v):
    return '(Variables|Default|Set%s %s)' % (n, v)


def txt(widget, expr, cls=None):
    w = '(Variables|%s|Get%s)' % (cls, widget) if cls else widget
    return '(Widget|SetText(Text) :self %s :InText (Utilities|Text|ToText(String) %s))' % (w, expr)


def cat(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = '(Utilities|String|Append %s %s)' % (out, p)
    return out


def num(x):
    return '(Utilities|String|ToString(Integer) %s)' % x


def clock(t):
    """seconds -> h:mm"""
    hrs = '(Math|Float|Truncate (/ %s 3600.0))' % t
    mins = '(- (Math|Float|Truncate (/ %s 60.0)) (* %s 60))' % (t, hrs)
    return cat(num(hrs), '":"', '(select (< %s 10) (Utilities|String|Append "0" %s) %s)' % (mins, num(mins), num(mins)))


def mmss(t):
    """seconds -> m:ss"""
    m = '(Math|Float|Truncate (/ %s 60.0))' % t
    sec = '(- (Math|Float|Truncate %s) (* %s 60))' % (t, m)
    return cat(num(m), '":"', '(select (< %s 10) (Utilities|String|Append "0" %s) %s)' % (sec, num(sec), num(sec)))


def vis(widget, show, cls=None):
    w = '(Variables|%s|Get%s)' % (cls, widget) if cls else widget
    return '(Widget|SetVisibility :self %s :InVisibility "%s")' % (w, 'Visible' if show else 'Collapsed')


PC = '(Game|GetPlayerController 0)'
PAWN = '(Game|GetPlayerPawn 0)'
GET = '(Utilities|Array|Get(acopy) %s %s)'
STORY_LINE = ('(select (>= %(st)s 3) "Signal sent - the story is complete" (select (== %(st)s 2) %(relay)s %(fuel)s))' % {
    'st': V('SumStage'), 'relay': cat('"Relay repair   step "', num('(+ %s 1)' % V('SumQuest')), '" of 6"'),
    'fuel': cat('"Fuel found   "', num(V('SumFound')), '" / 4"')})

ORDER_FIRST = ['LoadProfile', 'SaveProfile', 'ReadSaveSummary', 'SpawnStage', 'StageClip', 'HomeStep', 'EnsureHomeW', 'EnsureSurvW', 'HideSurvW', 'KillStage']
DVARS = [('HeroIdx', 'int'), ('StageHeroIdx', 'int'), ('StageT', 'float'), ('StageBusy', 'bool'), ('HomeOpen', 'bool'), ('FreeRoam', 'bool'),
         ('Kills', 'int'), ('HasSave', 'bool'), ('SumFound', 'int'), ('SumKills', 'int'), ('SumTime', 'float'), ('SumStage', 'int'),
         ('SumQuest', 'int'), ('SumScrap', 'int')]
DOBJ = [('HomeW', '/Game/Reclaimed/UI/WBP_Home.WBP_Home_C'), ('SurvW', '/Game/Reclaimed/UI/WBP_Survivors.WBP_Survivors_C')]
F = {}
F['LoadProfile'] = ([], '''(fn LoadProfile ()
  (if (SaveGame|DoesSaveGameExist :SlotName "reclaimed_profile" :UserIndex 0)
    (bind sv (Utilities|Casting|CastToBP_ReclaimedSave (SaveGame|LoadGamefromSlot :SlotName "reclaimed_profile" :UserIndex 0)))
    (bind h (Class|BPReclaimedSave|GetHero :self sv))
    %s
    %s
    %s))''' % (S('HeroIdx', '(Math|Integer|Clamp(Integer) :Value h :Min 0 :Max (- (Utilities|Array|Length %s) 1))' % V('HeroClasses')),
             S('BestWave', '(Class|BPReclaimedSave|GetBestWave :self sv)'), S('BestHunt', '(Class|BPReclaimedSave|GetBestHunt :self sv)')))
F['SaveProfile'] = ([], '''(fn SaveProfile ()
  (bind sv (Utilities|Casting|CastToBP_ReclaimedSave (SaveGame|CreateSaveGameObject :SaveGameClass %s)))
  (Class|BPReclaimedSave|SetHero :self sv :Hero %s)
  (Class|BPReclaimedSave|SetBestWave :self sv :BestWave %s)
  (Class|BPReclaimedSave|SetBestHunt :self sv :BestHunt %s)
  (SaveGame|SaveGametoSlot :SaveGameObject sv :SlotName "reclaimed_profile" :UserIndex 0))''' % (SAVE_CLASS, V('HeroIdx'), V('BestWave'), V('BestHunt')))
F['ReadSaveSummary'] = ([], '''(fn ReadSaveSummary ()
  %(has)s
  (if %(hasv)s
    (bind sv (Utilities|Casting|CastToBP_ReclaimedSave (SaveGame|LoadGamefromSlot :SlotName "reclaimed" :UserIndex 0)))
    %(found)s
    %(kills)s
    %(time)s
    %(stage)s
    %(quest)s
    %(scrap)s
    (else
      %(f0)s
      %(k0)s
      %(t0)s
      %(s0)s
      %(q0)s
      %(c0)s)))''' % {
    'has': S('HasSave', '(SaveGame|DoesSaveGameExist :SlotName "reclaimed" :UserIndex 0)'), 'hasv': V('HasSave'),
    'found': S('SumFound', '(Class|BPReclaimedSave|GetFound :self sv)'), 'kills': S('SumKills', '(Class|BPReclaimedSave|GetKills :self sv)'),
    'time': S('SumTime', '(Class|BPReclaimedSave|GetPlayTime :self sv)'), 'stage': S('SumStage', '(Class|BPReclaimedSave|GetStage :self sv)'),
    'quest': S('SumQuest', '(Class|BPReclaimedSave|GetQuest :self sv)'),
    'scrap': S('SumScrap', GET % ('(Class|BPReclaimedSave|GetItems :self sv)', '4')),
    'f0': S('SumFound', '0'), 'k0': S('SumKills', '0'), 't0': S('SumTime', '0.0'), 's0': S('SumStage', '0'), 'q0': S('SumQuest', '0'), 'c0': S('SumScrap', '0')})
# NB: (not (Utilities|IsValid x)) compiles to a bare IsValid node and drops the if's body; use IsValid's own branches as the
# last step of a function instead (steps after it would be skipped on one path)
F['SpawnStage'] = ([], '''(fn SpawnStage ()
  (Utilities|IsValid %(stage)s
    (:"Is Valid")
    (:"Is Not Valid"
    (bind st (Game|SpawnActorfromClass :Class %(cls)s :SpawnTransform (Math|Transform|MakeTransform :Location %(loc)s :Rotation (Math|Rotator|MakeRotator :Roll 0.0 :Pitch 0.0 :Yaw %(yaw)s)) :CollisionHandlingOverride "AlwaysSpawn"))
    %(set)s
    (Actor|Tick|SetTickablewhenPaused :self st :bTickableWhenPaused true)
    (for c (Actor|GetComponentsByClass :self st :ComponentClass "/Script/Engine.ActorComponent")
      (Components|Tick|SetTickablewhenPaused :self c :bTickableWhenPaused true)))))''' % {
    'stage': V('MenuStage'), 'cls': V('MenuStageClass'), 'loc': V('StageLoc'), 'yaw': V('StageYaw'), 'set': S('MenuStage', 'st')})
F['StageClip'] = (['K:int'], '''(fn StageClip (K)
  (bind src (Utilities|Casting|CastToSkeletalMeshComponent (Actor|GetComponentbyClass :self %s :ComponentClass "/Script/Engine.SkeletalMeshComponent")))
  (bind clip %s)
  (Components|Animation|PlayAnimation :self src :NewAnimToPlay clip :bLooping (== K 0))
  %s)''' % (V('MenuStage'), GET % (V('MenuClips'), 'K'), S('StageT', '(select (== K 0) (Math|Random|RandomFloatinRange :Min 6.0 :Max 11.0) (- (Animation|GetPlayLength :self clip) 0.15))')))
F['StageHero'] = (['I:int', 'Gesture:bool'], '''(fn StageHero (I Gesture)
  (CallFunction|SpawnStage)
  (bind cac (Utilities|Casting|CastToChildActorComponent (Actor|GetComponentbyClass :self %(stage)s :ComponentClass "/Script/Engine.ChildActorComponent")))
  (ChildActorComponent|SetChildActorClass :self cac :InClass %(cls)s)
  (bind ch (Class|ChildActorComponent|GetChildActor :self cac))
  (Actor|Tick|SetTickablewhenPaused :self ch :bTickableWhenPaused true)
  (for c (Actor|GetComponentsByClass :self ch :ComponentClass "/Script/Engine.ActorComponent")
    (Components|Tick|SetTickablewhenPaused :self c :bTickableWhenPaused true))
  %(seti)s
  (CallFunction|StageClip :K (select Gesture 4 0))
  %(busy)s)''' % {'stage': V('MenuStage'), 'cls': GET % (V('HeroClasses'), 'I'), 'seti': S('StageHeroIdx', 'I'), 'busy': S('StageBusy', 'Gesture')})
# called by WBP_Home / WBP_Survivors every frame (the director doesn't tick while paused): idle loop, now and then a glance
F['HomeTick'] = (['Dt:float'], '''(fn HomeTick (Dt)
  (Utilities|IsValid %s
    (:"Is Valid"
      (CallFunction|HomeStep :Dt Dt))
    (:"Is Not Valid")))''' % V('MenuStage'))
F['HomeStep'] = (['Dt:float'], '''(fn HomeStep (Dt)
  %s
  (if (<= %s 0.0)
    (if %s
      (CallFunction|StageClip :K 0)
      %s
      (else
        (CallFunction|StageClip :K (Math|Random|RandomIntegerinRange :Min 1 :Max 3))
        %s))))''' % (S('StageT', '(- %s Dt)' % V('StageT')), V('StageT'), V('StageBusy'), S('StageBusy', 'false'), S('StageBusy', 'true')))
F['EnsureHomeW'] = ([], '''(fn EnsureHomeW ()
  (Utilities|IsValid %(hw)s
    (:"Is Valid")
    (:"Is Not Valid"
      %(newhome)s
      (Class|WBPHome|SetDirector :self %(hw)s :Director self)
      (UserInterface|Viewport|AddtoViewport :self %(hw)s :ZOrder 20))))''' % {
    'hw': V('HomeW'), 'newhome': S('HomeW', '(UserInterface|CreateWidget :Class "/Game/Reclaimed/UI/WBP_Home.WBP_Home_C" :OwningPlayer %s)' % PC)})
F['EnsureSurvW'] = ([], '''(fn EnsureSurvW ()
  (Utilities|IsValid %(sw)s
    (:"Is Valid")
    (:"Is Not Valid"
      %(newsurv)s
      (Class|WBPSurvivors|SetDirector :self %(sw)s :Director self)
      (UserInterface|Viewport|AddtoViewport :self %(sw)s :ZOrder 21))))''' % {
    'sw': V('SurvW'), 'newsurv': S('SurvW', '(UserInterface|CreateWidget :Class "/Game/Reclaimed/UI/WBP_Survivors.WBP_Survivors_C" :OwningPlayer %s)' % PC)})
F['HideSurvW'] = ([], '''(fn HideSurvW ()
  (Utilities|IsValid %s
    (:"Is Valid"
      %s)
    (:"Is Not Valid")))''' % (V('SurvW'), vis(V('SurvW'), False)))
F['KillStage'] = ([], '''(fn KillStage ()
  (Utilities|IsValid %s
    (:"Is Valid"
      (Actor|DestroyActor :self %s))
    (:"Is Not Valid")))''' % (V('MenuStage'), V('MenuStage')))
F['ShowHome'] = ([], '''(fn ShowHome ()
  (CallFunction|LoadProfile)
  (CallFunction|ReadSaveSummary)
  (CallFunction|StageHero :I %(hi)s :Gesture false)
  (bind pc %(pc)s)
  (CallFunction|EnsureHomeW)
  %(hidemenu)s
  %(showhome)s
  (Class|WBPHome|Refresh :self %(hw)s)
  %(hidehud)s
  (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget %(stage)s :BlendTime 0.0 :BlendFunc "VTBlend_Linear" :BlendExp 0.0)
  %(open)s
  %(menuopen)s
  (Rendering|SetActorHiddenInGame :self %(pawn)s :bNewHidden true)
  (for a (Actor|GetAttachedActors :self %(pawn)s)
    (Rendering|SetActorHiddenInGame :self a :bNewHidden true))
  (Class|PlayerController|SetShouldPerformFullTickwhenPaused :self pc :bShouldPerformFullTickWhenPaused true)
  (Actor|Tick|SetTickablewhenPaused :self pc :bTickableWhenPaused true)
  (Actor|Tick|SetTickablewhenPaused :self (Game|GetPlayerCameraManager 0) :bTickableWhenPaused true)
  (Game|SetGamePaused false)
  (Class|PlayerController|SetShowMouseCursor :self pc :bShowMouseCursor true)
  (Input|SetInputModeUIOnly :PlayerController pc :InWidgetToFocus %(hw)s :InMouseLockMode "DoNotLock" :bFlushInput true))''' % {
    'hi': V('HeroIdx'), 'pc': PC, 'hw': V('HomeW'), 'pawn': PAWN,
    'showhome': vis(V('HomeW'), True), 'hidehud': vis(V('Hud'), False), 'hidemenu': vis(V('Menu'), False), 'stage': V('MenuStage'), 'open': S('HomeOpen', 'true'),
    'menuopen': S('MenuOpen', 'true')})
F['ApplyHero'] = (['I:int'], '''(fn ApplyHero (I)
  (for c (Actor|GetComponentsbyTag :self %(pawn)s :ComponentClass "/Script/Engine.ChildActorComponent" :Tag "VisualOverride")
    (ChildActorComponent|SetChildActorClass :self (Utilities|Casting|CastToChildActorComponent c) :InClass %(cls)s))
  (Rendering|SetVisibility :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)) :bNewVisibility false :bPropagateToChildren false)
  (CallFunction|FindHeroBody))''' % {'pawn': PAWN, 'cls': GET % (V('HeroClasses'), 'I')})
F['LeaveHome'] = ([], '''(fn LeaveHome ()
  (bind pc %(pc)s)
  %(hidehome)s
  (CallFunction|HideSurvW)
  %(showhud)s
  (CallFunction|ApplyHero :I %(hi)s)
  (CallFunction|KillStage)
  (if %(tp)s
    (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget %(pawn)s :BlendTime 0.0 :BlendFunc "VTBlend_Linear" :BlendExp 0.0)
    (else
      (CallFunction|UpdateFPCam)
      (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget %(tpcam)s :BlendTime 0.0 :BlendFunc "VTBlend_Linear" :BlendExp 0.0)))
  %(closed)s
  (CallFunction|CloseMenu))''' % {
    'pc': PC, 'hidehome': vis(V('HomeW'), False), 'sw': V('SurvW'), 'hidesurv': vis(V('SurvW'), False), 'showhud': vis(V('Hud'), True),
    'hi': V('HeroIdx'), 'stage': V('MenuStage'), 'tp': V('ThirdPerson'), 'pawn': PAWN, 'tpcam': V('TPCam'), 'closed': S('HomeOpen', 'false')})
F['PlayMode'] = (['M:int'], '''(fn PlayMode (M)
  (bind cont (and (== M 0) %(has)s))
  (CallFunction|LeaveHome)
  (if (>= M 1)
    %(free)s
    %(hide1)s
    %(hide2)s
    %(hide3)s
    (if (== M 1)
      (Class|WBPHUD|ShowToast :self %(hud)s :T "Free roam. The whole city is yours, nothing is saved." :Secs 5.0)
      (elif (== M 2)
        (CallFunction|StartSurvival)
        (else
          (CallFunction|StartHunt))))
    (else
      (if cont
        (CallFunction|LoadProgress)))))''' % {
    'has': V('HasSave'), 'free': S('FreeRoam', 'true'), 'hud': V('Hud'),
    'hide1': vis('(Class|WBPHUD|GetObjectivePanel :self %s)' % V('Hud'), False), 'hide2': vis('(Class|WBPHUD|GetObjectiveBox :self %s)' % V('Hud'), False),
    'hide3': vis('(Class|WBPHUD|GetObjectiveAccent :self %s)' % V('Hud'), False)})
F['NewStory'] = ([], '''(fn NewStory ()
  (SaveGame|DeleteGameinSlot :SlotName "reclaimed" :UserIndex 0)
  (Game|OpenLevel(byName) :LevelName "City"))''')
F['OpenSurvivors'] = ([], '''(fn OpenSurvivors ()
  (bind pc %(pc)s)
  (CallFunction|EnsureSurvW)
  (Class|WBPSurvivors|SetPick :self %(sw)s :Pick %(hi)s)
  (Class|WBPSurvivors|Refresh :self %(sw)s)
  %(hidehome)s
  %(showsurv)s
  (Input|SetInputModeUIOnly :PlayerController pc :InWidgetToFocus %(sw)s :InMouseLockMode "DoNotLock" :bFlushInput true))''' % {
    'pc': PC, 'sw': V('SurvW'),
    'hi': V('HeroIdx'), 'hidehome': vis(V('HomeW'), False), 'showsurv': vis(V('SurvW'), True)})
F['PreviewHero'] = (['I:int'], '''(fn PreviewHero (I)
  (CallFunction|StageHero :I I :Gesture true))''')
F['CloseSurvivors'] = ([], '''(fn CloseSurvivors ()
  (if (!= %(shi)s %(hi)s)
    (CallFunction|StageHero :I %(hi)s :Gesture false))
  %(hidesurv)s
  %(showhome)s
  (Class|WBPHome|Refresh :self %(hw)s)
  (Input|SetInputModeUIOnly :PlayerController %(pc)s :InWidgetToFocus %(hw)s :InMouseLockMode "DoNotLock" :bFlushInput true))''' % {
    'shi': V('StageHeroIdx'), 'hi': V('HeroIdx'), 'hidesurv': vis(V('SurvW'), False), 'showhome': vis(V('HomeW'), True), 'hw': V('HomeW'), 'pc': PC})
F['ConfirmHero'] = (['I:int'], '''(fn ConfirmHero (I)
  %s
  (CallFunction|SaveProfile)
  (CallFunction|CloseSurvivors))''' % S('HeroIdx', 'I'))
F['OpenSettings'] = ([], '''(fn OpenSettings ()
  %(show)s
  (Class|WBPMenu|SetStarted :self %(menu)s :B true)
  (Widget|SetText(Text) :self (Class|WBPMenu|GetTxtPlay :self %(menu)s) :InText (Utilities|Text|ToText(String) "BACK"))
  (Input|SetInputModeUIOnly :PlayerController %(pc)s :InWidgetToFocus %(menu)s :InMouseLockMode "DoNotLock" :bFlushInput true))''' % {
    'show': vis(V('Menu'), True), 'menu': V('Menu'), 'pc': PC})
F['CloseSettings'] = ([], '''(fn CloseSettings ()
  %s
  (Input|SetInputModeUIOnly :PlayerController %s :InWidgetToFocus %s :InMouseLockMode "DoNotLock" :bFlushInput true))''' % (vis(V('Menu'), False), PC, V('HomeW')))
F['AddKill'] = ([], '''(fn AddKill ()
  %s)''' % S('Kills', '(+ %s 1)' % V('Kills')))
# the start of the game shows the home screen; later (ESC / TAB) the old pause menu
F = {k: F[k] for k in [n for n in ORDER_FIRST if n in F] + [n for n in F if n not in ORDER_FIRST]}
F['OpenMenu'] = ([], '''(fn OpenMenu ()
  (if (not %(started)s)
    (CallFunction|ShowHome)
    (else
      (bind pc %(pc)s)
      %(show)s
      (Class|WBPMenu|SetStarted :self %(menu)s :B %(started)s)
      %(menuopen)s
      (Game|SetGamePaused true)
      (Class|PlayerController|SetShowMouseCursor :self pc :bShowMouseCursor true)
      (Input|SetInputModeUIOnly :PlayerController pc :InWidgetToFocus %(menu)s :InMouseLockMode "DoNotLock" :bFlushInput true))))''' % {
    'started': V('Started'), 'pc': PC, 'show': vis(V('Menu'), True), 'menu': V('Menu'), 'menuopen': S('MenuOpen', 'true')})

D = '(Variables|Default|GetDirector)'
HCLS = 'WBP_Home'
HOME_FNS = {'Refresh': ([], '''(fn Refresh ()
  (bind d %(d)s)
  (bind hi (Class|BPGameDirector|GetHeroIdx :self d))
  (bind has (Class|BPGameDirector|GetHasSave :self d))
  (bind story %(story)s)
  %(name)s
  %(bio)s
  %(scrap)s
  %(fuel)s
  %(time)s
  %(p1)s
  %(p2)s
  %(p3)s
  %(storysub)s
  %(playmode)s
  %(nosurv)s
  (if has
    %(newon)s
    (else
      %(newoff)s))
  (Button|Appearance|SetBackgroundColor :self (Variables|WBP_Home|GetBtnStory) :InBackgroundColor (select (== (Variables|Default|GetMode) 0) %(hi_c)s %(lo_c)s))
  (Button|Appearance|SetBackgroundColor :self (Variables|WBP_Home|GetBtnFree) :InBackgroundColor (select (== (Variables|Default|GetMode) 1) %(hi_c)s %(lo_c)s))
  (Button|Appearance|SetBackgroundColor :self (Variables|WBP_Home|GetBtnHorde) :InBackgroundColor (select (== (Variables|Default|GetMode) 2) %(hi_c)s %(lo_c)s))
  (Button|Appearance|SetBackgroundColor :self (Variables|WBP_Home|GetBtnNight) :InBackgroundColor (select (== (Variables|Default|GetMode) 3) %(hi_c)s %(lo_c)s))
  %(hordesub)s
  %(nightsub)s)''' % {
    'd': D, 'story': STORY_LINE.replace('(Variables|Default|GetSum', '(Class|BPGameDirector|GetSum').replace(')', ')').replace('GetSumStage)', 'GetSumStage :self d)').replace('GetSumQuest)', 'GetSumQuest :self d)').replace('GetSumFound)', 'GetSumFound :self d)'),
    'name': txt('TxtSurvName', GET % ('(Class|BPGameDirector|GetHeroNames :self d)', 'hi'), HCLS),
    'bio': txt('TxtSurvBio', GET % ('(Class|BPGameDirector|GetHeroBios :self d)', 'hi'), HCLS),
    'scrap': txt('TxtScrap', cat('"SCRAP   "', num('(Class|BPGameDirector|GetSumScrap :self d)')), HCLS),
    'fuel': txt('TxtFuel', cat('"FUEL   "', num('(Class|BPGameDirector|GetSumFound :self d)'), '" / 4"'), HCLS),
    'time': txt('TxtTime', cat('"SURVIVED   "', clock('(Class|BPGameDirector|GetSumTime :self d)')), HCLS),
    'p1': txt('TxtProg1', '(select has story "No story yet. Start one on the right.")', HCLS),
    'p2': txt('TxtProg2', cat('"Infected and wolves down   "', num('(Class|BPGameDirector|GetSumKills :self d)')), HCLS),
    'p3': txt('TxtProg3', cat('"Time survived   "', clock('(Class|BPGameDirector|GetSumTime :self d)')), HCLS),
    'storysub': txt('TxtStorySub', '(select has (Utilities|String|Append "CONTINUE   " story) "Find fuel, fix the mast, send the signal")', HCLS),
    'playmode': txt('TxtPlayMode', '(select (== (Variables|Default|GetMode) 1) "FREE ROAM" (select (== (Variables|Default|GetMode) 2) "HORDE SURVIVAL" (select (== (Variables|Default|GetMode) 3) "NIGHT HUNT" (select has "STORY   CONTINUE" "STORY   NEW"))))', HCLS),
    'hordesub': txt('TxtHordeSub', '(select (> (Class|BPGameDirector|GetBestWave :self d) 0) %s "Endless waves of the dead, all night")' % cat('"Endless waves     BEST: WAVE "', num('(Class|BPGameDirector|GetBestWave :self d)')), HCLS),
    'nightsub': txt('TxtNightSub', '(select (> (Class|BPGameDirector|GetBestHunt :self d) 0.0) %s "Reach the extraction before dawn")' % cat('"Reach the extraction     BEST: "', mmss('(Class|BPGameDirector|GetBestHunt :self d)')), HCLS),
    'nosurv': vis('(Variables|WBP_Home|GetBtnSurvivors)', False),
    'newon': vis('(Variables|WBP_Home|GetBtnNewStory)', True), 'newoff': vis('(Variables|WBP_Home|GetBtnNewStory)', False),
    'hi_c': '(Utilities|Struct|MakeLinearColor :R 1.0 :G 0.62 :B 0.25 :A 1.0)', 'lo_c': '(Utilities|Struct|MakeLinearColor :R 1.0 :G 1.0 :B 1.0 :A 1.0)'})}
NOTE = lambda s: txt('TxtNote', '"%s"' % s, HCLS)  # noqa: E731
HOME_EVENTS = {
    'Tick': '''(event UserInterface|EventTick (MyGeometry InDeltaTime)
  (Class|BPGameDirector|HomeTick :self %s :Dt InDeltaTime))''' % D,
    'BtnStory': '''(event OnClicked(BtnStory)
  (Variables|Default|SetMode 0)
  %s
  (CallFunction|Refresh))''' % NOTE(''),
    'BtnFree': '''(event OnClicked(BtnFree)
  (Variables|Default|SetMode 1)
  %s
  (CallFunction|Refresh))''' % NOTE(''),
    'BtnHorde': '''(event OnClicked(BtnHorde)
  (Variables|Default|SetMode 2)
  %s
  (CallFunction|Refresh))''' % NOTE('Night falls for good. Hold out against wave after wave.'),
    'BtnNight': '''(event OnClicked(BtnNight)
  (Variables|Default|SetMode 3)
  %s
  (CallFunction|Refresh))''' % NOTE('Cross the city to the extraction beacon before 05:15.'),
    'BtnPlay': '''(event OnClicked(BtnPlay)
  (Class|BPGameDirector|PlayMode :self %s :M (Variables|Default|GetMode)))''' % D,
    'BtnNewStory': '''(event OnClicked(BtnNewStory)
  %s)''' % vis('(Variables|WBP_Home|GetConfirmPanel)', True),
    'BtnYes': '''(event OnClicked(BtnYes)
  (Class|BPGameDirector|NewStory :self %s))''' % D,
    'BtnNo': '''(event OnClicked(BtnNo)
  %s)''' % vis('(Variables|WBP_Home|GetConfirmPanel)', False),
    'BtnSurvivors': '''(event OnClicked(BtnSurvivors)
  (Class|BPGameDirector|OpenSurvivors :self %s))''' % D,
    'BtnSettings': '''(event OnClicked(BtnSettings)
  (Class|BPGameDirector|OpenSettings :self %s))''' % D,
    'BtnHelp': '''(event OnClicked(BtnHelp)
  %s)''' % vis('(Variables|WBP_Home|GetHelpPanel)', True),
    'BtnHelpClose': '''(event OnClicked(BtnHelpClose)
  %s)''' % vis('(Variables|WBP_Home|GetHelpPanel)', False),
    'BtnQuit': '''(event OnClicked(BtnQuit)
  (Game|QuitGame :SpecificPlayer (Game|GetPlayerController 0) :QuitPreference "Quit" :bIgnorePlatformRestrictions false))''',
}
SCLS = 'WBP_Survivors'
SEL = '\n  '.join('''(if (== (Variables|Default|GetPick) %d)
    (Widget|SetVisibility :self (Variables|WBP_Survivors|GetSel%d) :InVisibility "HitTestInvisible")
    (else
      (Widget|SetVisibility :self (Variables|WBP_Survivors|GetSel%d) :InVisibility "Hidden")))''' % (k, k, k) for k in range(6))
SURV_FNS = {'Refresh': ([], '''(fn Refresh ()
  (bind d %s)
  (bind p (Variables|Default|GetPick))
  %s
  %s
  %s
  %s)''' % (D, txt('TxtName', GET % ('(Class|BPGameDirector|GetHeroNames :self d)', 'p'), SCLS),
            txt('TxtBio', GET % ('(Class|BPGameDirector|GetHeroBios :self d)', 'p'), SCLS),
            txt('TxtSelTag', '(select (== p (Class|BPGameDirector|GetHeroIdx :self d)) "PLAYING AS THIS SURVIVOR" "PRESS SELECT TO PLAY AS THIS SURVIVOR")', SCLS), SEL))}
SURV_EVENTS = {'Tick': '''(event UserInterface|EventTick (MyGeometry InDeltaTime)
  (Class|BPGameDirector|HomeTick :self %s :Dt InDeltaTime))''' % D,
               'BtnSelect': '''(event OnClicked(BtnSelect)
  (Class|BPGameDirector|ConfirmHero :self %s :I (Variables|Default|GetPick)))''' % D,
               'BtnBack': '''(event OnClicked(BtnBack)
  (Class|BPGameDirector|CloseSurvivors :self %s))''' % D}
for k in range(6):
    SURV_EVENTS['Card%d' % k] = '''(event OnClicked(Card%d)
  (Variables|Default|SetPick %d)
  (Class|BPGameDirector|PreviewHero :self %s :I %d)
  (CallFunction|Refresh))''' % (k, k, D, k)
MENU_PLAY = '''(event OnClicked(BtnPlay)
  (if (Class|BPGameDirector|GetHomeOpen :self %s)
    (Class|BPGameDirector|CloseSettings :self %s)
    (else
      (Class|BPGameDirector|CloseMenu :self %s))))''' % (D, D, D)


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def names_of(bp):
    return {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=bp)}


def graphs(bp, prefix, fns, out):
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=bp)}
    for name, (params, code) in fns.items():
        if name not in have:
            call('add_function_graph', blueprint=bp, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': prefix + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in fns.items():
        try:
            call('write_graph_dsl', graph={'refPath': prefix + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:500]


def widget_events(wbp, prefix, events, buttons, out, keep=None):
    current = call('read_graph_dsl', graph={'refPath': prefix + 'EventGraph'})
    for b in buttons:
        if '(event OnClicked(%s)' % b in current:
            continue  # bound on an earlier run (binding twice is an error)
        execute_tool(UMG + 'BindToEventProperty', json.dumps({'WidgetBlueprint': wbp, 'EventName': 'OnClicked', 'PropertyName': b, 'PropertyClass': {'refPath': '/Script/UMG.Button'}}))
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': wbp}))
    code = '\n\n'.join(([keep] if keep else []) + list(events.values()))
    try:
        call('write_graph_dsl', graph={'refPath': prefix + 'EventGraph'}, code=code)
        out[prefix.split('.')[-1] + 'events'] = 'ok'
    except Exception as e:  # noqa: BLE001
        out[prefix.split('.')[-1] + 'events'] = str(e)[:700]


def run():
    out = {}
    hud = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
    execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': hud, 'widget': {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:WidgetTree.ObjectiveBox'}, 'bIsVariable': True}))
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': hud}))
    sv = {'refPath': '/Game/Reclaimed/Blueprints/BP_ReclaimedSave.BP_ReclaimedSave'}
    have = names_of(sv)
    for n, t in (('BestWave', 'int'), ('BestHunt', 'float')):
        if n not in have:
            call('add_variable', blueprint=sv, name=n, type_name=t)
    call('compile_blueprint', blueprint=sv)
    for w in ('TxtHordeSub', 'TxtNightSub', 'BtnHorde', 'BtnNight'):
        execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': HOME, 'widget': {'refPath': HP + 'WidgetTree.' + w}, 'bIsVariable': True}))
    have = names_of(DBP)
    for n, t in DVARS:
        if n not in have:
            call('add_variable', blueprint=DBP, name=n, type_name=t)
    for n, c in DOBJ:
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': DBP, 'name': n, 'object_class': {'refPath': c}}))
    for wbp, extra in ((HOME, [('Mode', 'int')]), (SURV, [('Pick', 'int')])):
        have = names_of(wbp)
        if 'Director' not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': wbp, 'name': 'Director', 'object_class': {'refPath': DIR_CLASS}}))
        for n, t in extra:
            if n not in have:
                call('add_variable', blueprint=wbp, name=n, type_name=t)
    # widget functions first (the director calls Refresh), then the director, then the widgets' events
    graphs(HOME, HP, HOME_FNS, out)
    graphs(SURV, SP, SURV_FNS, out)
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': HOME}))
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': SURV}))
    graphs(DBP, DP, F, out)
    call('compile_blueprint', blueprint=DBP)
    widget_events(HOME, HP, HOME_EVENTS, [k for k in HOME_EVENTS if k.startswith('Btn')], out)
    widget_events(SURV, SP, SURV_EVENTS, [k for k in SURV_EVENTS if k.startswith(('Btn', 'Card'))], out)
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': HOME}))
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': SURV}))
    if 'ZTest' in {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=DBP)}:
        call('remove_function_graph', blueprint=DBP, graph_name='ZTest')  # left by node-name tests
    call('compile_blueprint', blueprint=DBP)
    return out
