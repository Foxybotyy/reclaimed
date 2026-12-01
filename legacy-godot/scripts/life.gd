class_name Life
extends Node3D
## Ambient life: flocks of crows circling the towers, and rats that bolt when you get close.

const BIRD_SHADER := """
shader_type spatial;
render_mode cull_disabled;
void vertex() {
	float wing = COLOR.r * 2.0 - 1.0;
	float ph = INSTANCE_CUSTOM.x * 6.2831;
	float flap = sin(TIME * (8.0 + INSTANCE_CUSTOM.y * 3.0) + ph) * 0.8 * INSTANCE_CUSTOM.z;
	float ax = abs(VERTEX.x);
	VERTEX.y += abs(wing) * sin(flap) * ax * 1.3;
	VERTEX.x = sign(VERTEX.x) * ax * cos(flap * abs(wing));
}
void fragment() {
	ALBEDO = vec3(0.025, 0.025, 0.028);
	ROUGHNESS = 0.7;
	SPECULAR = 0.3;
}
"""

var birds: Array = []
var mm: MultiMesh
var rats: Array = []


func setup(level: Dictionary, rat_mesh: Mesh) -> void:
	_build_birds()
	if rat_mesh:
		for p in level.markers.rats:
			var mi := MeshInstance3D.new()
			mi.mesh = rat_mesh
			mi.scale = Vector3.ONE * 1.5
			add_child(mi)
			mi.global_position = Vector3(p[0], p[1], p[2])
			mi.rotation.y = randf() * TAU
			rats.append({"node": mi, "home": mi.global_position, "state": "idle", "t": randf() * 3.0, "dir": Vector3.RIGHT})


func _build_birds() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tri := func(a: Vector3, b: Vector3, c: Vector3, w: float):
		for v in [a, b, c]:
			st.set_color(Color(w, 0, 0))
			st.set_normal(Vector3.UP)
			st.add_vertex(v)
	tri.call(Vector3(0, 0, -0.32), Vector3(0.05, 0, 0.2), Vector3(-0.05, 0, 0.2), 0.5)
	tri.call(Vector3(0, 0.03, -0.1), Vector3(0.05, 0, 0.2), Vector3(-0.05, 0, 0.2), 0.5)
	tri.call(Vector3(0.03, 0, -0.1), Vector3(0.55, 0, 0.05), Vector3(0.03, 0, 0.12), 1.0)
	tri.call(Vector3(-0.03, 0, -0.1), Vector3(-0.03, 0, 0.12), Vector3(-0.55, 0, 0.05), 0.0)
	tri.call(Vector3(0, 0, 0.18), Vector3(0.1, 0, 0.38), Vector3(-0.1, 0, 0.38), 0.5)
	var mesh := st.commit()
	var mat := ShaderMaterial.new()
	mat.shader = Shader.new()
	mat.shader.code = BIRD_SHADER
	mesh.surface_set_material(0, mat)
	mm = MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = mesh
	mm.instance_count = 36
	for i in mm.instance_count:
		var flock := 0 if i < 20 else 1
		birds.append({
			"c": Vector3(10, 0, 40) if flock == 0 else Vector3(-60, 0, -50),
			"r": randf_range(14, 40), "h": randf_range(38, 72), "w": randf_range(0.18, 0.35) * (1.0 if randf() < 0.5 else -1.0),
			"a": randf() * TAU, "bob": randf() * 6.0, "s": randf_range(0.9, 1.3), "flee": 0.0,
		})
		mm.set_instance_custom_data(i, Color(randf(), randf(), 1.0, 0))
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.custom_aabb = AABB(Vector3(-400, -10, -400), Vector3(800, 300, 800))
	add_child(mmi)


func scatter() -> void:
	for b in birds:
		b.flee = 1.0


func update(delta: float, cam: Vector3) -> void:
	for i in birds.size():
		var b: Dictionary = birds[i]
		b.a += b.w * delta * (1.0 + b.flee * 2.0)
		if b.flee > 0.0:
			b.h += delta * 6.0
			b.r += delta * 10.0
		var pos := Vector3(b.c.x + cos(b.a) * b.r, b.h + sin(b.a * 3.0 + b.bob) * 2.0, b.c.z + sin(b.a) * b.r)
		var vel := Vector3(-sin(b.a), 0, cos(b.a)) * signf(b.w)
		var bb := Basis.looking_at(vel, Vector3.UP).rotated(vel.normalized(), -signf(b.w) * 0.35)
		mm.set_instance_transform(i, Transform3D(bb.scaled(Vector3.ONE * b.s * 1.1), pos))
	for r in rats:
		var node: Node3D = r.node
		var d := node.global_position.distance_to(cam)
		match r.state:
			"idle":
				r.t -= delta
				if d < 6.0:
					r.state = "flee"
					r.dir = (node.global_position - cam) * Vector3(1, 0, 1)
					r.dir = r.dir.normalized()
					r.t = 2.2
				elif r.t < 0.0:
					r.t = randf_range(1.0, 4.0)
					node.rotation.y += randf_range(-1.5, 1.5)
			"flee":
				r.t -= delta
				node.global_position += r.dir * delta * 3.2
				node.rotation.y = atan2(r.dir.x, r.dir.z)
				if r.t < 0.0:
					r.state = "gone"
					node.hide()
					r.t = 25.0
			"gone":
				r.t -= delta
				if r.t < 0.0 and d > 25.0:
					node.global_position = r.home
					node.show()
					r.state = "idle"
