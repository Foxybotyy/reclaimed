"""Night hordes for the Game Director. While it is night (the Night flag ApplyTime sets, from the menu's time setting or a
save; sleeping brings the morning), HordeTick counts down: the first wave comes 45 s into the night, then one every 100-150 s.
Horde() brings idle zombies that are more than 30 m away (three passes of one random try each, HordePass) to random points 13-26 m from the player that the navmesh can
reach the player from, behind the camera (not in view), and sets them hunting (BP_FeralDog.Summon). Waves grow 6, 8, 10,
then 12. A toast and a distant groan announce it. Morning (Night false) resets the count.
HordeTick is driven by BP_FinTicker (bp/finisher.py writes its graph).
Run after bp/dog.py (which adds BP_FeralDog.Summon): python tools/ue/mcpcall.py --script tools/ue/bp/horde.py, then bp/finisher.py (the ticker)"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'


def call(n, **kw):
    r = execute_tool(BT + n, json.dumps(kw))['returnValue']
    return json.loads(r) if isinstance(r, str) and r[:1] in '[{' else r


def V(n):
    return '(Variables|Default|Get%s)' % n


VARS = [('HordeT', 'float'), ('HordeN', 'int'), ('HordeK', 'int'), ('HordeOn', 'bool'), ('HordeWant', 'int')]
OBJ = [('SndHorde', '/Script/Engine.SoundBase')]
FNS = {}
FNS['HordeTick'] = (['Dt:float'], '''(fn HordeTick (Dt)
  (if (and (and (Variables|Default|GetNight) (not (Variables|Default|GetMenuOpen))) (!= (Variables|Default|GetGameMode) 1))
    (if (not %(on)s)
      (Variables|Default|SetHordeOn true)
      (Variables|Default|SetHordeT 45.0))
    (Variables|Default|SetHordeT (- %(t)s Dt))
    (if (<= %(t)s 0.0)
      (Variables|Default|SetHordeT (Math|Random|RandomFloatinRange :Min 100.0 :Max 150.0))
      (CallFunction|Horde))
    (else
      (Variables|Default|SetHordeOn false)
      (Variables|Default|SetHordeN 0))))''' % {'on': V('HordeOn'), 't': V('HordeT')})

FNS['Horde'] = ([], '''(fn Horde ()
  (bind pl (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
  (bind feet (- pl (Math|Vector|MakeVector 0.0 0.0 90.0)))
  (bind look (Math|Vector|GetForwardVector (Camera|GetCameraRotation :self (Game|GetPlayerCameraManager 0))))
  (bind cf (Math|Vector|Normalize (Math|Vector|MakeVector (.x look) (.y look) 0.0)))
  (Variables|Default|SetHordeN (+ %(n)s 1))
  (bind want (select (> %(n)s 3) 12 (+ 4 (* %(n)s 2))))
  (Variables|Default|SetHordeK 0)
  (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T "Something is coming... a horde is closing in" :Secs 4.0)
  (bind (snd si) (Utilities|Array|RandomArrayItem (Variables|Default|GetSndHorde)))
  (Audio|PlaySound2D :Sound snd :VolumeMultiplier 0.7 :PitchMultiplier 0.8)
  (Variables|Default|SetHordeWant want)
  (CallFunction|HordePass :Pl pl :Feet feet :Cf cf)
  (CallFunction|HordePass :Pl pl :Feet feet :Cf cf)
  (CallFunction|HordePass :Pl pl :Feet feet :Cf cf))''' % {'n': V('HordeN'), 'k': V('HordeK')})

# (the random point is a pure node: stored in Cand, bp/modes.py, once, or the test and the summon each drew their own point)
# one random try per far, idle zombie; Horde runs three passes. Summon ignores zombies that are already hunting or dead, so
# a busy one only costs a try.
FNS['HordePass'] = (['Pl:Vector', 'Feet:Vector', 'Cf:Vector'], '''(fn HordePass (Pl Feet Cf)
  (for z (Actor|GetAllActorswithTag :Tag "zombie")
    (if (and (< %(k)s %(want)s) (> (Math|Vector|Distance(Vector) (Transformation|GetActorLocation :self z) Pl) 3000.0))
      (bind (pt ok) (AI|Navigation|GetRandomReachablePointinRadius :Origin Feet :Radius 2600.0))
      (Variables|Default|SetCand pt)
      (bind rel (Math|Vector|MakeVector (- (.x (Variables|Default|GetCand)) (.x Pl)) (- (.y (Variables|Default|GetCand)) (.y Pl)) 0.0))
      (if (and (< (Math|Vector|VectorLengthXY rel) 2700.0) (and (> (Math|Vector|VectorLengthXY rel) 1300.0) (< (Math|Vector|DotProduct :A (Math|Vector|Normalize rel) :B Cf) 0.45)))
        (Variables|Default|SetHordeK (+ %(k)s 1))
        (Utilities|Casting|CastToBP_FeralDog z
          (:then
            (Class|BPFeralDog|Summon :self _asbp_feral_dog :At (Variables|Default|GetCand)))
          (:CastFailed))))))''' % {'k': V('HordeK'), 'want': V('HordeWant')})


def run():
    out = {}
    have = {v['name'] if isinstance(v, dict) else v for v in call('list_variables', blueprint=BP)}
    for n, t in VARS:
        if n not in have:
            call('add_variable', blueprint=BP, name=n, type_name=t)
    for n, c in OBJ:
        if n not in have:
            execute_tool(BT + 'add_object_variable', json.dumps({'blueprint': BP, 'name': n, 'object_class': {'refPath': c}, 'container_type': 'ARRAY'}))
    graphs = {g['refPath'].split(':')[-1] for g in call('list_graphs', blueprint=BP)}
    for name, (params, code) in FNS.items():
        if name not in graphs:
            call('add_function_graph', blueprint=BP, graph_name=name)
            for p in params:
                pn, pt = p.split(':')
                call('add_function_param', graph={'refPath': P + name}, param_name=pn, param_type=pt, input_param=True)
    for name, (params, code) in FNS.items():
        call('write_graph_dsl', graph={'refPath': P + name}, code=code)
        out[name] = 'ok'
    call('compile_blueprint', blueprint=BP)
    return out
