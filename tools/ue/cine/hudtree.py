import unreal
bp = unreal.EditorAssetLibrary.load_asset("/Game/Reclaimed/UI/WBP_HUD")
root = unreal.find_object(None, "/Game/Reclaimed/UI/WBP_HUD.WBP_HUD:WidgetTree.Root")
for i in range(root.get_children_count()):
    c = root.get_child_at(i)
    print("child", c.get_name(), c.get_class().get_name(), c.get_editor_property("visibility"))
