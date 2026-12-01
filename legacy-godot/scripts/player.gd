class_name Player
extends CharacterBody3D
## First-person explorer: walk / sprint (stamina) / crouch / jump, head bob, flashlight, footsteps.

signal footstep(position: Vector3, intensity: float)

const RADIUS := 0.32
const STAND := 1.75
const CROUCH := 1.1
const GRAVITY := 22.0

var head: Node3D
var camera: Camera3D
var flashlight: SpotLight3D
var capsule: CapsuleShape3D
var shape_node: CollisionShape3D
var yaw := 0.0
var pitch := 0.0
var height := STAND
var stamina := 1.0
var bob := 0.0
var step_dist := 0.0
var distance := 0.0
var enabled := true
var camera_locked := false
var sprinting := false
var bounds := Rect2(-185, -70, 370, 218)
var last_safe := Vector3.ZERO


func _init() -> void:
	capsule = CapsuleShape3D.new()
	capsule.radius = RADIUS
	capsule.height = STAND
	shape_node = CollisionShape3D.new()
	shape_node.shape = capsule
	shape_node.position.y = STAND * 0.5
	add_child(shape_node)
	head = Node3D.new()
	head.position.y = STAND - 0.12
	add_child(head)
	camera = Camera3D.new()
	camera.near = 0.05
	camera.far = 3000.0
	camera.current = true
	head.add_child(camera)
	flashlight = SpotLight3D.new()
	flashlight.spot_range = 32.0
	flashlight.spot_angle = 26.0
	flashlight.spot_angle_attenuation = 0.9
	flashlight.light_energy = 0.0
	flashlight.light_color = Color(1.0, 0.94, 0.84)
	flashlight.shadow_enabled = true
	flashlight.light_volumetric_fog_energy = 0.8
	flashlight.position = Vector3(0.22, -0.18, -0.1)
	camera.add_child(flashlight)
	floor_snap_length = 0.4
	floor_max_angle = deg_to_rad(62.0)
	floor_constant_speed = true
	safe_margin = 0.02


func teleport(pos: Vector3, new_yaw: float, new_pitch: float = 0.0) -> void:
	global_position = pos
	velocity = Vector3.ZERO
	yaw = new_yaw
	pitch = new_pitch
	last_safe = pos
	reset_physics_interpolation()
	_apply_camera(0.0, 0.0)


func _input(event: InputEvent) -> void:
	if not enabled or Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		return
	if event is InputEventMouseMotion:
		var sens: float = 0.0022 * float(Settings.get_value("sensitivity"))
		var inv := -1.0 if Settings.get_value("invert_y") else 1.0
		yaw -= event.relative.x * sens
		pitch = clampf(pitch - event.relative.y * sens * inv, -1.5, 1.5)
	elif event.is_action_pressed("flashlight"):
		flashlight.light_energy = 0.0 if flashlight.light_energy > 0.0 else 5.0


func _physics_process(delta: float) -> void:
	var crouch := enabled and Input.is_action_pressed("crouch")
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back") if enabled else Vector2.ZERO
	var basis_y := Basis(Vector3.UP, yaw)
	var wish := (basis_y * Vector3(input.x, 0.0, input.y))
	if wish.length() > 1.0:
		wish = wish.normalized()
	var moving := wish.length() > 0.05
	var want_sprint := enabled and Input.is_action_pressed("sprint") and input.y < -0.3 and not crouch
	sprinting = want_sprint and stamina > 0.05
	stamina = clampf(stamina + (-delta / 7.0 if sprinting else delta / 4.0), 0.0, 1.0)
	var max_speed := 1.6 if crouch else (6.4 if sprinting else 3.3)

	# crouch: shrink the capsule
	var target_h := CROUCH if crouch else STAND
	height = move_toward(height, target_h, delta * 4.0)
	capsule.height = height
	shape_node.position.y = height * 0.5
	head.position.y = height - 0.12

	var accel := 30.0 if is_on_floor() else 4.0
	var hv := Vector3(velocity.x, 0.0, velocity.z)
	hv = hv.move_toward(wish * max_speed, accel * delta)
	velocity.x = hv.x
	velocity.z = hv.z
	if is_on_floor():
		if enabled and Input.is_action_just_pressed("jump") and not crouch:
			velocity.y = 5.6
	else:
		velocity.y -= GRAVITY * delta
	move_and_slide()

	# keep inside the district / recover from falls
	var p := global_position
	if not bounds.has_point(Vector2(p.x, p.z)):
		global_position = Vector3(clampf(p.x, bounds.position.x, bounds.end.x), p.y, clampf(p.z, bounds.position.y, bounds.end.y))
	if p.y < -12.0:
		teleport(last_safe, yaw)
	elif is_on_floor() and p.y > -0.5:
		last_safe = p

	var hs := Vector2(velocity.x, velocity.z).length()
	if is_on_floor() and hs > 0.4:
		bob += delta * hs * 2.1
		step_dist += hs * delta
		distance += hs * delta
		var stride := 1.6 if sprinting else (0.75 if crouch else 1.15)
		if step_dist > stride:
			step_dist = 0.0
			footstep.emit(global_position, hs / 6.4)
	else:
		bob = lerpf(bob, round(bob / PI) * PI, minf(1.0, delta * 6.0))


func _process(delta: float) -> void:
	var hs := Vector2(velocity.x, velocity.z).length()
	_apply_camera(delta, hs)


func _apply_camera(delta: float, speed: float) -> void:
	if camera_locked:
		return
	var k := minf(1.0, speed / 3.0)
	head.rotation = Vector3(0.0, yaw, 0.0)
	camera.rotation = Vector3(pitch, 0.0, cos(bob) * 0.004 * k)
	camera.position = Vector3(cos(bob) * 0.025 * k, sin(bob * 2.0) * 0.035 * k, 0.0)
	var fov: float = float(Settings.get_value("fov")) + (6.0 if sprinting else 0.0)
	camera.fov = lerpf(camera.fov, fov, minf(1.0, delta * 6.0)) if delta > 0.0 else fov
