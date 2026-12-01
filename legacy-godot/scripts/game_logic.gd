class_name GameLogic
extends Node3D
## Objectives: find four fuel cans, fuel the relay generator, broadcast on the radio.

var player: Player
var ui: GameUI
var audio: AudioManager
var life: Life
var items: Array = []
var stage := "search"  # search -> fuel -> radio -> ending -> done
var found := 0
var time := 0.0
var end_t := 0.0
var end_from := Transform3D()
var end_shown := false
var relay := Vector3.ZERO
var generator: Node3D
var radio: Node3D
var relay_light: OmniLight3D
var glint_tex: Texture2D


func setup(level: Dictionary, loader: LevelLoader, p: Player, u: GameUI, a: AudioManager, l: Life) -> void:
	player = p
	ui = u
	audio = a
	life = l
	glint_tex = _make_glint()
	var r: Array = level.markers.relay
	relay = Vector3(r[0], r[1], r[2])
	for c in level.markers.cans:
		var pos := Vector3(c.pos[0], c.pos[1], c.pos[2])
		var node := _object(loader.template_meshes.get("jerrycan"), pos, c.yaw)
		var g := _glint()
		g.position = Vector3(0, 0.55, 0)
		node.add_child(g)
		items.append({"pos": pos, "node": node, "glint": g, "taken": false, "hint": c.hint})
	generator = _object(loader.template_meshes.get("generator"), relay + Vector3(0.6, 0, -0.6), 1.4)
	radio = _object(loader.template_meshes.get("radio"), relay + Vector3(-0.3, 0.76, 0.6), -1.3, 1.4)
	relay_light = OmniLight3D.new()
	relay_light.light_color = Color(1.0, 0.75, 0.45)
	relay_light.omni_range = 5.0
	relay_light.light_energy = 0.0
	relay_light.shadow_enabled = true
	add_child(relay_light)
	relay_light.global_position = relay + Vector3(-0.3, 1.3, 0.6)
	_update_objective()


func _make_glint() -> Texture2D:
	var g := Gradient.new()
	g.set_color(0, Color(1.0, 0.95, 0.8, 1.0))
	g.add_point(0.2, Color(1.0, 0.85, 0.6, 0.5))
	g.set_color(g.get_point_count() - 1, Color(1.0, 0.8, 0.5, 0.0))
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	t.width = 64
	t.height = 64
	return t


func _glint() -> Sprite3D:
	var s := Sprite3D.new()
	s.texture = glint_tex
	s.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	s.shaded = false
	s.transparent = true
	s.pixel_size = 0.006
	s.modulate = Color(3.0, 2.6, 2.0, 1.0)
	s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return s


func _object(mesh: Mesh, pos: Vector3, yaw: float, s: float = 1.0) -> Node3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	add_child(mi)
	mi.global_position = pos
	mi.rotation.y = yaw
	mi.scale = Vector3.ONE * s
	return mi


func targets() -> Array:
	var out := []
	if stage == "search":
		for it in items:
			if not it.taken:
				out.append({"pos": it.pos, "label": "FUEL"})
	elif stage == "fuel" or stage == "radio":
		out.append({"pos": relay, "label": "RELAY"})
	return out


func _update_objective() -> void:
	var t := ""
	match stage:
		"search": t = "Find fuel for the relay generator (%d/4)" % found
		"fuel": t = "Bring the fuel to the relay camp on the canal bridge"
		"radio": t = "Power on the radio and broadcast"
		_: t = "Explore the city"
	ui.set_objective(t)


func _interact_target() -> Dictionary:
	var cam := player.camera
	var dir := -cam.global_transform.basis.z
	var best := {}
	var best_s := [0.86]
	var consider := func(pos: Vector3, data: Dictionary):
		var to := pos - cam.global_position
		if to.length() > 2.8:
			return
		var s := to.normalized().dot(dir)
		if s > best_s[0]:
			best_s[0] = s
			best.clear()
			best.merge(data)
	if stage == "search":
		for it in items:
			if not it.taken:
				consider.call(it.node.global_position + Vector3(0, 0.25, 0), {"label": "Pick up fuel can", "item": it})
	elif stage == "fuel":
		consider.call(generator.global_position + Vector3(0, 0.3, 0), {"label": "Fuel the generator", "relay": "fuel"})
	elif stage == "radio":
		consider.call(radio.global_position + Vector3(0, 0.1, 0), {"label": "Broadcast on the radio", "relay": "radio"})
	return best


func update(delta: float) -> void:
	time += delta
	var cam_pos := player.camera.global_position
	for it in items:
		if it.taken:
			continue
		var d: float = it.node.global_position.distance_to(cam_pos)
		it.glint.modulate.a = clampf(1.0 - (d - 4.0) / 22.0, 0.0, 1.0) * (0.55 + 0.45 * sin(time * 3.0 + it.pos.x))
	if stage == "ending":
		_update_ending(delta)
		return
	var target := _interact_target() if player.enabled else {}
	ui.set_prompt("[E]  " + target.label if target.size() else "")
	if target.size() and Input.is_action_just_pressed("interact"):
		_interact(target)
	if relay_light.light_energy > 0.0:
		relay_light.light_energy = 1.2 + sin(time * 13.0) * 0.08


func _interact(t: Dictionary) -> void:
	if t.get("relay") == "fuel":
		stage = "radio"
		audio.start_generator(generator.global_position)
		ui.show_toast("The generator coughs, then catches.")
		relay_light.light_energy = 1.2
		_update_objective()
		return
	if t.get("relay") == "radio":
		_start_ending()
		return
	var it: Dictionary = t.item
	it.taken = true
	it.node.hide()
	found += 1
	audio.play("pickup")
	ui.show_toast("Fuel can %d/4" % found if found < 4 else "That should be enough fuel.")
	if found >= 4:
		stage = "fuel"
	_update_objective()


func _start_ending() -> void:
	stage = "ending"
	end_t = 0.0
	end_shown = false
	player.enabled = false
	player.camera_locked = true
	ui.set_prompt("")
	audio.play("radio")
	life.scatter()
	end_from = player.camera.global_transform
	ui.show_toast("...static... then a voice. Faint, but real.", 6.0)


func _update_ending(delta: float) -> void:
	end_t += delta
	var t := minf(1.0, end_t / 14.0)
	var e := t * t * (3.0 - 2.0 * t)
	var cam := player.camera
	var p := end_from.origin + Vector3(e * 8.0, e * 26.0, -e * 2.0)
	var yaw := lerp_angle(player.yaw, PI * 0.5 + 0.05, e)
	cam.global_transform = Transform3D(Basis.from_euler(Vector3(lerpf(player.pitch, -0.18, e), yaw, 0.0)), p)
	if end_t > 13.0 and not end_shown:
		end_shown = true
		var mins := int(time / 60.0)
		var secs := int(time) % 60
		ui.show_ending("Somewhere beyond the canopy, someone was listening.\nFor the first time in twelve years, the city answered back.",
			"Time %dm %02ds  ·  Distance walked %d m" % [mins, secs, int(player.distance)])
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func finish_ending() -> void:
	stage = "done"
	player.enabled = true
	player.camera_locked = false
	player.camera.transform = Transform3D.IDENTITY
	_update_objective()
