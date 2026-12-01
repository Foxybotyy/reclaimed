"""Survival state on the director: needs, battery, inventory counts, loot bookkeeping and the base.
Run once: python tools/ue/mcpcall.py --script tools/ue/bp/survival_vars.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}

VARS = [
    ('Hunger', 'float', None), ('Thirst', 'float', None), ('Health', 'float', None), ('Battery', 'float', None),
    ('Items', 'int', 'ARRAY'), ('ItemNames', 'string', 'ARRAY'), ('LootSearched', 'bool', 'ARRAY'), ('LootKind', 'int', 'ARRAY'),
    ('LootIdx', 'int', None), ('InvOpen', 'bool', None), ('BaseSet', 'bool', None), ('BaseLoc', 'vector', None),
    ('RespawnLoc', 'vector', None), ('FoundTxt', 'string', None), ('Total', 'int', None), ('HurtT', 'float', None), ('Roll', 'float', None), ('Pick', 'int', None),
]
OBJ = [('LootISM', '/Script/Engine.InstancedStaticMeshComponent'), ('LootActor', '/Script/Engine.Actor'), ('BaseBed', '/Script/Engine.Actor'), ('BaseCrate', '/Script/Engine.Actor')]


def run():
    have = {v['name'] if isinstance(v, dict) else v for v in execute_tool(BT + 'list_variables', json.dumps({'blueprint': BP}))['returnValue']}
    out = {}
    for name, t, cont in VARS:
        if name in have:
            continue
        args = {'blueprint': BP, 'name': name, 'type_name': t}
        if cont:
            args['container_type'] = cont
        try:
            execute_tool(BT + 'add_variable', json.dumps(args))
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:200]
    for name, cls in OBJ:
        if name in have:
            continue
        try:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': BP, 'name': name, 'object_class': {'refPath': cls}}))
            out[name] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[name] = str(e)[:300]
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return out
