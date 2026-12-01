class_name GameUI
extends CanvasLayer
## Loading screen, main / pause menu with settings, HUD (compass, objective, prompts), ending.

signal play_pressed
signal quit_pressed
signal continue_pressed

const INK := Color(0.95, 0.94, 0.9)
const DIM := Color(0.95, 0.94, 0.9, 0.62)
const ACCENT := Color(0.85, 0.71, 0.42)

var title_font: Font
var body_font: Font
var loading: Control
var load_bar: ProgressBar
var load_label: Label
var menu: Control
var play_button: Button
var hud: Control
var objective: Label
var prompt: Label
var toast: Label
var toast_time := 0.0
var stamina: ProgressBar
var fps: Label
var compass: Compass
var ending: Control
var end_text: Label
var end_stats: Label
var fade: ColorRect


class Compass extends Control:
	var heading := 0.0
	var markers: Array = []
	var font: Font

	func _draw() -> void:
		var w := size.x
		var fov := 160.0
		var names := {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}
		for d in range(0, 360, 15):
			var dx := fposmod(d - heading + 180.0, 360.0) - 180.0
			var x := dx / fov * w + w * 0.5
			if x < 0 or x > w:
				continue
			var a := 1.0 - absf(dx) / (fov * 0.5)
			if names.has(d):
				draw_string(font, Vector2(x - 12, 20), names[d], HORIZONTAL_ALIGNMENT_CENTER, 24, 15, Color(1, 1, 1, 0.85 * a))
			else:
				draw_line(Vector2(x, 9), Vector2(x, 15), Color(1, 1, 1, 0.35 * a), 1.0)
		draw_line(Vector2(w * 0.5, 22), Vector2(w * 0.5, 28), Color(1, 1, 1, 0.7), 1.0)
		for m in markers:
			var dx2 := fposmod(float(m.deg) - heading + 180.0, 360.0) - 180.0
			var x2 := dx2 / fov * w + w * 0.5
			if x2 < 0 or x2 > w:
				continue
			var c := Color(0.85, 0.71, 0.42)
			draw_colored_polygon(PackedVector2Array([Vector2(x2 - 6, 0), Vector2(x2 + 6, 0), Vector2(x2, 9)]), c)
			draw_string(font, Vector2(x2 - 30, 38), m.label, HORIZONTAL_ALIGNMENT_CENTER, 60, 12, c)


func _ready() -> void:
	layer = 10
	title_font = load("res://assets/fonts/Rajdhani-SemiBold.ttf")
	body_font = load("res://assets/fonts/Inter.ttf")
	var theme := Theme.new()
	theme.default_font = body_font
	theme.default_font_size = 15
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = theme
	add_child(root)
	_build_hud(root)
	_build_menu(root)
	_build_ending(root)
	_build_loading(root)
	fade = ColorRect.new()
	fade.color = Color(0, 0, 0, 0)
	fade.set_anchors_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(fade)


func _label(text: String, font: Font, size: int, color: Color = INK) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	l.add_theme_constant_override("shadow_offset_y", 2)
	return l


func _build_loading(root: Control) -> void:
	loading = ColorRect.new()
	(loading as ColorRect).color = Color(0.03, 0.035, 0.03)
	loading.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(loading)
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.custom_minimum_size = Vector2(640, 260)
	box.position = -box.custom_minimum_size * 0.5
	loading.add_child(box)
	var t := _label("R E C L A I M E D", title_font, 86)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(t)
	var s := _label("the city belongs to the forest now", body_font, 15, DIM)
	s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(s)
	var spacer := Control.new()
	spacer.custom_minimum_size.y = 36
	box.add_child(spacer)
	load_bar = ProgressBar.new()
	load_bar.show_percentage = false
	load_bar.custom_minimum_size = Vector2(420, 3)
	load_bar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(1, 1, 1, 0.12)
	var fg := StyleBoxFlat.new()
	fg.bg_color = ACCENT
	load_bar.add_theme_stylebox_override("background", bg)
	load_bar.add_theme_stylebox_override("fill", fg)
	box.add_child(load_bar)
	load_label = _label("Loading", body_font, 12, DIM)
	load_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(load_label)


func set_loading(fraction: float, text: String) -> void:
	load_bar.value = fraction * 100.0
	load_label.text = text.to_upper()


func hide_loading() -> void:
	var tw := create_tween()
	tw.tween_property(loading, "modulate:a", 0.0, 1.2)
	tw.tween_callback(loading.hide)


func _option(parent: Control, label: String, items: Array, current: String, key: String) -> void:
	var row := VBoxContainer.new()
	row.add_child(_label(label, body_font, 12, DIM))
	var ob := OptionButton.new()
	for i in items.size():
		ob.add_item(items[i][1])
		ob.set_item_metadata(i, items[i][0])
		if items[i][0] == current:
			ob.select(i)
	ob.item_selected.connect(func(i): Settings.set_value(key, ob.get_item_metadata(i)))
	ob.focus_mode = Control.FOCUS_NONE
	row.add_child(ob)
	parent.add_child(row)


