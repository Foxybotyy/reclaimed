"""HUD map: a round heading-up minimap top-right and the full map (M) over a dark backdrop, both drawn by M_Map
(tools/ue/ue_map.py). The material reads player / base / objective markers from MPC_Map, which the director writes
every frame (bp/map_fns.py); this widget only shows and hides the full map.
Run once: python tools/ue/mcpcall.py --script tools/ue/bp/map_hud.py"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
P = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'
MINI = '/Game/Reclaimed/UI/MI_Minimap.MI_Minimap'
BIG = '/Game/Reclaimed/UI/MI_BigMap.MI_BigMap'


def ref(name):
    return {'refPath': P + 'WidgetTree.' + name}


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def setp(obj, values):
    return execute_tool('editor_toolset.toolsets.object.ObjectTools.set_properties', json.dumps({'instance': obj, 'values': json.dumps(values)}))['returnValue']


def add(cls, name, parent='Root'):
    w = execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': cls, 'widgetDisplayName': name, 'parentWidget': ref(parent), 'childIndex': -1}))['returnValue']
    execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': ref(name), 'bIsVariable': True}))
    return w


def slot(w, left, top, width, height, amin=(0.0, 0.0), amax=None, align=(0.0, 0.0), z=3):
    amax = amax or amin
    setp(w['slot'], {'LayoutData': {'offsets': {'left': left, 'top': top, 'right': width, 'bottom': height},
                                    'anchors': {'minimum': {'x': amin[0], 'y': amin[1]}, 'maximum': {'x': amax[0], 'y': amax[1]}},
                                    'alignment': {'x': align[0], 'y': align[1]}}, 'bAutoSize': False, 'ZOrder': z})


def brush(mat, w, h):
    return {'Brush': {'ResourceObject': mat, 'ImageSize': {'x': w, 'y': h}, 'DrawAs': 'Image'}}


V = lambda n: '(Variables|WBP_HUD|Get%s)' % n  # noqa: E731

BUILD_WIDGETS = False  # True on a project without the map widgets yet
FNS = {}
FNS['ShowMap'] = (['Show:bool'], '''(fn ShowMap (Show)
  (if Show
    (Widget|SetVisibility :self %s :InVisibility "HitTestInvisible")
    (Widget|SetVisibility :self %s :InVisibility "Collapsed")
    (Widget|SetVisibility :self %s :InVisibility "Collapsed")
    (else
      (Widget|SetVisibility :self %s :InVisibility "Collapsed")
      (Widget|SetVisibility :self %s :InVisibility "HitTestInvisible")
      (Widget|SetVisibility :self %s :InVisibility "HitTestInvisible"))))''' % (
    V('MapPanel'), V('MinimapFrame'), V('MapHint'), V('MapPanel'), V('MinimapFrame'), V('MapHint')))


def run():
    out = {}
    if BUILD_WIDGETS:  # a tool error ends the whole script, so re-runs skip the widgets that already exist
        build_widgets()
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=WBP)}
    for name, (params, code) in FNS.items():
        if name not in graphs:
            call('add_function_graph', blueprint=WBP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in FNS.items():
        try:
            call('write_graph_dsl', graph={'refPath': P + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:700]
    out['compile'] = execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    return out


def build_widgets():
    # minimap: a soft shadow disc behind the round map, top-right
    frame = add('/Script/UMG.Overlay', 'MinimapFrame')
    slot(frame, -262, 28, 236, 236, (1.0, 0.0))
    shadow = add('/Script/UMG.Image', 'MinimapShadow', 'MinimapFrame')
    setp(shadow['widget'], {'ColorAndOpacity': {'r': 0, 'g': 0, 'b': 0, 'a': 0.0}})
    mini = add('/Script/UMG.Image', 'Minimap', 'MinimapFrame')
    setp(mini['widget'], brush(MINI, 236, 236))
    hint = add('/Script/UMG.TextBlock', 'MapHint')
    setp(hint['widget'], {'Text': 'M   MAP', 'Justification': 'Center', 'ColorAndOpacity': {'SpecifiedColor': {'r': 0.95, 'g': 0.93, 'b': 0.86, 'a': 0.7}},
                          'Font': {'Size': 11, 'LetterSpacing': 200}, 'ShadowOffset': {'x': 1, 'y': 1}, 'ShadowColorAndOpacity': {'r': 0, 'g': 0, 'b': 0, 'a': 0.8}})
    slot(hint, -262, 268, 236, 18, (1.0, 0.0))
    # full map: dark backdrop over the whole screen, the sheet centred, a legend under it
    panel = add('/Script/UMG.Border', 'MapPanel')
    setp(panel['widget'], {'BrushColor': {'r': 0.01, 'g': 0.01, 'b': 0.01, 'a': 0.82}, 'HorizontalAlignment': 'HAlign_Center', 'VerticalAlignment': 'VAlign_Center',
                           'Visibility': 'Collapsed'})
    slot(panel, 0, 0, 0, 0, (0.0, 0.0), (1.0, 1.0), z=20)
    box = add('/Script/UMG.VerticalBox', 'MapBox', 'MapPanel')
    big = add('/Script/UMG.Image', 'BigMap', 'MapBox')
    setp(big['widget'], brush(BIG, 1408, 880))
    leg = add('/Script/UMG.TextBlock', 'MapLegend', 'MapBox')
    setp(leg['widget'], {'Text': 'YOU  ▲        FUEL CAN  ●  orange        RELAY CAMP  ●  red        YOUR BASE  ●  green        HATCHED = WALK-IN BUILDING        M  CLOSE',
                         'Justification': 'Center', 'ColorAndOpacity': {'SpecifiedColor': {'r': 0.92, 'g': 0.88, 'b': 0.78, 'a': 0.9}},
                         'Font': {'Size': 13, 'LetterSpacing': 120}})
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
