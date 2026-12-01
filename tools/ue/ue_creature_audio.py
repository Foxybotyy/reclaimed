"""Creature and player voices (logic: bp/dog.py Voice / HurtPlayer / PlayerSounds). Imports the WAVs made by process_creatures.py and fills
the sound lists: the wolves (BP_FeralDog) and every zombie class (BP_Z_*) get pain / idle / alert / attack / death sets; the director gets
the player's hurt grunts, jump breaths and the GASP sneaker landings. Wolves now howl or growl now and then (GroanEvery).
Run bp/dog.py first. usage: python tools/ue/uerun.py <absolute path to this file>"""
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", "..", "ue_export", "audio"))
DST = "/Game/Reclaimed/Audio"
eal = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
ATT = unreal.load_object(None, DST + "/ATT_World.ATT_World")
DOG = "/Game/Reclaimed/Blueprints/BP_FeralDog"
DIRECTOR = "/Game/Reclaimed/Blueprints/BP_GameDirector"
ZOMBIES = ["/Game/Reclaimed/Zombies/BP_Z_" + m for m in ("zombie_evacuee", "zombie_vest")]  # the child zombies were removed (2026-11-08)
LAND = "/Game/Audio/Foley/SoundWaves/Sneaker/Concrete/Foley_fs_1p_sneaker_concrete_land_%02d"


def stems(prefix):
    return sorted(f[:-4] for f in os.listdir(SRC) if f.startswith(prefix + "_") and f[len(prefix) + 1:-4].isdigit() and f.endswith(".wav"))


NEW = sum((stems(p) for p in ("zombie_moan", "zombie_alert", "zombie_attack", "zombie_death", "wolf_howl", "wolf_growl", "wolf_snarl",
                              "wolf_yelp", "wolf_death", "hurt", "jump")), [])
tasks = []
for n in NEW:
    t = unreal.AssetImportTask()
    t.filename = os.path.join(SRC, n + ".wav")
    t.destination_path = DST
    t.destination_name = "S_" + n
    t.automated = True
    t.replace_existing = True
    t.save = False
    tasks.append(t)
AT.import_asset_tasks(tasks)
for n in NEW:
    s = eal.load_asset("%s/S_%s" % (DST, n))
    if not n.startswith(("hurt", "jump")):  # the player's own voice stays 2D
        s.set_editor_property("attenuation_settings", ATT)
    eal.save_asset("%s/S_%s" % (DST, n), only_if_is_dirty=False)
print("imported", len(NEW))


def S(*prefixes):
    return [eal.load_asset("%s/S_%s" % (DST, n)) for p in prefixes for n in (stems(p) if not p[-1].isdigit() else [p])]


ZOMBIE = dict(SndPain=S("zombie_hit"), SndIdle=S("zombie_moan", "zombie_groan"), SndAlert=S("zombie_alert"), SndAttack=S("zombie_attack"), SndDeath=S("zombie_death"))
WOLF = dict(SndPain=S("wolf_yelp"), SndIdle=S("wolf_howl", "wolf_growl_3", "wolf_growl_4"), SndAlert=S("wolf_growl", "dog_growl"),
            SndAttack=S("dog_attack", "wolf_snarl"), SndDeath=S("wolf_death"), GroanEvery=24.0)
LANDS = [eal.load_asset(LAND % i) for i in range(1, 20) if eal.does_asset_exist(LAND % i)]
PLAYER = dict(SndHurt=S("hurt"), SndJump=S("jump"), SndLand=LANDS)


def set_defaults(path, values):
    bp = eal.load_asset(path)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    cdo = unreal.get_default_object(eal.load_blueprint_class(path))
    for k, v in values.items():
        cdo.set_editor_property(k, v)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_asset(path, only_if_is_dirty=False)
    print(path.split("/")[-1], {k: (len(v) if isinstance(v, list) else v) for k, v in values.items()})


set_defaults(DOG, WOLF)
for z in ZOMBIES:
    set_defaults(z, ZOMBIE)
set_defaults(DIRECTOR, PLAYER)
# placed actors had none of these variables before, so they take the class lists
print("creature audio ok")
