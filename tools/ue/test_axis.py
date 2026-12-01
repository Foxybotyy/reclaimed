import unreal, json
src = "C:/Users/badfo/AppData/Roaming/Claude/scratch-workspaces/91126047-1b8e-40b6-818b-254dc4dfeaf9/a57375eb-f889-4516-b2fb-45b76460bc82/scratch-2026-10-20-38608b/tools/ue/test/axis_test.glb"
task = unreal.AssetImportTask()
task.filename = src
task.destination_path = "/Game/_Test"
task.automated = True
task.save = True
task.replace_existing = True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
out = {"imported": [str(p) for p in task.imported_object_paths]}
reg = unreal.AssetRegistryHelpers.get_asset_registry()
assets = reg.get_assets_by_path("/Game/_Test", recursive=True)
out["assets"] = [str(a.package_name) + ":" + str(a.asset_class_path.asset_name) for a in assets]
for a in assets:
    if str(a.asset_class_path.asset_name) == "StaticMesh":
        sm = a.get_asset()
        sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); nuv = sme.get_num_uv_channels(sm, 0); out["uv_channels"] = nuv
        md = sm.get_static_mesh_description(0)
        verts = []
        for vi in range(md.get_vertex_instance_count()):
            iid = unreal.VertexInstanceID(vi)
            vid = md.get_vertex_instance_vertex(iid)
            p = md.get_vertex_position(vid)
            uvs = [ [md.get_vertex_instance_uv(iid, k).x, md.get_vertex_instance_uv(iid, k).y] for k in range(nuv) ]
            c = unreal.LinearColor(0,0,0,0)
            verts.append({"p": [p.x, p.y, p.z], "uv": uvs, "c": [c.r, c.g, c.b, c.a]})
        out["verts"] = verts
        bb = sm.get_bounding_box()
        out["bbox"] = [[bb.min.x, bb.min.y, bb.min.z], [bb.max.x, bb.max.y, bb.max.z]]
        out["slots"] = [str(m.material_slot_name) for m in sm.static_materials]
open("C:/Users/badfo/AppData/Roaming/Claude/scratch-workspaces/91126047-1b8e-40b6-818b-254dc4dfeaf9/a57375eb-f889-4516-b2fb-45b76460bc82/scratch-2026-10-20-38608b/tools/ue/test/axis_result.json", "w").write(json.dumps(out, indent=1))
print("AXIS_TEST_DONE")
