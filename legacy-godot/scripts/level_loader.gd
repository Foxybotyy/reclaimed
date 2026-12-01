class_name LevelLoader
extends Node3D
## Assembles the baked district: architecture, instanced props, vegetation, colliders.

signal progress(fraction: float, label: String)

const CHUNK := 64.0
const SMALL_PROPS := ["trashbag", "cardbox", "manhole", "tyre", "rim", "jerrycan", "radio", "rat", "pcrate", "crate", "cone", "barrel", "barrel2", "trashcan", "trashcan2", "hydrant", "hydrant2", "duct", "secLight"]

var level: Dictionary
var mf: MaterialFactory
var overgrowth_img: Image
var template_meshes := {}
var stats := {"multimeshes": 0, "instances": 0, "trees": 0}


func build() -> void:
	level = JSON.parse_string(FileAccess.get_file_as_string("res://level/level.json"))
	mf = MaterialFactory.new(level)
	var paths: Array[String] = []
	for i in int(level.statics):
		paths.append("res://level/static_%02d.glb" % i)
	for name in level.templates.keys():
		paths.append("res://level/templates/%s.glb" % name)
	for i in level.species.size():
		paths.append("res://level/templates/tree_%d.glb" % i)
	paths.append("res://level/templates/grass_clump.glb")
	for p in paths:
		ResourceLoader.load_threaded_request(p, "", true)
	var res := {}
	while true:
		var done := 0
		for p in paths:
			if res.has(p):
				done += 1
				continue
			var st := ResourceLoader.load_threaded_get_status(p)
			if st == ResourceLoader.THREAD_LOAD_LOADED:
				res[p] = ResourceLoader.load_threaded_get(p)
				done += 1
			elif st == ResourceLoader.THREAD_LOAD_FAILED or st == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
				push_error("failed to load " + p)
				res[p] = null
				done += 1
		progress.emit(0.05 + 0.55 * float(done) / paths.size(), "Loading the city")
		if done == paths.size():
			break
		await get_tree().process_frame

	progress.emit(0.62, "Raising the buildings")
	await get_tree().process_frame
	_build_statics(res)
	progress.emit(0.7, "Scattering props")
	await get_tree().process_frame
	_build_templates(res)
	progress.emit(0.8, "Planting trees")
	await get_tree().process_frame
	_build_trees(res)
	progress.emit(0.86, "Growing grass and ivy")
	await get_tree().process_frame
	_build_grass(res)
	_build_quads()
	progress.emit(0.94, "Collision")
	await get_tree().process_frame
	_build_colliders()
	var og_tex := load("res://assets/generated/overgrowth.png") as Texture2D
	overgrowth_img = og_tex.get_image() if og_tex else null
	if overgrowth_img and overgrowth_img.is_compressed():
		overgrowth_img.decompress()


# ---------------------------------------------------------------------------- statics
func _build_statics(res: Dictionary) -> void:
	for i in int(level.statics):
		var scene: PackedScene = res.get("res://level/static_%02d.glb" % i)
		if scene == null:
			continue
		var root := scene.instantiate()
		add_child(root)
		for mi in root.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			for s in m.mesh.get_surface_count():
				var src := m.mesh.surface_get_material(s)
				if src:
					m.set_surface_override_material(s, mf.get_material(src.resource_name))
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if String(m.name).ends_with("_ns") else GeometryInstance3D.SHADOW_CASTING_SETTING_ON


func _template_mesh(scene: PackedScene) -> Mesh:
	if scene == null:
		return null
	var inst := scene.instantiate()
	var found: Array = inst.find_children("*", "MeshInstance3D", true, false)
	var mesh: Mesh = null
	if found.size():
		var mi := found[0] as MeshInstance3D
		mesh = mi.mesh
	inst.free()
	if mesh:
		for s in mesh.get_surface_count():
			var src := mesh.surface_get_material(s)
			if src and not (src is ShaderMaterial and src.resource_name == ""):
				mesh.surface_set_material(s, mf.get_material(src.resource_name))
	return mesh


# ---------------------------------------------------------------------------- instanced templates
func _read_floats(path: String) -> PackedFloat32Array:
	return FileAccess.get_file_as_bytes(path).to_float32_array()


func _multimesh_chunks(mesh: Mesh, data: PackedFloat32Array, stride: int, custom: bool, parent: Node3D, opts: Dictionary) -> void:
	var count := data.size() / stride
	var buckets := {}
	for i in count:
		var key := Vector2i(floori(data[i * stride + 3] / CHUNK), floori(data[i * stride + 11] / CHUNK))
		if not buckets.has(key):
			buckets[key] = PackedInt32Array()
		buckets[key].append(i)
	for key in buckets.keys():
		var idx: PackedInt32Array = buckets[key]
		var buf := PackedFloat32Array()
		buf.resize(idx.size() * stride)
		var o := 0
		for i in idx:
			for k in stride:
				buf[o + k] = data[i * stride + k]
			o += stride
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = custom
		mm.mesh = mesh
		mm.instance_count = idx.size()
		mm.buffer = buf
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if opts.get("shadow", true) else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var range_end: float = opts.get("range", 0.0)
		if range_end > 0.0:
			mmi.visibility_range_end = range_end
			mmi.visibility_range_end_margin = range_end * 0.15
			mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		parent.add_child(mmi)
		stats.multimeshes += 1
		stats.instances += idx.size()


