import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
P='/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
BP={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
MP='/Game/Reclaimed/UI/WBP_Menu.WBP_Menu'
def call(n, **kw):
    return execute_tool(BT+n, json.dumps(kw))['returnValue']
TAGS = [('fuelcan', None), ('generator', 'Generator'), ('radio', 'Radio'), ('relaylight', 'RelayLight'), ('endcam', 'EndCam'), ('flashlight', 'Flashlight'), ('sun', 'Sun'), ('fog', 'Fog'), ('tpcam', 'TPCam'), ('moon', 'Moon')]
lines = []
for tag, var in TAGS:
    if var is None:
        lines.append('  (bind cans (Actor|GetAllActorswithTag :Tag "fuelcan"))\n  (Variables|Default|SetCans cans)')
    else:
        lines.append('  (bind a_%s (Actor|GetAllActorswithTag :Tag "%s"))\n  (Variables|Default|Set%s (Utilities|Array|Get(acopy) a_%s 0))' % (tag, tag, var, tag))
EVENTS = '''(event EventBeginPlay
  (bind pc (Game|GetPlayerController 0))
  (bind hud (UserInterface|CreateWidget :Class "/Game/Reclaimed/UI/WBP_HUD.WBP_HUD_C" :OwningPlayer pc))
  (Variables|Default|SetHud hud)
  (UserInterface|Viewport|AddtoViewport :self hud)
  (bind menu (UserInterface|CreateWidget :Class "/Game/Reclaimed/UI/WBP_Menu.WBP_Menu_C" :OwningPlayer pc))
  (Variables|Default|SetMenu menu)
  (Class|WBPMenu|SetDirector :self menu :Director self)
  (UserInterface|Viewport|AddtoViewport :self menu :ZOrder 10)
''' + '\n'.join(lines) + '''
  (Variables|Default|SetStamina 1.0)
  (Variables|Default|SetNextBird 3.0)
  (CallFunction|UpdateObjective)
  (CallFunction|OpenMenu))

(event EventTick (DeltaSeconds)
  (bind pc (Game|GetPlayerController 0))
  (bind menuKey (or (Game|Player|WasInputKeyJustPressed :self pc :Key "Tab") (Game|Player|WasInputKeyJustPressed :self pc :Key "Escape")))
  (if (Variables|Default|GetMenuOpen)
    (if (and menuKey (Variables|Default|GetStarted))
      (CallFunction|CloseMenu))
    (else
      (Variables|Default|SetPlayTime (+ (Variables|Default|GetPlayTime) DeltaSeconds))
      (CallFunction|Footsteps :Dt DeltaSeconds)
      (CallFunction|BirdSong :Dt DeltaSeconds)
      (CallFunction|Flicker)
      (CallFunction|Sprint :Dt DeltaSeconds)
      (CallFunction|UpdateFlashlight :Pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "F"))
      (CallFunction|ToggleTP :Pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "V"))
      (CallFunction|UpdateTPCam)
      (CallFunction|MantleTick :Dt DeltaSeconds :JumpHeld (Game|Player|IsInputKeyDown :self pc :Key "SpaceBar"))
      (bind st (Variables|Default|GetStage))
      (bind pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "E"))
      (if (== st 3)
        (CallFunction|UpdateEnding :Dt DeltaSeconds)
        (if (and pressed (Variables|Default|GetEndShown))
          (CallFunction|FinishEnding))
        (else
          (CallFunction|FindTarget)
          (CallFunction|UpdatePrompt)
          (if (and pressed (> (Variables|Default|GetTargetKind) 0))
            (CallFunction|Interact)
            (else
              (if menuKey
                (CallFunction|OpenMenu)))))))))'''
TIME_LABEL = '(Utilities|String|Append "TIME OF DAY     " (select (== t 0) "Golden hour" (select (== t 1) "Bright afternoon" (select (== t 2) "Misty morning" "Night"))))'
def run():
    call('write_graph_dsl', graph={'refPath':P+'EventGraph'}, code=EVENTS)
    call('compile_blueprint', blueprint=BP)
    g = {'refPath': MP + ':EventGraph'}
    dsl = call('read_graph_dsl', graph=g)
    # rewrite only the BtnTime handler: 4 options now
    start = dsl.index('(event OnClicked(BtnTime)')
    end = dsl.index('(event OnClicked(BtnQuality)')
    new = '''(event OnClicked(BtnTime)
  (bind t (select (>= (Variables|Default|GetTimeIdx) 3) 0 (+ (Variables|Default|GetTimeIdx) 1)))
  (Variables|Default|SetTimeIdx t)
  (Widget|SetText(Text) :self (Variables|WBP_Menu|GetTxtTime) :InText (Utilities|Text|ToText(String) ''' + TIME_LABEL + '''))
  (Class|BPGameDirector|ApplyTime :self (Variables|Default|GetDirector) :I t))

'''
    return {'before': dsl[start:end][:600]}
