"""HUD mode line (2026-11-09): TextBlock "ModeText" on the second line of the bottom-right weapon box, set by
WBP_HUD.SetModeText from the director's WeaponHud (bp/clock.py): the survival wave, the hunt's distance to the extraction,
and the F3 FPS counter. The weapon line was a single 268 px line and clipped them. Styled by ue_hud_mode.py.
Run once: python tools/ue/mcpcall.py --script tools/ue/bp/hud_mode.py, then tools/ue/uerun.py tools/ue/ue_hud_mode.py"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
P = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def run():
    out = {}
    gl = call('list_graphs', blueprint=WBP)
    gl = json.loads(gl) if isinstance(gl, str) else gl
    have = {g['refPath'].split(':')[-1] for g in gl}
    if 'SetModeText' not in have:
        r = execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': {'refPath': '/Script/UMG.TextBlock'}, 'widgetDisplayName': 'ModeText', 'parentWidget': {'refPath': P + 'WidgetTree.Root'}, 'childIndex': -1}))
        out['add'] = str(r)[:200]
        execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': {'refPath': P + 'WidgetTree.ModeText'}, 'bIsVariable': True}))
        call('add_function_graph', blueprint=WBP, graph_name='SetModeText')
        call('add_function_param', graph={'refPath': P + 'SetModeText'}, param_name='T', param_type='string', input_param=True)
    call('write_graph_dsl', graph={'refPath': P + 'SetModeText'}, code='''(fn SetModeText (T)
  (Widget|SetText(Text) :self (Variables|WBP_HUD|GetModeText) :InText (Utilities|Text|ToText(String) T)))''')
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    out['SetModeText'] = 'ok'
    return out
