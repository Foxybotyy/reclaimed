"""HUD for survival: health / hunger / thirst / battery bars bottom-left and the backpack panel (toggled with I).
Run once: python tools/ue/mcpcall.py --script tools/ue/bp/survival_hud.py"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'


def ref(name):
    return {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:WidgetTree.' + name}


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def setp(obj, values):
    return execute_tool('editor_toolset.toolsets.object.ObjectTools.set_properties', json.dumps({'instance': obj, 'values': json.dumps(values)}))['returnValue']


def add(cls, name, parent='Root'):
    w = execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': cls, 'widgetDisplayName': name, 'parentWidget': ref(parent), 'childIndex': -1}))['returnValue']
    execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': ref(name), 'bIsVariable': True}))
    return w


def slot(w, left, top, width, height, ax=0.0, ay=1.0):
    setp(w['slot'], {'LayoutData': {'offsets': {'left': left, 'top': top, 'right': width, 'bottom': height}, 'anchors': {'minimum': {'x': ax, 'y': ay}, 'maximum': {'x': ax, 'y': ay}}, 'alignment': {'x': 0.0, 'y': 0.0}}, 'bAutoSize': False, 'ZOrder': 2})


BARS = [('Health', (0.75, 0.2, 0.18)), ('Hunger', (0.85, 0.55, 0.2)), ('Thirst', (0.3, 0.55, 0.85)), ('Battery', (0.85, 0.82, 0.55))]


def run():
    out = {}
    for i, (name, c) in enumerate(BARS):
        top = -150 + i * 24
        lab = add('/Script/UMG.TextBlock', 'Lbl' + name)
        setp(lab['widget'], {'Text': name.upper(), 'ColorAndOpacity': {'SpecifiedColor': {'r': 0.95, 'g': 0.94, 'b': 0.9, 'a': 0.75}}, 'Font': {'Size': 11, 'LetterSpacing': 120}})
        slot(lab, 32, top - 3, 90, 18)
        bar = add('/Script/UMG.ProgressBar', name + 'Bar')
        setp(bar['widget'], {'Percent': 1.0, 'FillColorAndOpacity': {'r': c[0], 'g': c[1], 'b': c[2], 'a': 0.9}})
        slot(bar, 118, top, 170, 9)
    panel = add('/Script/UMG.Border', 'InvPanel')
    setp(panel['widget'], {'BrushColor': {'r': 0.02, 'g': 0.02, 'b': 0.02, 'a': 0.72}, 'Padding': {'left': 22, 'top': 18, 'right': 22, 'bottom': 18}, 'Visibility': 'Collapsed'})
    slot(panel, 32, -260, 640, 380, 0.0, 0.5)
    txt = add('/Script/UMG.TextBlock', 'InvText', 'InvPanel')
    setp(txt['widget'], {'Text': '', 'AutoWrapText': True, 'ColorAndOpacity': {'SpecifiedColor': {'r': 0.95, 'g': 0.94, 'b': 0.9, 'a': 1.0}}, 'Font': {'Size': 15}})
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))

    g = call('add_function_graph', blueprint=WBP, graph_name='SetNeeds')
    for p in ['H', 'T', 'Hp', 'B']:
        call('add_function_param', graph=g, param_name=p, param_type='float', input_param=True)
    call('write_graph_dsl', graph=g, code='''(fn SetNeeds (H T Hp B)
  (Progress|SetPercent :self (Variables|WBP_HUD|GetHungerBar) :InPercent H)
  (Progress|SetPercent :self (Variables|WBP_HUD|GetThirstBar) :InPercent T)
  (Progress|SetPercent :self (Variables|WBP_HUD|GetHealthBar) :InPercent Hp)
  (Progress|SetPercent :self (Variables|WBP_HUD|GetBatteryBar) :InPercent B))''')
    g = call('add_function_graph', blueprint=WBP, graph_name='SetInventory')
    call('add_function_param', graph=g, param_name='S', param_type='string', input_param=True)
    call('add_function_param', graph=g, param_name='Show', param_type='bool', input_param=True)
    call('write_graph_dsl', graph=g, code='''(fn SetInventory (S Show)
  (Widget|SetText(Text) :self (Variables|WBP_HUD|GetInvText) :InText (Utilities|Text|ToText(String) S))
  (if Show
    (Widget|SetVisibility :self (Variables|WBP_HUD|GetInvPanel) :InVisibility "HitTestInvisible")
    (else
      (Widget|SetVisibility :self (Variables|WBP_HUD|GetInvPanel) :InVisibility "Collapsed"))))''')
    out['compile'] = execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    out['dsl'] = call('read_graph_dsl', graph={'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:SetInventory'})[:400]
    return out
