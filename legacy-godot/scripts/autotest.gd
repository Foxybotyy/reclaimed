extends Node
## Automated play-through used during development: `-- --autotest`
## Exercises walking, collision, curb steps, every pickup, the generator, the radio and the ending.

var main: Node
var log_lines: Array[String] = []
var failures := 0


func check(cond: bool, msg: String) -> void:
	var line := ("PASS  " if cond else "FAIL  ") + msg
	log_lines.append(line)
	print("[autotest] ", line)
	if not cond:
		failures += 1


func hold(action: String, secs: float, also: String = "") -> void:
	# re-press every physics tick: Godot releases held input whenever the window loses focus
	var t := 0.0
	while t < secs:
		Input.action_press(action)
		if also != "":
			Input.action_press(also)
		await get_tree().physics_frame
		t += get_physics_process_delta_time()
	Input.action_release(action)
	if also != "":
		Input.action_release(also)


func face(target: Vector3) -> void:
	var p: Player = main.player
	var d := target - p.camera.global_position
	p.yaw = atan2(-d.x, -d.z)
	p.pitch = atan2(d.y, Vector2(d.x, d.z).length())
	p._apply_camera(0.0, 0.0)
	await get_tree().process_frame


func run(m: Node) -> void:
	main = m
	var p: Player = main.player
	var g: GameLogic = main.game
	main._play()
	await get_tree().create_timer(1.0).timeout

	# 0. mouse look reaches the player through the HUD
	var start_spawn := p.global_position
	var start_yaw := float(main.level.markers.spawn.yaw)
	var yaw0 := p.yaw
	var pitch0 := p.pitch
	var mm := InputEventMouseMotion.new()
	mm.relative = Vector2(150, -60)
	mm.position = get_viewport().get_visible_rect().size * 0.5
	# push_input runs the event through the GUI and _input synchronously, so only this event counts
	get_viewport().push_input(mm)
	check(absf(p.yaw - yaw0) > 0.1 and absf(p.pitch - pitch0) > 0.05, "mouse look turns the camera (yaw %.2f -> %.2f, pitch %.2f -> %.2f)" % [yaw0, p.yaw, pitch0, p.pitch])
	# from here on ignore the real mouse so it cannot steer the scripted walk
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	p.teleport(start_spawn, start_yaw)

	# 1. walking west down the alley from the spawn
	var start := p.global_position
	await hold("move_forward", 3.0)
	var moved := start.distance_to(p.global_position)
	check(moved > 7.0, "walked %.1f m in 3 s (expect > 7)" % moved)
	check(absf(p.global_position.y) < 0.5, "stayed on the ground (y=%.2f)" % p.global_position.y)

	# 2. walls block: walk north into the alley wall
	p.teleport(Vector3(40, 0.05, 19.5), 0.0)
	await hold("move_forward", 2.0)
	check(p.global_position.z > 15.6, "alley wall blocks movement (z=%.2f)" % p.global_position.z)

	# 3. curb step: walk from the avenue road onto the east sidewalk
	p.teleport(Vector3(6.5, 0.05, 40.0), -PI * 0.5)
	await hold("move_forward", 2.0)
	check(p.global_position.x > 8.6 and p.global_position.y > 0.1, "stepped up onto the sidewalk (x=%.2f y=%.2f)" % [p.global_position.x, p.global_position.y])

	# 4. sprint drains stamina
	p.teleport(Vector3(0, 0.05, 100), 0.0)
	await hold("move_forward", 2.5, "sprint")
	check(p.stamina < 0.9, "sprinting drains stamina (%.2f)" % p.stamina)

	# 5. pick up every fuel can
	for it in g.items:
		var pos: Vector3 = it.node.global_position
		p.teleport(pos + Vector3(1.4, 0.05, 0.0), 0.0)
		await get_tree().physics_frame
		await face(pos + Vector3(0, 0.25, 0))
		var t := g._interact_target()
		check(t.size() > 0, "fuel can at (%.0f, %.0f) is interactable" % [pos.x, pos.z])
		if t.size():
			g._interact(t)
	check(g.found == 4 and g.stage == "fuel", "all fuel collected, stage=%s" % g.stage)

	# 6. fuel the generator, then broadcast
	p.teleport(g.relay + Vector3(2.0, 0.0, -0.6), 0.0)
	await get_tree().physics_frame
	await face(g.generator.global_position + Vector3(0, 0.3, 0))
	var tg := g._interact_target()
	check(tg.get("relay") == "fuel", "generator is interactable")
	if tg.size():
		g._interact(tg)
	check(g.stage == "radio", "generator running, stage=%s" % g.stage)
	await face(g.radio.global_position + Vector3(0, 0.1, 0))
	var tr := g._interact_target()
	check(tr.get("relay") == "radio", "radio is interactable")
	if tr.size():
		g._interact(tr)
	check(g.stage == "ending", "ending started")
	await get_tree().create_timer(14.5).timeout
	check(main.ui.ending.visible, "ending screen shown")

	print("[autotest] %d checks, %d failed" % [log_lines.size(), failures])
	get_tree().quit(1 if failures else 0)
