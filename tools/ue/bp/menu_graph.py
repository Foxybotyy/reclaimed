import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
MP='/Game/Reclaimed/UI/WBP_Menu.WBP_Menu'
MENU={'refPath':MP}
G={'refPath':MP+':EventGraph'}
def call(n, **kw):
    return execute_tool(BT+n, json.dumps(kw))['returnValue']
def settext(var, expr):
    return '(Widget|SetText(Text) :self (Variables|WBP_Menu|Get%s) :InText (Utilities|Text|ToText(String) %s))' % (var, expr)
TIME_LABEL = '(Utilities|String|Append "TIME OF DAY     " (select (== t 0) "Golden hour" (select (== t 1) "Bright afternoon" (select (== t 2) "Misty morning" "Night"))))'
Q_LABEL = '(Utilities|String|Append "GRAPHICS     " (select (== q 0) "Low" (select (== q 1) "Medium" (select (== q 2) "High" "Epic"))))'
HAS = '(SaveGame|DoesSaveGameExist :SlotName "reclaimed" :UserIndex 0)'  # saving: bp/save_game.py; the home screen (bp/home.py) continues / starts the story, BtnPlay is RESUME or, over the home screen, BACK
CODE = '''(event UserInterface|EventPreConstruct (IsDesignTime))

(event UserInterface|EventConstruct
  (bind lvl (Settings|GetOverallScalabilityLevel (Settings|GetGameUserSettings)))
  (bind q (select (or (< lvl 0) (> lvl 3)) 3 lvl))
  (Variables|Default|SetQualityIdx q)
  ''' + settext('TxtQuality', Q_LABEL) + '''
  (Variables|Default|SetFullOn true))

(event UserInterface|EventTick (MyGeometry InDeltaTime))

(event OnClicked(BtnPlay)
  (if (Class|BPGameDirector|GetHomeOpen :self (Variables|Default|GetDirector))
    (Class|BPGameDirector|CloseSettings :self (Variables|Default|GetDirector))
    (else
      (Class|BPGameDirector|CloseMenu :self (Variables|Default|GetDirector)))))

(event OnClicked(BtnNew)
  (SaveGame|DeleteGameinSlot :SlotName "reclaimed" :UserIndex 0)
  (Game|OpenLevel(byName) :LevelName "City"))

(event OnClicked(BtnTime)
  (bind t (select (>= (Variables|Default|GetTimeIdx) 3) 0 (+ (Variables|Default|GetTimeIdx) 1)))
  (Variables|Default|SetTimeIdx t)
  ''' + settext('TxtTime', TIME_LABEL) + '''
  (Class|BPGameDirector|ApplyTime :self (Variables|Default|GetDirector) :I t))

(event OnClicked(BtnQuality)
  (bind q (select (>= (Variables|Default|GetQualityIdx) 3) 0 (+ (Variables|Default|GetQualityIdx) 1)))
  (Variables|Default|SetQualityIdx q)
  ''' + settext('TxtQuality', Q_LABEL) + '''
  (Class|BPGameDirector|ApplyQuality :self (Variables|Default|GetDirector) :I q))

(event OnClicked(BtnFull)
  (bind f (not (Variables|Default|GetFullOn)))
  (Variables|Default|SetFullOn f)
  ''' + settext('TxtFull', '(select f "FULLSCREEN     On" "FULLSCREEN     Off")') + '''
  (Class|BPGameDirector|ApplyFullscreen :self (Variables|Default|GetDirector) :On f))

(event OnClicked(BtnQuit)
  (if (Class|BPGameDirector|GetStarted :self (Variables|Default|GetDirector))
    (Class|BPGameDirector|SaveProgress :self (Variables|Default|GetDirector) :Note false))
  (Game|QuitGame :SpecificPlayer (Game|GetPlayerController 0) :QuitPreference "Quit" :bIgnorePlatformRestrictions false))

(event OnValueChanged(SldFov) (Value)
  ''' + settext('TxtFov', '(Utilities|String|Append "FIELD OF VIEW     " (Utilities|String|ToString(Integer) (Math|Float|Truncate Value)))') + '''
  (Class|BPGameDirector|ApplyFov :self (Variables|Default|GetDirector) :V Value))

(event OnValueChanged(SldSens) (Value)
  ''' + settext('TxtSens', '(Utilities|String|Append "MOUSE SENSITIVITY     " (Utilities|String|ToString(Float) Value))') + '''
  (Class|BPGameDirector|ApplySens :self (Variables|Default|GetDirector) :V Value))

(event OnValueChanged(SldVol) (Value)
  ''' + settext('TxtVol', '(Utilities|String|Append (Utilities|String|Append "VOLUME     " (Utilities|String|ToString(Integer) (Math|Float|Truncate (* Value 100.0)))) "%")') + '''
  (Class|BPGameDirector|ApplyVolume :self (Variables|Default|GetDirector) :V Value))'''
HELP = False  # the help line is now kept by hand in the menu; True rewrites it with the text below
# the graphics setting is applied and saved to GameUserSettings.ini (2026-11-09), which the engine loads at start, so the choice
# sticks between runs; the menu opens on the saved level (a custom mix, -1, shows Epic)
APPLY_QUALITY = '''(fn ApplyQuality (I)
  (bind gus (Settings|GetGameUserSettings))
  (Settings|SetOverallScalabilityLevel gus I)
  (Settings|ApplySettings gus false)
  (Settings|SaveSettings gus))'''
def run():
    execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:ApplyQuality'}, 'code': APPLY_QUALITY}))
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}}))
    call('write_graph_dsl', graph=G, code=CODE)
    if HELP:
        execute_tool('editor_toolset.toolsets.object.ObjectTools.set_properties', json.dumps({'instance': {'refPath': MP + ':WidgetTree.Help'}, 'values': json.dumps({'Text': 'WASD move     SHIFT sprint     SPACE jump / vault / climb     C crouch     E interact / search     LEFT CLICK strike / stab / fire     G weapon     X reload     ALT roll\nV first / third person     F flashlight     I backpack     1-9 use / craft     B base     M map     TAB / ESC menu'})}))
    ok = execute_tool('UMGToolSet.UMGToolSet.CompileWidgetBlueprint', json.dumps({'widgetBlueprint': MENU}))
    return {'ok': ok}
