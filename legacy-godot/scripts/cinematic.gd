extends Node
## Cinematic director: plays res://cinematic/shots.json on the player camera.
## `-- --cinematic` plays it (use with --write-movie to record); `-- --storyboard=<dir>` saves one frame per shot.

var main: Node
var cam: Camera3D
var shots: Array = []
var total := 0.0
var t := 0.0
var cur := -1
var walked := 0.0
var last_pos := Vector3.ZERO
var step_acc := 0.0
var title: Label
var subtitle: Label
var fade: ColorRect
var attrs: CameraAttributesPractical
var storyboard_dir := ""
var start_at := 0.0
var stop_at := -1.0
var last_log := -1
var wall0 := 0


func run(m: Node, board_dir: String = "") -> void:
	main = m
	storyboard_dir = board_dir
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://cinematic/shots.json"))
	shots = data.shots
	for s in shots:
		total += float(s.dur)
	var p: Player = main.player
	p.enabled = false
	p.camera_locked = true
	cam = p.camera
	attrs = CameraAttributesPractical.new()
	cam.attributes = attrs
	main.ui.hud.hide()
	main.ui.menu.hide()
	main.ui.loading.hide()
	_build_overlay()
	if storyboard_dir != "":
		await _storyboard()
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--cine-start="):
			start_at = float(arg.substr(13))
		elif arg.begins_with("--cine-len="):
			stop_at = float(arg.substr(11))
	t = start_at
	if stop_at > 0.0:
		stop_at += start_at
	wall0 = Time.get_ticks_msec()
	print("[cine] start at process frame %d" % Engine.get_process_frames())
	set_process(true)


func _build_overlay() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 20
	add_child(layer)
	var font: Font = load("res://assets/fonts/Rajdhani-SemiBold.ttf")
	var body: Font = load("res://assets/fonts/Inter.ttf")
	title = Label.new()
	title.text = "R E C L A I M E D"
	title.add_theme_font_override("font", font)
	title.add_theme_font_size_override("font_size", 120)
	title.add_theme_color_override("font_color", Color(0.96, 0.94, 0.9))
	title.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.45))
	title.add_theme_constant_override("shadow_offset_y", 3)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	title.set_anchors_preset(Control.PRESET_FULL_RECT)
	title.modulate.a = 0.0
	layer.add_child(title)
	subtitle = Label.new()
	subtitle.text = "the city belongs to the forest now"
	subtitle.add_theme_font_override("font", body)
	subtitle.add_theme_font_size_override("font_size", 26)
	subtitle.add_theme_color_override("font_color", Color(0.95, 0.94, 0.9, 0.8))
	subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	subtitle.set_anchors_preset(Control.PRESET_FULL_RECT)
	subtitle.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	subtitle.position.y = 95
	subtitle.modulate.a = 0.0
	layer.add_child(subtitle)
	fade = ColorRect.new()
	fade.color = Color(0, 0, 0, 1)
	fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(fade)


static func _v(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


static func _spline(keys: Array, u: float) -> Vector3:
	var n := keys.size()
	if n == 1:
		return _v(keys[0])
	var f := clampf(u, 0.0, 1.0) * (n - 1)
	var i := mini(int(f), n - 2)
	var tt := f - i
	var p0 := _v(keys[maxi(i - 1, 0)])
	var p1 := _v(keys[i])
	var p2 := _v(keys[i + 1])
	var p3 := _v(keys[mini(i + 2, n - 1)])
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * tt + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * tt * tt + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * tt * tt * tt)


func _pose(s: Dictionary, local: float) -> Transform3D:
	var u := local / float(s.dur)
	if s.get("ease", "linear") == "inout":
		u = u * u * (3.0 - 2.0 * u)
	var pos := _spline(s.pos, u)
	var look := _spline(s.look, u)
	var roll := 0.0
	if s.get("walk", false):
		# handheld first-person feel: head bob tied to distance walked + slow breathing sway
		var ph := walked * 2.1
		pos.y += sin(ph * 2.0) * 0.032
		var dir := (look - pos).normalized()
		var side := dir.cross(Vector3.UP).normalized()
		pos += side * cos(ph) * 0.022
		roll = cos(ph) * 0.006
		look += Vector3(sin(t * 0.7) * 0.25, sin(t * 0.9) * 0.18, 0.0)
	else:
		# drones still drift a little
		look += Vector3(sin(t * 0.31) * 0.15, sin(t * 0.43) * 0.1, cos(t * 0.37) * 0.15)
	var fwd := (look - pos).normalized()
	var up := Vector3.UP if absf(fwd.y) < 0.995 else Vector3.FORWARD
	var b := Basis.looking_at(fwd, up)
	b = b.rotated(fwd, roll)
	return Transform3D(b, pos)