func _build_templates(res: Dictionary) -> void:
	var q: Dictionary = Settings.quality()
	var node := Node3D.new()
	node.name = "Props"
	add_child(node)
	for name in level.templates.keys():
		var t: Dictionary = level.templates[name]
		var mesh := _template_mesh(res.get("res://level/templates/%s.glb" % name))
		if mesh == null:
			continue
		template_meshes[name] = mesh
		if int(t.count) == 0:
			continue
		var data := _read_floats("res://level/instances/%s.bin" % name)
		var size: Array = t.size
		var tall: float = size[1]
		var rng := 0.0
		if t.plant:
			rng = q.plants * (1.6 if tall > 0.8 else 1.0)
		elif name in SMALL_PROPS:
			rng = 160.0
		_multimesh_chunks(mesh, data, 16, false, node, {"shadow": t.castShadow and tall > 0.35, "range": rng})


# ---------------------------------------------------------------------------- trees
func _build_trees(res: Dictionary) -> void:
	var node := Node3D.new()
	node.name = "Trees"
	add_child(node)
	var meshes := []
	for i in level.species.size():
		meshes.append(_template_mesh(res.get("res://level/templates/tree_%d.glb" % i)))
	for t in level.trees:
		var a: Array = t.t
		var mi := MeshInstance3D.new()
		mi.mesh = meshes[int(t.s)]
		mi.transform = Transform3D(Basis(Vector3(a[0], a[4], a[8]), Vector3(a[1], a[5], a[9]), Vector3(a[2], a[6], a[10])), Vector3(a[3], a[7], a[11]))
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		node.add_child(mi)
		stats.trees += 1


# ---------------------------------------------------------------------------- grass / vines / ivy / litter
func _build_grass(res: Dictionary) -> void:
	var q: Dictionary = Settings.quality()
	var mesh := _template_mesh(res.get("res://level/templates/grass_clump.glb"))
	if mesh == null:
		return
	mesh.surface_set_material(0, mf.get_material("grass"))
	var data := _read_floats("res://level/instances/grass.bin")
	var node := Node3D.new()
	node.name = "Grass"
	add_child(node)
	# split: a sparse far layer (every 3rd clump) and the dense near layer
	var far := PackedFloat32Array()
	var near := PackedFloat32Array()
	var count := data.size() / 16
	for i in count:
		var sl := data.slice(i * 16, i * 16 + 16)
		if i % 3 == 0:
			far.append_array(sl)
		else:
			near.append_array(sl)
	_multimesh_chunks(mesh, far, 16, false, node, {"shadow": false, "range": q.grass_far})
	_multimesh_chunks(mesh, near, 16, false, node, {"shadow": false, "range": q.grass_near})


func _quad(size: Vector2, offset: Vector3, subdiv: int = 0) -> QuadMesh:
	var qm := QuadMesh.new()
	qm.size = size
	qm.center_offset = offset
	qm.subdivide_depth = subdiv
	return qm


func _build_quads() -> void:
	var node := Node3D.new()
	node.name = "Overgrowth"
	add_child(node)
	var vine := _quad(Vector2(1, 1), Vector3(0, -0.5, 0), 8)
	vine.surface_set_material(0, mf.special("vine"))
	_multimesh_chunks(vine, _read_floats("res://level/instances/vines.bin"), 16, false, node, {"shadow": true, "range": 260.0})
	var ivy := _quad(Vector2(1, 1), Vector3(0, 0.5, 0))
	ivy.surface_set_material(0, mf.special("ivy"))
	_multimesh_chunks(ivy, _read_floats("res://level/instances/ivy.bin"), 16, false, node, {"shadow": true, "range": 260.0})
	var plane := PlaneMesh.new()
	plane.size = Vector2(1, 1)
	plane.surface_set_material(0, mf.special("litter"))
	_multimesh_chunks(plane, _read_floats("res://level/instances/litter.bin"), 20, true, node, {"shadow": false, "range": 70.0})


# ---------------------------------------------------------------------------- collision
func _build_colliders() -> void:
	var body := StaticBody3D.new()
	body.name = "Collision"
	add_child(body)
	for b in level.colliders.boxes:
		var cs := CollisionShape3D.new()
		var sh := BoxShape3D.new()
		sh.size = Vector3(maxf(b[3], 0.02), maxf(b[4], 0.02), maxf(b[5], 0.02))
		cs.shape = sh
		cs.position = Vector3(b[0], b[1], b[2])
		body.add_child(cs)
	for o in level.colliders.obbs:
		var a: Array = o.t
		var s: Array = o.s
		var cs := CollisionShape3D.new()
		var sh := BoxShape3D.new()
		sh.size = Vector3(s[0], s[1], s[2])
		cs.shape = sh
		cs.transform = Transform3D(Basis(Vector3(a[0], a[4], a[8]), Vector3(a[1], a[5], a[9]), Vector3(a[2], a[6], a[10])).orthonormalized(), Vector3(a[3], a[7], a[11]))
		body.add_child(cs)


## Grass density (0..1) at a world position, used for footstep sounds.
func grass_at(p: Vector3) -> float:
	if overgrowth_img == null:
		return 0.0
	var og: Dictionary = level.overgrowth
	var u: float = (p.x - og.x0) / og.extent
	var v: float = (p.z - og.z0) / og.extent
	if u < 0.0 or v < 0.0 or u >= 1.0 or v >= 1.0:
		return 0.0
	return overgrowth_img.get_pixel(int(u * overgrowth_img.get_width()), int(v * overgrowth_img.get_height())).r
