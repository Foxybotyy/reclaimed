"""Gunshot sounds for the director's Shoot (bp/gunlight.py): the Lyra weapon recordings, a random close "punch" (the crack,
played 2D) plus a random exterior "noise" (the tail, in the world). usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
W = "/Game/Audio/Sounds/Weapons/"


def waves(folder, key):
    out = []
    for p in eal.list_assets(W + folder, recursive=False, include_folder=False):
        n = p.split("/")[-1].split(".")[0]
        if key in n:
            a = eal.load_asset(p.split(".")[0])
            if isinstance(a, unreal.SoundBase):
                out.append(a)
    return out


sets = {"SndShotP": waves("Pistol", "Punch-Close"), "SndShotR": waves("Rifle", "Punch-Close"),
        "SndShotTailP": waves("Pistol", "Noise-Exterior-Close") or waves("Pistol", "Punch-Distant"),
        "SndShotTailR": waves("Rifle", "Noise-Exterior-Close")}
cdo = unreal.get_default_object(eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_GameDirector"))
for k, v in sets.items():
    cdo.set_editor_property(k, v)
    print("gunsounds", k, len(v), [type(x).__name__ for x in v[:1]], flush=True)
print("saved", eal.save_asset("/Game/Reclaimed/Blueprints/BP_GameDirector", False), flush=True)
