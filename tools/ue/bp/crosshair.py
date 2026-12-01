"""HUD crosshair: the small dot at the screen centre (where the third-person camera's shots go), shown only while a gun
is equipped (director Equip calls WBP_HUD.ShowCrosshair).
Run once: python tools/ue/mcpcall.py --script tools/ue/bp/crosshair.py"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
P = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'
DIRECTOR = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
DP = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'


def ref(name):
    return {'refPath': P + 'WidgetTree.' + name}


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


SHOW = '''(fn ShowCrosshair (Show)
  (if Show
    (Widget|SetVisibility :self (Variables|WBP_HUD|GetCrosshair) :InVisibility "HitTestInvisible")
    (else
      (Widget|SetVisibility :self (Variables|WBP_HUD|GetCrosshair) :InVisibility "Collapsed"))))'''


def run():
    out = {}
    # the HUD already has the first-person version's centre dot (Image "Crosshair", 5 px; hidden by default -
    # set from editor Python, see README)
    execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': ref('Crosshair'), 'bIsVariable': True}))
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=WBP)}
    if 'ShowCrosshair' not in graphs:
        call('add_function_graph', blueprint=WBP, graph_name='ShowCrosshair')
        call('add_function_param', graph={'refPath': P + 'ShowCrosshair'}, param_name='Show', param_type='bool', input_param=True)
    call('write_graph_dsl', graph={'refPath': P + 'ShowCrosshair'}, code=SHOW)
    out['compile'] = execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    return out
