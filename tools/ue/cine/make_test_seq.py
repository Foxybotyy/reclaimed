import sys, unreal
name, secs = sys.argv[1], float(sys.argv[2])
path = "/Game/Reclaimed/Cine"
eal = unreal.EditorAssetLibrary
if eal.does_asset_exist(path + "/" + name):
    eal.delete_asset(path + "/" + name)
seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, path, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
seq.set_display_rate(unreal.FrameRate(30, 1))
seq.set_playback_start(0)
seq.set_playback_end(int(secs * 30))
eal.save_asset(path + "/" + name, False)
print("seq", seq.get_path_name(), seq.get_playback_end())
