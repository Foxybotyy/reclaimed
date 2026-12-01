"""Night horde setup: gives BP_GameDirector its horde sounds (SndHorde: the zombie moans, played low and slow as a distant
chorus when a wave sets off). The logic is bp/horde.py. usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
A = "/Game/Reclaimed/Audio/"
snds = [eal.load_asset(A + n) for n in ["S_zombie_moan_%d" % i for i in range(6)] + ["S_zombie_groan_0", "S_zombie_groan_1"]
        if eal.does_asset_exist(A + n)]
cdo = unreal.get_default_object(eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_GameDirector"))
cdo.set_editor_property("SndHorde", snds)
print("horde sounds", len(snds), "saved", eal.save_asset("/Game/Reclaimed/Blueprints/BP_GameDirector", False), flush=True)
