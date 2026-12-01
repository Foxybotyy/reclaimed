"""Incremental re-import after a re-bake (much faster than `ue_import.py all`):
new or regenerated textures, the water material, every material instance, the static mesh files listed on the
command line, and the material assignment. usage: uerun.py tools/ue/ue_update.py static_48.glb static_49.glb ...
[--templates=name,name] re-imports templates whose source model changed (new templates are always imported).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import importlib  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)  # the editor keeps modules loaded between runs; re-read the manifest

files = [a for a in sys.argv[1:] if not a.startswith("--")]
redo = {n for a in sys.argv[1:] if a.startswith("--templates=") for n in a.split("=", 1)[1].split(",")}
items = []
for key, t in U.MAN["textures"].items():
    name = U.tex_name(key)
    if key.startswith("gen_") or U.load(U.TEX + "/" + name) is None:
        items.append((t["path"], name, t["kind"]))
for i in range(0, len(items), 24):
    U.import_files([(p, n) for p, n, _ in items[i:i + 24]], U.TEX)
for _, n, kind in items:
    U.configure_texture(U.load(U.TEX + "/" + n), kind)
U.save_dir(U.TEX)
U.log("textures", len(items))
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Engine/Maps/Entry")
U.build_water(U.MAT + "/M_Water")
U.step_instances()
p = U.make_pipeline("P_MeshNanite", True)
p_plain = U.make_pipeline("P_MeshPlain", False)
# templates that are new since the last import (e.g. interior furniture)
for name, t in U.MAN["templates"].items():
    src = os.path.join(U.EXPORT, "meshes", "templates", name + ".glb")
    if os.path.exists(src) and (name in redo or U.load(U.MESH + "/Props/" + t["mesh"]) is None):
        U.import_glb(src, U.MESH + "/Props", p if t.get("nanite") else p_plain)
        U.log("imported template", name)
U.save_dir(U.MESH + "/Props")
for f in files:
    U.import_glb(os.path.join(U.EXPORT, "meshes", "statics", f), U.MESH + "/Statics", p)
    U.log("imported", f)
U.save_dir(U.MESH + "/Statics")
U.step_assign()
U.log("update ok")
