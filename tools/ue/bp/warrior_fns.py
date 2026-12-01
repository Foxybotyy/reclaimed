"""Melee on left click: a swing with a short cooldown (ActionT), a whoosh, and MeleeHit for whatever stands in
front (the dogs implement Hurt once they exist). The warrior character and her punch / kick / climb / clap
animations were removed on 2026-10-26; a new character comes later.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/warrior_fns.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
SWING = '/Game/Reclaimed/Audio/S_swing.S_swing'


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


V = lambda n: '(Variables|Default|Get%s)' % n  # noqa: E731
VARS = [('ActionT', 'float')]

FNS = {}
FNS['ActionTick'] = (['Dt:float'], '''(fn ActionTick (Dt)
  (if (> %s 0.0)
    (Variables|Default|SetActionT (- %s Dt))))''' % (V('ActionT'), V('ActionT')))
FNS['Melee'] = (['Pressed:bool'], '''(fn Melee (Pressed)
  (if (and Pressed (and (<= %s 0.0) (not %s)))
    (Variables|Default|SetActionT 0.55)
    (Audio|PlaySound2D :Sound "%s" :VolumeMultiplier 0.7 :PitchMultiplier (Math|Random|RandomFloatinRange :Min 0.9 :Max 1.12))
    (CallFunction|MeleeHit)))''' % (V('ActionT'), V('InvOpen'), SWING))
FNS['MeleeHit'] = ([], '''(fn MeleeHit ()
  (Variables|Default|SetActionT %s))''' % V('ActionT'))


def run():
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    for name, (params, code) in FNS.items():
        if name not in graphs:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in FNS.items():
        try:
            call('write_graph_dsl', graph={'refPath': P + name}, code=code)
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:600]
    call('compile_blueprint', blueprint=BP)
    return out
