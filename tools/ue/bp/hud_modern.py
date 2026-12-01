"""Modern HUD, part 1 (widgets + logic; part 2 is the styling, tools/ue/ue_hud_style.py): dark glass panels behind the
vitals, the objective and the weapon, numeric vitals, and an ODM gas bar in the weapon panel.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/hud_modern.py   (BUILD_WIDGETS = False on re-runs)"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
P = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'
DBP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
DP = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'
BUILD_WIDGETS = False  # added on the first run
NEW = [('/Script/UMG.Border', 'VitalsPanel'), ('/Script/UMG.Border', 'WeaponPanel'), ('/Script/UMG.Border', 'ObjectivePanel'),
       ('/Script/UMG.Image', 'ObjectiveAccent'), ('/Script/UMG.TextBlock', 'ValHealth'), ('/Script/UMG.TextBlock', 'ValHunger'),
       ('/Script/UMG.TextBlock', 'ValThirst'), ('/Script/UMG.TextBlock', 'ValBattery')]


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def V(n):
    return '(Variables|Default|Get%s)' % n


def H(n):
    return '(Variables|WBP_HUD|Get%s)' % n


def pct(x):
    return '(Utilities|Text|ToText(String) (Utilities|String|Append (Utilities|String|ToString(Integer) (Math|Float|Truncate (* %s 100.0))) "%%"))' % x


def num(x):
    return '(Utilities|String|ToString(Integer) %s)' % x


def cat(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = '(Utilities|String|Append %s %s)' % (out, p)
    return out


W = V('Weapon')
WEAPON = ('(select (== %(w)s 1) %(pistol)s (select (== %(w)s 2) %(rifle)s (select (== %(w)s 3) "KNIFE" "UNARMED")))' % {
    'w': W, 'pistol': cat('"PISTOL     "', num(V('AmmoP')), '" / "', num(V('ResP'))),
    'rifle': cat('"RIFLE     "', num(V('AmmoR')), '" / "', num(V('ResR')))})
FNS_HUD = {
    'SetNeeds': (None, '''(fn SetNeeds (H T Hp B)
  (Progress|SetPercent :self %s :InPercent H)
  (Progress|SetPercent :self %s :InPercent T)
  (Progress|SetPercent :self %s :InPercent Hp)
  (Progress|SetPercent :self %s :InPercent B)
  (Widget|SetText(Text) :self %s :InText %s)
  (Widget|SetText(Text) :self %s :InText %s)
  (Widget|SetText(Text) :self %s :InText %s)
  (Widget|SetText(Text) :self %s :InText %s))''' % (
        H('HungerBar'), H('ThirstBar'), H('HealthBar'), H('BatteryBar'), H('ValHunger'), pct('H'), H('ValThirst'), pct('T'),
        H('ValHealth'), pct('Hp'), H('ValBattery'), pct('B'))),
    'SetGas': (['G:float'], '''(fn SetGas (G)
  (Progress|SetPercent :self %s :InPercent G)
  (Widget|SetText(Text) :self %s :InText %s))''' % (H('GasBar'), H('ValGas'), pct('G'))),
}
FNS_DIR = {'WeaponHud': ([], '''(fn WeaponHud ()
  (Class|WBPHUD|SetWeaponText :self %s :T %s)
  (Class|WBPHUD|SetGas :self %s :G %s))''' % (V('Hud'), WEAPON, V('Hud'), V('Gas')))}


def graphs(bp, prefix, fns):
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=bp)}
    for name, (params, code) in fns.items():
        if name not in have:
            call('add_function_graph', blueprint=bp, graph_name=name)
            for p in params or []:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': prefix + name}, param_name=pn, param_type=pt, input_param=True)
        call('write_graph_dsl', graph={'refPath': prefix + name}, code=code)


def run():
    if BUILD_WIDGETS:
        for cls, name in NEW:
            execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': {'refPath': cls}, 'widgetDisplayName': name, 'parentWidget': {'refPath': P + 'WidgetTree.Root'}, 'childIndex': -1}))
            execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': {'refPath': P + 'WidgetTree.' + name}, 'bIsVariable': True}))
        execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    graphs(WBP, P, FNS_HUD)
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    graphs(DBP, DP, FNS_DIR)
    call('compile_blueprint', blueprint=DBP)
    return {'hud': 'ok'}