func _slider(parent: Control, label: String, key: String, lo: float, hi: float, step: float) -> void:
	var row := VBoxContainer.new()
	var l := _label("%s  %.2f" % [label, float(Settings.get_value(key))], body_font, 12, DIM)
	row.add_child(l)
	var s := HSlider.new()
	s.min_value = lo
	s.max_value = hi
	s.step = step
	s.value = float(Settings.get_value(key))
	s.custom_minimum_size.x = 220
	s.focus_mode = Control.FOCUS_NONE
	s.value_changed.connect(func(v):
		Settings.set_value(key, v)
		l.text = "%s  %.2f" % [label, v]
	)
	row.add_child(s)
	parent.add_child(row)


func _check(parent: Control, label: String, key: String) -> void:
	var c := CheckBox.new()
	c.text = label
	c.button_pressed = bool(Settings.get_value(key))
	c.focus_mode = Control.FOCUS_NONE
	c.toggled.connect(func(on): Settings.set_value(key, on))
	parent.add_child(c)


func _build_menu(root: Control) -> void:
	menu = Control.new()
	menu.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(menu)
	var shade := TextureRect.new()
	var grad := Gradient.new()
	grad.set_color(0, Color(0.02, 0.025, 0.02, 0.88))
	grad.set_color(1, Color(0.02, 0.025, 0.02, 0.0))
	var gt := GradientTexture2D.new()
	gt.gradient = grad
	gt.fill_to = Vector2(1, 0)
	shade.texture = gt
	shade.stretch_mode = TextureRect.STRETCH_SCALE
	shade.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	shade.custom_minimum_size.x = 900
	shade.size.x = 900
	menu.add_child(shade)
	var box := VBoxContainer.new()
	box.position = Vector2(110, 140)
	box.add_theme_constant_override("separation", 14)
	menu.add_child(box)
	box.add_child(_label("R E C L A I M E D", title_font, 78))
	var story := _label("Twelve years after the evacuation, the radios still hiss.\nFind fuel for the old relay generator on the canal bridge and send a signal.", body_font, 16, DIM)
	box.add_child(story)
	play_button = Button.new()
	play_button.text = "ENTER THE CITY"
	play_button.add_theme_font_override("font", title_font)
	play_button.add_theme_font_size_override("font_size", 20)
	play_button.custom_minimum_size = Vector2(260, 52)
	play_button.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	var sb := StyleBoxFlat.new()
	sb.bg_color = INK
	var sbh := StyleBoxFlat.new()
	sbh.bg_color = ACCENT
	play_button.add_theme_stylebox_override("normal", sb)
	play_button.add_theme_stylebox_override("hover", sbh)
	play_button.add_theme_stylebox_override("pressed", sbh)
	play_button.add_theme_color_override("font_color", Color(0.07, 0.08, 0.06))
	play_button.add_theme_color_override("font_hover_color", Color(0.07, 0.08, 0.06))
	play_button.focus_mode = Control.FOCUS_NONE
	play_button.pressed.connect(func(): play_pressed.emit())
	box.add_child(play_button)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 36)
	grid.add_theme_constant_override("v_separation", 12)
	box.add_child(grid)
	_option(grid, "TIME OF DAY", [["golden", "Golden hour"], ["day", "Bright afternoon"], ["mist", "Misty morning"]], Settings.get_value("time_of_day"), "time_of_day")
	_option(grid, "GRAPHICS", [["low", "Low"], ["medium", "Medium"], ["high", "High"], ["ultra", "Ultra"]], Settings.get_value("quality"), "quality")
	_slider(grid, "FIELD OF VIEW", "fov", 55, 100, 1)
	_slider(grid, "MOUSE SENSITIVITY", "sensitivity", 0.2, 3.0, 0.05)
	_slider(grid, "VOLUME", "volume", 0.0, 1.0, 0.05)
	var checks := VBoxContainer.new()
	_check(checks, "Invert mouse Y", "invert_y")
	_check(checks, "Fullscreen", "fullscreen")
	grid.add_child(checks)
	box.add_child(_label("WASD move    SHIFT sprint    SPACE jump    C crouch    E interact    F flashlight    P photo mode    ESC pause", body_font, 12, DIM))
	var quit := Button.new()
	quit.text = "Quit to desktop"
	quit.flat = true
	quit.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	quit.focus_mode = Control.FOCUS_NONE
	quit.pressed.connect(func(): quit_pressed.emit())
	box.add_child(quit)
	box.add_child(_label("Made with Godot Engine. Scanned models, textures and skies by Poly Haven (CC0).", body_font, 11, Color(1, 1, 1, 0.3)))


func show_menu(paused: bool) -> void:
	menu.show()
	hud.hide()
	play_button.text = "RESUME" if paused else "ENTER THE CITY"


func hide_menu() -> void:
	menu.hide()
	hud.show()


