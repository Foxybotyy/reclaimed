"""Director Footsteps(Dt): concrete / grass / water steps from the surface grids written by tools/ue/make_grids.py
(260 x 170 cells of 4 m from Godot x -520, z -240), plus water whenever the player wades in the canal or harbour.
Run: python tools/ue/mcpcall.py --script tools/ue/bp/director_footsteps.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}


def call(n, **kw):
    return execute_tool(BT + n, json.dumps(kw))['returnValue']


CODE = '''(fn Footsteps (Dt)
  (bind pawn (Game|GetPlayerPawn 0))
  (bind p (Transformation|GetActorLocation :self pawn))
  (bind vel (Transformation|GetVelocity :self pawn))
  (bind v (Math|Vector|VectorLengthXY vel))
  (Variables|Default|SetWalked (+ (Variables|Default|GetWalked) (* v Dt)))
  (bind gi (Math|Float|Truncate (/ (+ (/ (.x p) 100.0) 520.0) 4.0)))
  (bind gj (Math|Float|Truncate (/ (+ (/ (.y p) 100.0) 240.0) 4.0)))
  (bind inside (and (and (>= gi 0) (< gi 260)) (and (>= gj 0) (< gj 170))))
  (bind cell (+ (* gj 260) gi))
  (bind grass (and inside (Utilities|Array|Get(acopy) (Variables|Default|GetGrassGrid) cell)))
  (bind wading (and (< (.z p) -330.0) (> (.z p) -700.0)))
  (bind wet (or wading (and inside (Utilities|Array|Get(acopy) (Variables|Default|GetPuddleGrid) cell))))
  (if (and (> v 50.0) (and (< (.z vel) 30.0) (> (.z vel) -30.0)))
    (Variables|Default|SetStepAcc (+ (Variables|Default|GetStepAcc) (* v Dt)))
    (if (> (Variables|Default|GetStepAcc) (select (> v 600.0) 160.0 120.0))
      (Variables|Default|SetStepAcc 0.0)
      (bind (snd idx) (Utilities|Array|RandomArrayItem (select wet (Variables|Default|GetStepsWater) (select grass (Variables|Default|GetStepsGrass) (Variables|Default|GetSteps)))))
      (Audio|PlaySound2D :Sound snd :VolumeMultiplier (select wet 0.55 (select grass 0.4 0.45)) :PitchMultiplier (Math|Random|RandomFloatinRange 0.92 1.08)))))'''


def run():
    call('write_graph_dsl', graph={'refPath': P + 'Footsteps'}, code=CODE)
    call('compile_blueprint', blueprint=BP)
    return {'dsl': call('read_graph_dsl', graph={'refPath': P + 'Footsteps'})[:400]}
