"""Imports ue_export/meshes/split/*.glb (one static mesh per file, see split_statics.mjs) into the Statics folder,
removes the misnamed chunk assets Interchange made (static_NN) and re-assigns materials.
usage: python tools/ue/uerun.py tools/ue/ue_import_split.py"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Engine/Maps/Entry")
p = U.make_pipeline("P_MeshNanite", True)
d = os.path.join(U.EXPORT, "meshes", "split")
for f in sorted(os.listdir(d)):
    U.import_glb(os.path.join(d, f), U.MESH + "/Statics", p)
for a in unreal.EditorAssetLibrary.list_assets(U.MESH + "/Statics", recursive=False):
    if os.path.basename(str(a)).split(".")[0].startswith("static_"):
        unreal.EditorAssetLibrary.delete_asset(str(a))
U.save_dir(U.MESH + "/Statics")
U.step_assign()
les.load_level("/Game/Reclaimed/Maps/City")
U.log("split import ok", len(os.listdir(d)))
