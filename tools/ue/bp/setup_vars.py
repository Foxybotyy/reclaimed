import json
BT='editor_toolset.toolsets.blueprint.BlueprintTools.'
BP={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
G={'refPath':'/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:EventGraph'}
def call(n, **kw):
    return execute_tool(BT+n, json.dumps(kw))['returnValue']
def find(f):
    return execute_tool(BT+'find_node_types', json.dumps({'graph':G,'type_id_filter':f,'context_pins':[]}))['returnValue'][:6]
def run():
    for n,t in [('ThirdPerson','bool'),('Mantling','bool'),('MantleT','float'),('MStart','Vector'),('MEnd','Vector'),('Night','bool')]:
        call('add_variable', blueprint=BP, name=n, type_name=t)
    for n in ['TPCam','Moon']:
        call('add_object_variable', blueprint=BP, name=n, object_class={'refPath':'/Script/Engine.Actor'})
    call('add_variable', blueprint=BP, name='PuddleGrid', type_name='bool', container_type='ARRAY')
    call('add_object_variable', blueprint=BP, name='StepsWater', object_class={'refPath':'/Script/Engine.SoundBase'}, container_type='ARRAY')
    for name, params in [('ToggleTP',[('Pressed','bool')]),('UpdateTPCam',[]),('TryMantle',[]),('UpdateMantle',[('Dt','float')]),('MantleTick',[('Dt','float'),('JumpHeld','bool')])]:
        g = call('add_function_graph', blueprint=BP, graph_name=name)
        for pn, pt in params:
            call('add_function_param', graph=g, param_name=pn, param_type=pt, input_param=True)
    return {'makearray': find('MakeArray'), 'right': [x for x in find('GetRightVector')]}
