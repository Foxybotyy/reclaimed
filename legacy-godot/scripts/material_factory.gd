class_name MaterialFactory
extends RefCounted
## Builds the game's materials from the definitions baked into level.json.

var defs: Dictionary
var tile: Dictionary
var cache := {}
var shaders := {}
var textures := {}
var ph_models := {}  # model id -> {material name: Material}


func _init(level: Dictionary) -> void:
	defs = level.materials
	tile = level.tile


func tex(path: String) -> Texture2D:
	if not textures.has(path):
		textures[path] = load(path)
	return textures[path]


func tex_set(id: String) -> Dictionary:
	var base := "res://assets/textures/%s/" % id
	return {"alb": tex(base + "diff.jpg"), "nrm": tex(base + "nor.jpg"), "arm": tex(base + "arm.jpg")}


func variant_shader(include: String, flags: Array, render_mode: String = "") -> Shader:
	var key := include + "|" + ",".join(flags) + "|" + render_mode
	if shaders.has(key):
		return shaders[key]
	var code := "shader_type spatial;\n"
	if render_mode != "":
		code += "render_mode %s;\n" % render_mode
	for f in flags:
		code += "#define %s\n" % f
	code += "#include \"%s\"\n" % include
	var sh := Shader.new()
	sh.code = code
	shaders[key] = sh
	return sh


static func hex_color(v: Variant) -> Color:
	var h := int(v) if v != null else 0xffffff
	return Color8((h >> 16) & 255, (h >> 8) & 255, h & 255)


func _weather(mat: ShaderMaterial, w: Variant) -> void:
	if w == null:
		return
	mat.set_shader_parameter("moss", w.moss)
	mat.set_shader_parameter("grime", w.grime)
	mat.set_shader_parameter("moss_height", w.mossHeight)
	mat.set_shader_parameter("ground_y", w.groundY)
	mat.set_shader_parameter("wet_level", w.wetLevel)
	var moss := tex_set("concrete_moss")
	mat.set_shader_parameter("moss_tex", moss.alb)
	mat.set_shader_parameter("moss_nrm", moss.nrm)


func get_material(id: String) -> Material:
	if cache.has(id):
		return cache[id]
	var m: Material = _build(id)
	cache[id] = m
	return m


func _build(id: String) -> Material:
	if id == "grass":
		var g := ShaderMaterial.new()
		g.shader = load("res://shaders/grass.gdshader")
		return g
	var d: Dictionary = defs.get(id, {"kind": "plain", "color": 0xff00ff})
	var kind: String = d.kind
	var mat := ShaderMaterial.new()
	var cull := "cull_disabled" if d.get("double", false) else ""
	match kind:
		"pbr", "signs", "skyline", "carpaint", "plain":
			var flags := []
			if kind == "plain":
				flags.append("NO_TEX")
			if d.get("vertexColors", false):
				flags.append("VCOLOR")
			if d.get("antiTile", false):
				flags.append("ANTITILE")
			if d.get("weather") != null:
				flags.append("WEATHER")
			if kind == "signs":
				flags.append("ATLAS_FLIP")
			if kind == "carpaint":
				flags.append("CARPAINT")
			mat.shader = variant_shader("res://shaders/weathered.gdshaderinc", flags, cull)
			mat.set_shader_parameter("base_color", hex_color(d.get("color")))
			mat.set_shader_parameter("metal_mul", float(d.get("metalness", 0.0)))
			mat.set_shader_parameter("plain_rough", float(d.get("roughness", 0.8)))
			mat.set_shader_parameter("ao_strength", float(d.get("ao", 0.8)))
			mat.set_shader_parameter("normal_depth", float(d.get("normalScale", 1.0)))
			if kind == "pbr" or kind == "carpaint":
				var tid: String = d.get("tex", "rust_coarse_01")
				var s := tex_set(tid)
				mat.set_shader_parameter("albedo_tex", s.alb)
				mat.set_shader_parameter("normal_tex", s.nrm)
				mat.set_shader_parameter("arm_tex", s.arm)
				mat.set_shader_parameter("tile", float(tile.get(tid, 2.0)))
				mat.set_shader_parameter("rough_mul", float(d.get("roughness", 1.0)))
			if kind == "carpaint":
				mat.set_shader_parameter("rust", float(d.get("rust", 0.5)))
			if kind == "signs":
				mat.set_shader_parameter("albedo_tex", tex("res://assets/generated/signs.png"))
				mat.set_shader_parameter("rough_mul", 0.6)
				mat.set_shader_parameter("metal_mul", 0.1)
			if kind == "skyline":
				mat.set_shader_parameter("albedo_tex", tex("res://assets/generated/skyline.png"))
				mat.set_shader_parameter("tile", 26.0)
				mat.set_shader_parameter("rough_mul", 0.85)
			_weather(mat, d.get("weather"))
		"glass":
			mat.shader = load("res://shaders/glass_interior.gdshader")
		"ground":
			mat.shader = load("res://shaders/ground.gdshader")
			var s2 := tex_set(d.tex)
			mat.set_shader_parameter("base_alb", s2.alb)
			mat.set_shader_parameter("base_nrm", s2.nrm)
			mat.set_shader_parameter("base_arm", s2.arm)
			mat.set_shader_parameter("tile", float(tile.get(d.tex, 3.0)))
			mat.set_shader_parameter("grass_amt", float(d.get("grassAmt", 1.0)))
			var gs := tex_set("leafy_grass")
			mat.set_shader_parameter("grass_alb", gs.alb)
			mat.set_shader_parameter("grass_nrm", gs.nrm)
			mat.set_shader_parameter("dirt_alb", tex_set("brown_mud_leaves_01").alb)
			mat.set_shader_parameter("moss_alb", tex_set("concrete_moss").alb)
			mat.set_shader_parameter("overgrowth", tex("res://assets/generated/overgrowth.png"))
		"marking":
			mat.shader = variant_shader("res://shaders/misc.gdshaderinc", ["MARKING"])
			mat.set_shader_parameter("tex", tex("res://assets/generated/paint.png"))
		"water":
			mat.shader = load("res://shaders/water.gdshader")
			mat.set_shader_parameter("wave_nrm", tex("res://assets/textures/misc/waternormals.jpg"))
		"cage":
			mat.shader = variant_shader("res://shaders/misc.gdshaderinc", ["CAGE"], "cull_disabled")
			mat.set_shader_parameter("tex", tex("res://assets/generated/cage.png"))
		"unlit":
			mat.shader = variant_shader("res://shaders/misc.gdshaderinc", ["UNLIT"], "unshaded")
			mat.set_shader_parameter("base_color", Color(0.004, 0.004, 0.004))
		"ph":
			return _ph_material(d)
		"foliage":
			return _foliage_material(d)
		_:
			push_warning("Unknown material kind %s" % kind)
	return mat