func _build_hud(root: Control) -> void:
	hud = Control.new()
	hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud.hide()
	root.add_child(hud)
	var ob := VBoxContainer.new()
	ob.position = Vector2(36, 30)
	ob.add_child(_label("O B J E C T I V E", body_font, 11, ACCENT))
	objective = _label("", title_font, 22)
	ob.add_child(objective)
	hud.add_child(ob)
	compass = Compass.new()
	compass.font = title_font
	compass.set_anchors_preset(Control.PRESET_CENTER_TOP)
	compass.custom_minimum_size = Vector2(560, 44)
	compass.size = Vector2(560, 44)
	compass.position = Vector2(-280, 22)
	compass.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud.add_child(compass)
	var cross := ColorRect.new()
	cross.color = Color(1, 1, 1, 0.75)
	cross.size = Vector2(4, 4)
	cross.set_anchors_preset(Control.PRESET_CENTER)
	cross.position = Vector2(-2, -2)
	hud.add_child(cross)
	prompt = _label("", title_font, 20)
	prompt.set_anchors_preset(Control.PRESET_CENTER)
	prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt.size = Vector2(600, 40)
	prompt.position = Vector2(-300, 90)
	hud.add_child(prompt)
	toast = _label("", title_font, 24)
	toast.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast.size = Vector2(900, 40)
	toast.position = Vector2(-450, -170)
	hud.add_child(toast)
	stamina = ProgressBar.new()
	stamina.show_percentage = false
	stamina.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	stamina.size = Vector2(170, 3)
	stamina.position = Vector2(-85, -48)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(1, 1, 1, 0.15)
	var fg := StyleBoxFlat.new()
	fg.bg_color = Color(1, 1, 1, 0.75)
	stamina.add_theme_stylebox_override("background", bg)
	stamina.add_theme_stylebox_override("fill", fg)
	hud.add_child(stamina)
	fps = _label("", body_font, 11, Color(1, 1, 1, 0.35))
	fps.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	fps.position = Vector2(-90, -26)
	hud.add_child(fps)
	# the HUD is display-only: never let it eat mouse input (the captured cursor sits on the crosshair)
	for c in hud.find_children("*", "Control", true, false):
		(c as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE


func set_objective(t: String) -> void:
	objective.text = t


func set_prompt(t: String) -> void:
	prompt.text = t


func show_toast(t: String, secs: float = 3.5) -> void:
	toast.text = t
	toast.modulate.a = 1.0
	toast_time = secs


func update_hud(delta: float, yaw: float, cam: Vector3, targets: Array, stam: float, sprinting: bool) -> void:
	compass.heading = fposmod(-rad_to_deg(yaw), 360.0)
	var markers := []
	for t in targets:
		var dx: float = t.pos.x - cam.x
		var dz: float = t.pos.z - cam.z
		markers.append({"deg": fposmod(rad_to_deg(atan2(dx, -dz)), 360.0), "label": "%s %dm" % [t.label, int(sqrt(dx * dx + dz * dz))]})
	compass.markers = markers
	compass.queue_redraw()
	stamina.value = stam * 100.0
	stamina.modulate.a = lerpf(stamina.modulate.a, 1.0 if (stam < 0.99 or sprinting) else 0.0, minf(1.0, delta * 4.0))
	if toast_time > 0.0:
		toast_time -= delta
		if toast_time < 0.6:
			toast.modulate.a = maxf(0.0, toast_time / 0.6)
	fps.text = "%d fps" % Engine.get_frames_per_second()


func _build_ending(root: Control) -> void:
	ending = ColorRect.new()
	(ending as ColorRect).color = Color(0.02, 0.025, 0.02, 0.55)
	ending.set_anchors_preset(Control.PRESET_FULL_RECT)
	ending.hide()
	root.add_child(ending)
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.custom_minimum_size = Vector2(900, 300)
	box.position = Vector2(-450, -150)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 16)
	ending.add_child(box)
	var t := _label("S I G N A L   S E N T", title_font, 64)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(t)
	end_text = _label("", body_font, 17, DIM)
	end_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(end_text)
	end_stats = _label("", body_font, 13, DIM)
	end_stats.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(end_stats)
	var b := Button.new()
	b.text = "KEEP EXPLORING"
	b.add_theme_font_override("font", title_font)
	b.add_theme_font_size_override("font_size", 20)
	b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	b.custom_minimum_size = Vector2(260, 50)
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(func():
		ending.hide()
		hud.show()
		continue_pressed.emit()
	)
	box.add_child(b)


func show_ending(text: String, stats: String) -> void:
	end_text.text = text
	end_stats.text = stats
	hud.hide()
	ending.modulate.a = 0.0
	ending.show()
	create_tween().tween_property(ending, "modulate:a", 1.0, 2.0)


func fade_to(alpha: float, secs: float) -> void:
	create_tween().tween_property(fade, "color:a", alpha, secs)
