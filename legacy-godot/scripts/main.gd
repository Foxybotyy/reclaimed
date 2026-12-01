extends Node3D
## Boot, menus, pause and the per-frame loop that ties the systems together.
## Command-line (after "--"): --autostart, --cam=x,y,z,yawDeg,pitchDeg, --shot=<png path>, --shot-delay=<s>

var ui: GameUI
var sky: SkyManager
var loader: LevelLoader
var player: Player
var game: GameLogic
var audio: AudioManager
var life: Life
var level: Dictionary
var playing := false
var loaded := false
var free_cam: Variant = null
var shot_path := ""
var shots: Array = []
var shot_t := 0.0
var shot_delay := 8.0
var autostart := false
var timer := 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_setup_input()
	for arg in OS.get_cmdline_user_args():
		if arg == "--autostart":
			autostart = true
		elif arg.begins_with("--cam="):
			var v := arg.substr(6).split(",")
			free_cam = [float(v[0]), float(v[1]), float(v[2]), deg_to_rad(float(v[3])), deg_to_rad(float(v[4]) if v.size() > 4 else 0.0)]
		elif arg.begins_with("--shot="):
			shot_path = arg.substr(7)
		elif arg.begins_with("--shots="):
			# name@x,y,z,yaw,pitch;name2@...  (saved next to --shot path's folder)
			for spec in arg.substr(8).split(";"):
				var parts := spec.split("@")
				var v2 := parts[1].split(",")
				shots.append({"name": parts[0], "cam": [float(v2[0]), float(v2[1]), float(v2[2]), deg_to_rad(float(v2[3])), deg_to_rad(float(v2[4]))]})
		elif arg.begins_with("--shot-delay="):
			shot_delay = float(arg.substr(13))
	if not ("--windowed" in OS.get_cmdline_args() or shot_path != ""):
		_apply_window()
	Settings.changed.connect(_on_setting)

	ui = GameUI.new()
	ui.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(ui)
	sky = SkyManager.new()
	add_child(sky)
	sky.setup()
	sky.apply_preset(Settings.get_value("time_of_day"))
	loader = LevelLoader.new()
	loader.name = "Level"
	add_child(loader)
	loader.progress.connect(ui.set_loading)
	await loader.build()
	level = loader.level

	player = Player.new()
	player.name = "Player"
	player.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(player)
	var sp: Array = level.markers.spawn.pos
	player.teleport(Vector3(sp[0], sp[1] + 0.05, sp[2]), level.markers.spawn.yaw)
	audio = AudioManager.new()
	add_child(audio)
	player.footstep.connect(func(pos, k): audio.footstep(loader.grass_at(pos), k))
	life = Life.new()
	add_child(life)
	life.setup(level, loader.template_meshes.get("rat"))
	game = GameLogic.new()
	add_child(game)
	game.setup(level, loader, player, ui, audio, life)
	ui.play_pressed.connect(_play)
	ui.quit_pressed.connect(func(): get_tree().quit())
	ui.continue_pressed.connect(_continue_after_ending)
	print("[level] multimeshes=%d instances=%d trees=%d" % [loader.stats.multimeshes, loader.stats.instances, loader.stats.trees])
	loaded = true
	ui.set_loading(1.0, "Ready")
	ui.hide_loading()
	var board := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--storyboard="):
			board = arg.substr(13)
	if "--cinematic" in OS.get_cmdline_user_args() or board != "":
		for it in game.items:
			it.glint.visible = false
		var cine: Node = load("res://scripts/cinematic.gd").new()
		add_child(cine)
		playing = true
		cine.run(self, board)
		return
	if "--autotest" in OS.get_cmdline_user_args():
		var t: Node = load("res://scripts/autotest.gd").new()
		add_child(t)
		t.run(self)
		return
	var keep_ui := "--ui" in OS.get_cmdline_user_args()
	if (free_cam != null or shot_path != "") and not keep_ui:
		ui.visible = false
		ui.hud.hide()
		ui.menu.hide()
		playing = true
	elif keep_ui and shot_path != "" and free_cam == null:
		ui.show_menu(false)
	elif keep_ui and free_cam != null:
		ui.hide_menu()
		playing = true
	elif autostart:
		_play()
	else:
		ui.show_menu(false)
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _setup_input() -> void:
	var map := {
		"move_forward": [KEY_W, KEY_UP], "move_back": [KEY_S, KEY_DOWN], "move_left": [KEY_A, KEY_LEFT], "move_right": [KEY_D, KEY_RIGHT],
		"sprint": [KEY_SHIFT], "crouch": [KEY_C, KEY_CTRL], "jump": [KEY_SPACE], "interact": [KEY_E], "flashlight": [KEY_F],
		"pause": [KEY_ESCAPE], "photo": [KEY_P], "fullscreen": [KEY_F11],
	}
	for action in map.keys():
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		for k in map[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = k
			InputMap.action_add_event(action, ev)


func _apply_window() -> void:
	var fs: bool = Settings.get_value("fullscreen")
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if fs else DisplayServer.WINDOW_MODE_MAXIMIZED)


func _on_setting(key: String, _v: Variant) -> void:
	if key == "fullscreen":
		_apply_window()


func _play() -> void:
	ui.hide_menu()
	get_tree().paused = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	playing = true


func _pause() -> void:
	playing = false
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	ui.show_menu(true)


func _continue_after_ending() -> void:
	game.finish_ending()
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if not loaded:
		return
	if event.is_action_pressed("fullscreen"):
		Settings.set_value("fullscreen", not Settings.get_value("fullscreen"))
	if event.is_action_pressed("photo"):
		ui.hud.visible = not ui.hud.visible
	if event.is_action_pressed("pause") and game.stage != "ending":
		if playing:
			_pause()
		elif ui.menu.visible and get_tree().paused:
			_play()
	if event is InputEventMouseButton and event.pressed and playing and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and not ui.ending.visible:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _process(delta: float) -> void:
	if not loaded:
		return
	timer += delta
	if free_cam != null:
		player.camera_locked = true
		player.enabled = false
		player.camera.global_transform = Transform3D(Basis.from_euler(Vector3(free_cam[4], free_cam[3], 0.0)), Vector3(free_cam[0], free_cam[1], free_cam[2]))
	if get_tree().paused:
		return
	var cam := player.camera.global_position
	game.update(delta)
	life.update(delta, cam)
	var in_alley := cam.x > 13.0 and cam.x < 76.0 and cam.z > 16.0 and cam.z < 23.0
	audio.update(delta, cam, in_alley)
	ui.update_hud(delta, player.yaw, cam, game.targets(), player.stamina, player.sprinting)
	if shots.size() and shot_path != "":
		if free_cam == null:
			free_cam = shots[0].cam
		if timer > shot_delay:
			shot_t += delta
			if shot_t > 0.0 and shot_t < 100.0:
				free_cam = shots[0].cam
			if shot_t > 5.0:
				var img2 := get_viewport().get_texture().get_image()
				img2.save_png(shot_path.get_base_dir().path_join(shots[0].name + ".png"))
				print("[shot] %s fps=%d draws=%d prims=%d" % [shots[0].name, Engine.get_frames_per_second(), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
				shots.pop_front()
				shot_t = 0.0
				if shots.is_empty():
					get_tree().quit()
				else:
					free_cam = shots[0].cam
		return
	if shot_path != "" and timer > shot_delay:
		var info := "fps=%d draws=%d prims=%d" % [Engine.get_frames_per_second(), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)]
		print("[shot] ", info)
		var img := get_viewport().get_texture().get_image()
		img.save_png(shot_path)
		shot_path = ""
		get_tree().quit()
