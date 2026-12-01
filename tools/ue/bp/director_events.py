"""Director EventGraph (BeginPlay + Tick input routing). Movement, crouch, vault / climb and the camera belong to the
Game Animation Sample character (SandboxCharacter_CMC); the old Mantle / Crouch / third-person-camera ticks are retired. Run: python tools/ue/mcpcall.py --script tools/ue/bp/director_events.py"""
import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
P='/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
BP={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
MP='/Game/Reclaimed/UI/WBP_Menu.WBP_Menu'
def call(n, **kw):
    return execute_tool(BT+n, json.dumps(kw))['returnValue']
TAGS = [('fuelcan', None), ('generator', 'Generator'), ('radio', 'Radio'), ('relaylight', 'RelayLight'), ('endcam', 'EndCam'), ('flashlight', 'Flashlight'), ('sun', 'Sun'), ('fog', 'Fog'), ('tpcam', 'TPCam'), ('moon', 'Moon'), ('basebed', 'BaseBed'), ('basecrate', 'BaseCrate'), ('lootspots', 'LootActor'), ('gunp', 'GunP'), ('gunr', 'GunR'), ('knife', 'Knife')]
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
  (Variables|Default|SetHunger 1.0)
  (Variables|Default|SetThirst 1.0)
  (Variables|Default|SetHealth 1.0)
  (Variables|Default|SetBattery 1.0)
  (Variables|Default|SetLootIdx -1)
  (Variables|Default|SetThirdPerson true)
  (Variables|Default|SetAmmoP 12)
  (Variables|Default|SetResP 36)
  (Variables|Default|SetAmmoR 30)
  (Variables|Default|SetResR 90)
  (CallFunction|RefreshInv)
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
      (CallFunction|InitRespawn)
      (CallFunction|ActionTick :Dt DeltaSeconds)
      (CallFunction|Melee :Pressed (and (Game|Player|WasInputKeyJustPressed :self pc :Key "LeftMouseButton") (or (== (Variables|Default|GetWeapon) 0) (== (Variables|Default|GetWeapon) 3))))
      (CallFunction|RollTick :Dt DeltaSeconds :Pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "LeftAlt"))
      (CallFunction|WeaponHud)
      (CallFunction|ToggleTP :Pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "V"))
      (if (not (Variables|Default|GetThirdPerson))
        (CallFunction|UpdateFPCam))
      (CallFunction|HeroFade)
      (CallFunction|MantleTick :Dt DeltaSeconds :JumpHeld (Game|Player|IsInputKeyDown :self pc :Key "SpaceBar"))
      (CallFunction|SafetyNet :Dt DeltaSeconds)
      (CallFunction|GunTick :Dt DeltaSeconds :Cycle (Game|Player|WasInputKeyJustPressed :self pc :Key "G") :FirePressed (Game|Player|WasInputKeyJustPressed :self pc :Key "LeftMouseButton") :FireHeld (Game|Player|IsInputKeyDown :self pc :Key "LeftMouseButton") :Reload (Game|Player|WasInputKeyJustPressed :self pc :Key "X"))
      (CallFunction|SurvivalTick :Dt DeltaSeconds)
      (CallFunction|CheckDeath)
      (CallFunction|InvTick :Toggle (Game|Player|WasInputKeyJustPressed :self pc :Key "I"))
      (CallFunction|MapToggle :Pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "M"))
      (CallFunction|MapTick)
      (bind st (Variables|Default|GetStage))
      (bind pressed (Game|Player|WasInputKeyJustPressed :self pc :Key "E"))
      (if (== st 3)
        (CallFunction|UpdateEnding :Dt DeltaSeconds)
        (if (and pressed (Variables|Default|GetEndShown))
          (CallFunction|FinishEnding))
        (else
          (CallFunction|FindTarget)
          (CallFunction|UpdatePrompt)
          (CallFunction|LootTick :Pressed pressed)
          (CallFunction|BaseTick :Pressed pressed)
          (if (and pressed (> (Variables|Default|GetTargetKind) 0))
            (CallFunction|Interact)
            (else
              (if menuKey
                (CallFunction|OpenMenu)))))))))'''
def run():
    call('write_graph_dsl', graph={'refPath':P+'EventGraph'}, code=EVENTS)
    call('compile_blueprint', blueprint=BP)
    return {'tick': call('read_graph_dsl', graph={'refPath':P+'EventGraph'})[-900:]}
