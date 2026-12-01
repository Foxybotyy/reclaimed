"""Movement speeds for the player (SandboxCharacter_CMC, cm/s forward / sideways / backward). The sample's 200 walk and 500 jog
are brisk for the mannequin and over-long for Ada's shorter legs; slower targets make motion matching pick shorter, calmer
strides. Sprint is unused (Shift jogs, bp/run.py / bp/aim.py SetWalkDefault).
usage: python tools/ue/uerun.py <absolute path to this file> [walk] [jog]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
P = "/Game/Blueprints/SandboxCharacter_CMC"
walk = float(sys.argv[1]) if len(sys.argv) > 1 else 160.0
jog = float(sys.argv[2]) if len(sys.argv) > 2 else 400.0
cdo = unreal.get_default_object(eal.load_blueprint_class(P))
cdo.set_editor_property("WalkSpeeds", unreal.Vector(walk, walk * 0.9, walk * 0.8))
cdo.set_editor_property("RunSpeeds", unreal.Vector(jog, jog * 0.75, jog * 0.65))
print("speeds", cdo.get_editor_property("WalkSpeeds"), cdo.get_editor_property("RunSpeeds"), eal.save_asset(P, False), flush=True)
