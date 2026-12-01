"""HUD weapon / gas readout bottom-right: the equipped weapon with its magazine / spare ammo and the ODM gear's gas.
Adds TextBlock "WeaponText" + WBP_HUD.SetWeaponText, and the director's WeaponHud (called every tick).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/hud_weapon.py   (BUILD_WIDGET = False on re-runs)"""
import json
WBP = {'refPath': '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD'}
P = '/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:'
DBP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
DP = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
UMG = 'UMGToolSet.UMGToolSet.'
BUILD_WIDGET = False  # the widget was added on the first run


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


def setp(obj, values):
    return execute_tool('editor_toolset.toolsets.object.ObjectTools.set_properties', json.dumps({'instance': obj, 'values': json.dumps(values)}))['returnValue']


def V(n):
    return '(Variables|Default|Get%s)' % n


def num(x):
    return '(Utilities|String|ToString(Integer) %s)' % x


def cat(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = '(Utilities|String|Append %s %s)' % (out, p)
    return out


W = V('Weapon')
WEAPON = ('(select (== %(w)s 1) %(pistol)s (select (== %(w)s 2) %(rifle)s (select (== %(w)s 3) "KNIFE" "UNARMED")))' % {
    'w': W, 'pistol': cat('"PISTOL   "', num(V('AmmoP')), '" / "', num(V('ResP'))),
    'rifle': cat('"RIFLE   "', num(V('AmmoR')), '" / "', num(V('ResR')))})
GAS = cat('"ODM GAS   "', num('(Math|Float|Truncate (* %s 100.0))' % V('Gas')), '"%"')
FNS_HUD = {'SetWeaponText': (['T:string'], '''(fn SetWeaponText (T)
  (Widget|SetText(Text) :self (Variables|WBP_HUD|GetWeaponText) :InText (Utilities|Text|ToText(String) T)))''')}
FNS_DIR = {'WeaponHud': ([], '''(fn WeaponHud ()
  (Class|WBPHUD|SetWeaponText :self %s :T %s))''' % (V('Hud'), cat(WEAPON, '"     |     "', GAS)))}


def graphs(bp, prefix, fns):
    have = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=bp)}
    for name, (params, code) in fns.items():
        if name not in have:
            call('add_function_graph', blueprint=bp, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': prefix + name}, param_name=pn, param_type=pt, input_param=True)
        call('write_graph_dsl', graph={'refPath': prefix + name}, code=code)


def run():
    if BUILD_WIDGET:
        w = execute_tool(UMG + 'AddWidget', json.dumps({'widgetBlueprint': WBP, 'widgetClass': {'refPath': '/Script/UMG.TextBlock'}, 'widgetDisplayName': 'WeaponText', 'parentWidget': {'refPath': P + 'WidgetTree.Root'}, 'childIndex': -1}))['returnValue']
        execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': WBP, 'widget': {'refPath': P + 'WidgetTree.WeaponText'}, 'bIsVariable': True}))
        setp(w['slot'], {'LayoutData': {'offsets': {'left': -40, 'top': -40, 'right': 320, 'bottom': 60},
                                        'anchors': {'minimum': {'x': 1.0, 'y': 1.0}, 'maximum': {'x': 1.0, 'y': 1.0}},
                                        'alignment': {'x': 1.0, 'y': 1.0}}, 'bAutoSize': False, 'ZOrder': 3})
        setp(w['widget'], {'Text': '', 'Justification': 'Right', 'ColorAndOpacity': {'SpecifiedColor': {'r': 0.95, 'g': 0.94, 'b': 0.9, 'a': 0.85}},
                           'Font': {'Size': 14, 'LetterSpacing': 120}})
    graphs(WBP, P, FNS_HUD)
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': WBP}))
    graphs(DBP, DP, FNS_DIR)
    call('compile_blueprint', blueprint=DBP)
    return {'hud': 'ok'}
