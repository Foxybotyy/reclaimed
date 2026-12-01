class_name SkyManager
extends Node3D
## Sky, sun and the whole post-processing / GI stack, configured per time-of-day preset.

const LOOK := {
	"golden": {"ev": 0.42, "fog": 0.0005, "fog_height": 0.008, "vol": 0.0016, "vol_albedo": Color(0.95, 0.9, 0.82), "aniso": 0.45, "aerial": 0.35,
		"sat": 1.0, "contrast": 1.08, "tint": Color(1.0, 0.9, 0.78), "interior": 0.5, "wind": 0.8, "glow": 0.8},
	"day": {"ev": 0.34, "fog": 0.0003, "fog_height": 0.005, "vol": 0.0010, "vol_albedo": Color(0.92, 0.95, 1.0), "aniso": 0.55, "aerial": 0.4,
		"sat": 1.05, "contrast": 1.05, "tint": Color(1.0, 0.97, 0.92), "interior": 0.45, "wind": 1.0, "glow": 0.5},
	"mist": {"ev": 0.4, "fog": 0.0018, "fog_height": 0.02, "vol": 0.009, "vol_albedo": Color(0.95, 0.95, 0.93), "aniso": 0.6, "aerial": 0.6,
		"sat": 0.98, "contrast": 1.04, "tint": Color(1.0, 0.95, 0.88), "interior": 0.55, "wind": 0.4, "glow": 0.6},
}

var env: Environment
var world_env: WorldEnvironment
var sun: DirectionalLight3D
var sky_data: Dictionary
var preset := ""
var sun_dir := Vector3.UP


func setup() -> void:
	sky_data = JSON.parse_string(FileAccess.get_file_as_string("res://level/sky.json"))
	env = Environment.new()
	world_env = WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)
	sun = DirectionalLight3D.new()
	sun.name = "Sun"
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 320.0
	sun.directional_shadow_split_1 = 0.04
	sun.directional_shadow_split_2 = 0.12
	sun.directional_shadow_split_3 = 0.35
	sun.directional_shadow_blend_splits = true
	sun.directional_shadow_fade_start = 0.85
	sun.light_angular_distance = 0.6
	sun.shadow_bias = 0.03
	sun.shadow_normal_bias = 1.2
	sun.shadow_blur = 1.2
	sun.light_volumetric_fog_energy = 0.7
	add_child(sun)
	apply_quality()
	Settings.changed.connect(_on_setting)


func _on_setting(key: String, value: Variant) -> void:
	if key == "time_of_day":
		apply_preset(value)
	elif key == "quality":
		apply_quality()


func apply_quality() -> void:
	var q: Dictionary = Settings.quality()
	env.ssr_enabled = q.ssr
	env.ssr_max_steps = 96
	env.ssr_fade_in = 0.12
	env.ssr_fade_out = 2.5
	env.ssr_depth_tolerance = 0.4
	env.ssao_enabled = q.ssao
	env.ssao_radius = 1.4
	env.ssao_intensity = 2.2
	env.ssao_power = 1.6
	env.ssao_detail = 0.6
	env.ssao_light_affect = 0.05
	env.ssil_enabled = q.ssil
	env.ssil_radius = 6.0
	env.ssil_intensity = 0.9
	env.sdfgi_enabled = q.sdfgi and not ("--nosdfgi" in OS.get_cmdline_user_args())
	env.sdfgi_use_occlusion = false
	env.sdfgi_normal_bias = 2.0
	env.sdfgi_probe_bias = 2.0
	env.sdfgi_read_sky_light = true
	env.sdfgi_bounce_feedback = 0.45
	env.sdfgi_cascades = 6
	env.sdfgi_min_cell_size = 0.35
	env.sdfgi_energy = 1.0
	env.sdfgi_y_scale = Environment.SDFGI_Y_SCALE_75_PERCENT
	env.volumetric_fog_enabled = q.volumetric
	RenderingServer.directional_shadow_atlas_set_size(int(q.shadow), true)
	var vp := get_viewport()
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if q.fsr else Viewport.SCALING_3D_MODE_BILINEAR
	vp.scaling_3d_scale = q.scale
	vp.use_taa = not q.fsr


func apply_preset(name: String) -> void:
	if not sky_data.has(name):
		name = "golden"
	preset = name
	var s: Dictionary = sky_data[name]
	var look: Dictionary = LOOK[name]
	# sky
	var sky := Sky.new()
	var pm := PanoramaSkyMaterial.new()
	pm.panorama = load(s.file)
	pm.filter = true
	sky.sky_material = pm
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_sky_contribution = 1.0
	# sun
	sun_dir = Vector3(s.sun[0], s.sun[1], s.sun[2]).normalized()
	var up := Vector3.UP if absf(sun_dir.y) < 0.98 else Vector3.FORWARD
	sun.global_transform = Transform3D(Basis.looking_at(-sun_dir, up), Vector3.ZERO)
	var tint_c: Color = look.tint
	var sc: Color = Color(s.sunColor[0], s.sunColor[1], s.sunColor[2]).lerp(Color.WHITE, 0.6) * tint_c
	sun.light_color = sc
	sun.light_energy = float(s.sunIntensity)
	# exposure / tonemapping
	var sky_avg: float = s.skyAvg
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = look.ev / sky_avg
	env.glow_enabled = true
	env.glow_intensity = look.glow
	env.glow_strength = 1.0
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 1.0 / env.tonemap_exposure
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	env.adjustment_enabled = true
	env.adjustment_contrast = look.contrast
	env.adjustment_saturation = look.sat
	# fog
	var sky_c := Color(s.sky[0], s.sky[1], s.sky[2])
	var hor := Color(s.horizon[0], s.horizon[1], s.horizon[2]).lerp(sky_c, 0.5)
	hor = hor.lerp(Color(hor.get_luminance(), hor.get_luminance(), hor.get_luminance()), 0.35)
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_light_color = hor
	env.fog_light_energy = 1.0
	env.fog_sun_scatter = 0.08
	env.fog_density = look.fog
	env.fog_aerial_perspective = look.aerial
	env.fog_sky_affect = 0.2
	env.fog_height = 6.0
	env.fog_height_density = look.fog_height
	env.volumetric_fog_density = look.vol
	env.volumetric_fog_albedo = look.vol_albedo
	env.volumetric_fog_anisotropy = look.aniso
	env.volumetric_fog_length = 200.0
	env.volumetric_fog_detail_spread = 2.0
	env.volumetric_fog_gi_inject = 0.5
	env.volumetric_fog_ambient_inject = 0.2
	env.volumetric_fog_sky_affect = 0.4
	env.volumetric_fog_temporal_reprojection_enabled = true
	# shader globals
	var sky_col := Color(s.sky[0], s.sky[1], s.sky[2])
	RenderingServer.global_shader_parameter_set("interior_light", Vector3(sky_col.r, sky_col.g, sky_col.b) * look.interior)
	var az := atan2(sun_dir.z, sun_dir.x) + 2.2
	RenderingServer.global_shader_parameter_set("wind", Vector4(cos(az) * look.wind, sin(az) * look.wind, look.wind, 0.0))
