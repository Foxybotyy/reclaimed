extends Node
## Persistent player settings (autoload "Settings").

signal changed(key: String, value: Variant)

const PATH := "user://settings.cfg"

const QUALITY := {
	"low": {"scale": 0.67, "fsr": true, "sdfgi": false, "ssil": false, "ssr": false, "ssao": true, "volumetric": false, "shadow": 2048, "grass_near": 28.0, "grass_far": 60.0, "plants": 60.0},
	"medium": {"scale": 0.77, "fsr": true, "sdfgi": false, "ssil": false, "ssr": true, "ssao": true, "volumetric": true, "shadow": 4096, "grass_near": 38.0, "grass_far": 85.0, "plants": 85.0},
	"high": {"scale": 1.0, "fsr": false, "sdfgi": false, "ssil": true, "ssr": true, "ssao": true, "volumetric": true, "shadow": 8192, "grass_near": 50.0, "grass_far": 110.0, "plants": 110.0},
	"ultra": {"scale": 1.0, "fsr": false, "sdfgi": false, "ssil": true, "ssr": true, "ssao": true, "volumetric": true, "shadow": 8192, "grass_near": 70.0, "grass_far": 150.0, "plants": 150.0},
}

var values := {
	"quality": "high",
	"time_of_day": "golden",
	"fov": 72.0,
	"sensitivity": 1.0,
	"invert_y": false,
	"volume": 0.8,
	"fullscreen": true,
}
var overrides := {}  # command-line values: used for this run only, never saved


func _ready() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) == OK:
		for k in values.keys():
			values[k] = cfg.get_value("settings", k, values[k])
	# command line overrides (useful for screenshots / testing): --tod=day --quality=ultra
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--tod="):
			overrides.time_of_day = arg.substr(6)
		elif arg.begins_with("--quality="):
			overrides.quality = arg.substr(10)


func get_value(key: String) -> Variant:
	return overrides.get(key, values.get(key))


func set_value(key: String, v: Variant) -> void:
	if values.get(key) == v:
		return
	values[key] = v
	overrides.erase(key)
	var cfg := ConfigFile.new()
	for k in values.keys():
		cfg.set_value("settings", k, values[k])
	cfg.save(PATH)
	changed.emit(key, v)


func quality() -> Dictionary:
	return QUALITY.get(get_value("quality"), QUALITY.high)
