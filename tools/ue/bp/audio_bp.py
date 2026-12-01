import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
BP={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P='/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
G={'refPath':P+'EventGraph'}
def call(n, **kw):
    return execute_tool(BT+n, json.dumps(kw))['returnValue']
def run():
    call('add_object_variable', blueprint=BP, name='Owls', object_class={'refPath':'/Script/Engine.SoundBase'}, container_type='ARRAY')
    ids = [x for x in call('find_node_types', graph=G, type_id_filter='SetVolumeMultiplier', context_pins=[]) ][:5]
    return {'ids': ids}