func _ph_lookup(model: String, name: String) -> Material:
	if not ph_models.has(model):
		var table := {}
		var scene: PackedScene = load("res://assets/models/%s.glb" % model)
		if scene:
			var inst := scene.instantiate()
			var stack: Array = [inst]
			while stack.size():
				var n: Node = stack.pop_back()
				stack.append_array(n.get_children())
				if n is MeshInstance3D and n.mesh:
					for i in n.mesh.get_surface_count():
						var sm: Material = n.mesh.surface_get_material(i)
						if sm:
							table[sm.resource_name] = sm
			inst.free()
		ph_models[model] = table
	return ph_models[model].get(name)


func _ph_material(d: Dictionary) -> Material:
	var src := _ph_lookup(d.model, d.src)
	if src == null:
		push_warning("Missing Poly Haven material %s/%s" % [d.model, d.src])
		var fb := StandardMaterial3D.new()
		fb.albedo_color = Color(0.5, 0.5, 0.5)
		return fb
	var m: StandardMaterial3D = src.duplicate()
	m.vertex_color_use_as_albedo = true
	if (d.src as String).contains("aircon_unit") and (d.src as String).ends_with("_02"):
		m.albedo_color = Color(0.16, 0.16, 0.16)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold = 0.5
	if (d.src as String).contains("glass"):
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.albedo_color.a = 0.35
		m.roughness = 0.08
	return m


func _foliage_material(d: Dictionary) -> Material:
	var src := _ph_lookup(d.model, d.src) as StandardMaterial3D
	var mat := ShaderMaterial.new()
	var alpha := src != null and src.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED
	var flags := ["USE_ALPHA"] if alpha else []
	mat.shader = variant_shader("res://shaders/foliage.gdshaderinc", flags, "cull_disabled")
	if src:
		mat.set_shader_parameter("albedo_tex", src.albedo_texture)
		mat.set_shader_parameter("albedo_color", src.albedo_color)
		if src.normal_enabled and src.normal_texture:
			mat.set_shader_parameter("normal_tex", src.normal_texture)
			mat.set_shader_parameter("has_normal", true)
		if src.roughness_texture:
			mat.set_shader_parameter("rough_tex", src.roughness_texture)
			mat.set_shader_parameter("has_rough", true)
			var ch := clampi(int(src.roughness_texture_channel), 0, 3)
			var mask := Vector4.ZERO
			mask[ch] = 1.0
			mat.set_shader_parameter("rough_mask", mask)
	mat.set_shader_parameter("tint", hex_color(d.get("tint", 0xffffff)))
	mat.set_shader_parameter("bend", float(d.get("bend", 0.06)))
	mat.set_shader_parameter("flutter", float(d.get("flutter", 0.01)))
	mat.set_shader_parameter("height", float(d.get("height", 1.0)))
	mat.set_shader_parameter("translucency", float(d.get("translucency", 0.5)))
	return mat


## Materials for the procedural vegetation layers that are not in level.json.
func special(name: String) -> Material:
	if cache.has(name):
		return cache[name]
	var mat := ShaderMaterial.new()
	match name:
		"vine":
			mat.shader = variant_shader("res://shaders/foliage.gdshaderinc", ["USE_ALPHA", "HANG", "VINE_UV"], "cull_disabled")
			mat.set_shader_parameter("albedo_tex", tex("res://assets/generated/vine.png"))
			mat.set_shader_parameter("bend", 0.35)
			mat.set_shader_parameter("flutter", 0.03)
			mat.set_shader_parameter("translucency", 0.6)
			mat.set_shader_parameter("tint", Color(0.95, 1.0, 0.9))
			mat.set_shader_parameter("alpha_cut", 0.45)
		"ivy":
			mat.shader = variant_shader("res://shaders/foliage.gdshaderinc", ["USE_ALPHA"], "cull_disabled")
			mat.set_shader_parameter("albedo_tex", tex("res://assets/generated/ivy.png"))
			mat.set_shader_parameter("bend", 0.02)
			mat.set_shader_parameter("flutter", 0.008)
			mat.set_shader_parameter("translucency", 0.5)
			mat.set_shader_parameter("tint", Color(0.9, 1.0, 0.88))
		"litter":
			mat.shader = variant_shader("res://shaders/misc.gdshaderinc", ["LITTER"], "cull_disabled")
			mat.set_shader_parameter("tex", tex("res://assets/generated/litter.png"))
	cache[name] = mat
	return mat
