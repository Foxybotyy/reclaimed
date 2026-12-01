"""Menu additions: a mouse sensitivity slider under the volume slider (SldSens -> director ApplySens, read back by
the character's Aim through the director's LookSens). Run once, then menu_graph.py wires the events.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/menu_polish.py"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_Menu.WBP_Menu'}
MP = '/Game/Reclaimed/UI/WBP_Menu.WBP_Menu:WidgetTree.'
UMG = 'UMGToolSet.UMGToolSet.'


def setp(obj, values):
    return execute_tool('editor_toolset.toolsets.object.ObjectTools.set_properties', json.dumps({'instance': obj, 'values': json.dumps(values)}))['returnValue']


def add(cls, name, parent, index):
    w = execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': cls, 'widgetDisplayName': name,
                                                     'parentWidget': {'refPath': MP + parent}, 'childIndex': index}))['returnValue']
    execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': {'refPath': MP + name}, 'bIsVariable': True}))
    return w


def run():
    # Box children: Title Story BtnPlay BtnTime BtnQuality BtnFull TxtFov SizeBox_0 TxtVol SizeBox_1 | Help BtnQuit
    txt = add('/Script/UMG.TextBlock', 'TxtSens', 'Box', 10)
    setp(txt['widget'], {'Text': 'MOUSE SENSITIVITY     1.00', 'Justification': 'Center',
                         'ColorAndOpacity': {'SpecifiedColor': {'r': 0.85, 'g': 0.85, 'b': 0.8, 'a': 0.7}},
                         'Font': {'Size': 13, 'LetterSpacing': 100, 'TypefaceFontName': 'Bold'}})
    setp(txt['slot'], {'Padding': {'left': 0, 'top': 10, 'right': 0, 'bottom': 0}, 'HorizontalAlignment': 'HAlign_Center'})
    box = add('/Script/UMG.SizeBox', 'SizeBox_2', 'Box', 11)
    setp(box['widget'], {'WidthOverride': 420, 'bOverride_WidthOverride': True})
    setp(box['slot'], {'Padding': {'left': 0, 'top': 2, 'right': 0, 'bottom': 0}, 'HorizontalAlignment': 'HAlign_Center'})
    sld = add('/Script/UMG.Slider', 'SldSens', 'SizeBox_2', -1)
    setp(sld['widget'], {'MinValue': 0.2, 'MaxValue': 3.0, 'Value': 1.0, 'StepSize': 0.05})
    execute_tool(UMG + 'BindToEventProperty', json.dumps({'widgetBlueprint': WBP, 'eventName': 'OnValueChanged', 'propertyName': 'SldSens',
                                                          'propertyClass': {'refPath': '/Script/UMG.Slider'}}))
    return {'compile': execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))}
