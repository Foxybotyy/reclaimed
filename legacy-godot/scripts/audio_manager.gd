class_name AudioManager
extends Node3D
## Ambience beds, positional canal water and birdsong, footsteps and one-shot effects.

var wind: AudioStreamPlayer
var leaves: AudioStreamPlayer
var rumble: AudioStreamPlayer
var water: AudioStreamPlayer3D
var steps: AudioStreamPlayer
var sfx: AudioStreamPlayer
var generator: AudioStreamPlayer3D
var birds: Array[AudioStreamPlayer3D] = []
var bird_streams: Array[AudioStream] = []
var hard_steps: Array[AudioStream] = []
var grass_steps: Array[AudioStream] = []
var creaks: Array[AudioStream] = []
var next_bird := 2.0
var next_creak := 14.0
var canal_z := -50.0


func _ready() -> void:
	_setup_buses()
	wind = _bed("amb_wind", -21.0)
	leaves = _bed("amb_leaves", -23.0)
	rumble = _bed("amb_rumble", -22.0)
	water = AudioStreamPlayer3D.new()
	water.stream = _loop(load("res://assets/audio/amb_water.wav"))
	water.volume_db = -4.0
	water.unit_size = 12.0
	water.max_distance = 60.0
	water.bus = "World"
	add_child(water)
	water.play()
	steps = AudioStreamPlayer.new()
	steps.bus = "World"
	add_child(steps)
	sfx = AudioStreamPlayer.new()
	add_child(sfx)
	for i in 10:
		bird_streams.append(load("res://assets/audio/bird_%d.wav" % i))
	for i in 6:
		hard_steps.append(load("res://assets/audio/step_hard_%d.wav" % i))
		grass_steps.append(load("res://assets/audio/step_grass_%d.wav" % i))
	for i in 3:
		creaks.append(load("res://assets/audio/creak_%d.wav" % i))
	for i in 4:
		var b := AudioStreamPlayer3D.new()
		b.unit_size = 18.0
		b.max_distance = 140.0
		b.volume_db = -6.0
		b.bus = "World"
		add_child(b)
		birds.append(b)
	_apply_volume()
	Settings.changed.connect(_on_setting)


func _on_setting(key: String, _value: Variant) -> void:
	if key == "volume":
		_apply_volume()


func _setup_buses() -> void:
	if AudioServer.get_bus_index("World") != -1:
		return
	AudioServer.add_bus()
	var idx := AudioServer.bus_count - 1
	AudioServer.set_bus_name(idx, "World")
	AudioServer.set_bus_send(idx, "Master")
	var rev := AudioEffectReverb.new()
	rev.room_size = 0.55
	rev.damping = 0.6
	rev.wet = 0.12
	rev.dry = 1.0
	rev.spread = 0.8
	AudioServer.add_bus_effect(idx, rev)


func _apply_volume() -> void:
	var v: float = Settings.get_value("volume")
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(v, 0.0001)))


func _loop(s: AudioStream) -> AudioStream:
	if s is AudioStreamWAV:
		var w := s as AudioStreamWAV
		w.loop_mode = AudioStreamWAV.LOOP_FORWARD
		w.loop_begin = 0
		w.loop_end = int(w.get_length() * w.mix_rate)
	return s


func _bed(name: String, db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.stream = _loop(load("res://assets/audio/%s.wav" % name))
	p.volume_db = db
	add_child(p)
	p.play(randf() * 10.0)
	return p


func update(delta: float, cam: Vector3, in_alley: bool) -> void:
	# canal water follows the listener along the canal
	water.global_position = Vector3(cam.x, -4.0, canal_z)
	# alleys are sheltered from the wind
	var shelter := 0.6 if in_alley else 1.0
	wind.volume_db = lerpf(wind.volume_db, -21.0 + linear_to_db(shelter) + clampf(cam.y / 30.0, 0.0, 1.0) * 2.0, delta)
	leaves.volume_db = lerpf(leaves.volume_db, -23.0 + (-6.0 if in_alley else 0.0), delta)
	next_bird -= delta
	if next_bird <= 0.0:
		next_bird = randf_range(1.5, 7.0)
		for b in birds:
			if not b.playing:
				var a := randf() * TAU
				var r := randf_range(10.0, 45.0)
				b.global_position = cam + Vector3(cos(a) * r, randf_range(6.0, 22.0), sin(a) * r)
				b.stream = bird_streams.pick_random()
				b.pitch_scale = randf_range(0.9, 1.12)
				b.play()
				break
	next_creak -= delta
	if next_creak <= 0.0:
		next_creak = randf_range(15.0, 40.0)
		var c := AudioStreamPlayer3D.new()
		c.stream = creaks.pick_random()
		c.unit_size = 25.0
		c.volume_db = -10.0
		c.bus = "World"
		add_child(c)
		c.global_position = cam + Vector3(randf_range(-40, 40), randf_range(5, 25), randf_range(-40, 40))
		c.play()
		c.finished.connect(c.queue_free)


func footstep(grass: float, intensity: float) -> void:
	steps.stream = (grass_steps if grass > 0.45 else hard_steps).pick_random()
	# recorded CC0 footsteps (Kenney Impact Sounds): small pitch/level variation keeps them from repeating
	steps.pitch_scale = randf_range(0.93, 1.07)
	steps.volume_db = linear_to_db(clampf(0.6 + intensity * 0.4, 0.3, 1.0)) - (7.0 if grass > 0.45 else 6.0) + randf_range(-1.0, 1.0)
	steps.play()


func play(name: String) -> void:
	match name:
		"pickup":
			sfx.stream = load("res://assets/audio/pickup.wav")
			sfx.play()
		"radio":
			sfx.stream = load("res://assets/audio/radio.wav")
			sfx.play()


func start_generator(at: Vector3) -> void:
	var start := AudioStreamPlayer3D.new()
	start.stream = load("res://assets/audio/generator_start.wav")
	start.unit_size = 8.0
	add_child(start)
	start.global_position = at
	start.play()
	generator = AudioStreamPlayer3D.new()
	generator.stream = _loop(load("res://assets/audio/generator_loop.wav"))
	generator.unit_size = 6.0
	generator.max_distance = 70.0
	generator.bus = "World"
	add_child(generator)
	generator.global_position = at
	await get_tree().create_timer(1.2).timeout
	generator.play()