func _shot_at(time: float) -> Array:
	var acc := 0.0
	for i in shots.size():
		var d := float(shots[i].dur)
		if time < acc + d or i == shots.size() - 1:
			return [i, clampf(time - acc, 0.0, d)]
		acc += d
	return [shots.size() - 1, 0.0]


func _enter(i: int) -> void:
	var s: Dictionary = shots[i]
	cur = i
	walked = 0.0
	step_acc = 0.0
	last_pos = _v(s.pos[0])
	cam.fov = float(s.fov)
	attrs.dof_blur_near_enabled = s.has("dof_near")
	attrs.dof_blur_far_enabled = s.has("dof_far")
	if s.has("dof_near"):
		attrs.dof_blur_near_distance = float(s.dof_near)
		attrs.dof_blur_near_transition = 0.6
		attrs.dof_blur_amount = 0.08
	if s.has("dof_far"):
		attrs.dof_blur_far_distance = float(s.dof_far)
		attrs.dof_blur_far_transition = 6.0
		attrs.dof_blur_amount = 0.06
	match s.get("event", ""):
		"generator":
			main.audio.start_generator(main.game.generator.global_position)
			main.game.relay_light.light_energy = 1.2
		"radio":
			main.audio.play("radio")
			main.life.scatter()


func _process(delta: float) -> void:
	t += delta
	if t >= total or (stop_at > 0.0 and t >= stop_at):
		print("[cine] finished t=%.2f wall=%.1fs" % [t, (Time.get_ticks_msec() - wall0) / 1000.0])
		get_tree().quit()
		return
	if int(t) != last_log:
		last_log = int(t)
		print("[cine] t=%d shot=%d delta=%.4f wall=%.1fs fps=%d" % [int(t), _shot_at(t)[0], delta, (Time.get_ticks_msec() - wall0) / 1000.0, Engine.get_frames_per_second()])
	var r := _shot_at(t)
	var i: int = r[0]
	var local: float = r[1]
	if i != cur:
		_enter(i)
	var s: Dictionary = shots[i]
	var pose := _pose(s, local)
	if s.get("walk", false):
		var flat := Vector3(pose.origin.x, 0.0, pose.origin.z)
		var moved := flat.distance_to(Vector3(last_pos.x, 0.0, last_pos.z))
		walked += moved
		step_acc += moved
		last_pos = pose.origin
		if step_acc > 1.1:
			step_acc = 0.0
			main.audio.footstep(main.loader.grass_at(pose.origin), 0.35)
	cam.global_transform = pose
	# titles and fades
	fade.color.a = clampf(1.0 - t / 1.8, 0.0, 1.0) + clampf((t - (total - 2.5)) / 2.0, 0.0, 1.0)
	var ta := 0.0
	if s.get("title", "") == "open":
		ta = smoothstep(2.0, 4.0, local) * (1.0 - smoothstep(8.5, 10.5, local))
	elif s.get("title", "") == "close":
		ta = smoothstep(7.0, 9.5, local)
	title.modulate.a = ta
	subtitle.modulate.a = ta * (smoothstep(0.4, 1.0, ta) if s.get("title", "") == "close" else 0.0)


func _storyboard() -> void:
	set_process(false)
	fade.color.a = 0.0
	var acc := 0.0
	for i in shots.size():
		var s: Dictionary = shots[i]
		_enter(i)
		for frac in [0.15, 0.6]:
			t = acc + float(s.dur) * frac
			cam.global_transform = _pose(s, float(s.dur) * frac)
			for k in 20:
				await get_tree().process_frame
			var img := get_viewport().get_texture().get_image()
			img.save_jpg(storyboard_dir.path_join("%02d_%s_%d.jpg" % [i, s.name, int(frac * 100)]), 0.85)
		acc += float(s.dur)
	print("[storyboard] done")
	get_tree().quit()
