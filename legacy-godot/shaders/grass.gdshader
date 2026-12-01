// Grass blade clumps (MultiMesh). UV.y runs 0 (root) -> 1 (tip); COLOR = gradient * instance tint.
shader_type spatial;
render_mode cull_disabled;
#include "res://shaders/common.gdshaderinc"

global uniform vec4 wind;
uniform float bend = 0.16;
uniform float flutter = 0.012;
uniform float translucency = 0.4;

varying vec3 wpos;

void vertex() {
	vec3 origin = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float t = UV.y;
	float phase = dot(origin.xz, vec2(0.21, 0.17));
	float gust = sin(TIME * 1.1 + phase) * 0.55 + sin(TIME * 2.7 + phase * 1.9) * 0.3 + 0.35;
	vec3 disp = vec3(wind.x, 0.0, wind.y) * gust * bend * t * t;
	disp += vec3(sin(TIME * 6.0 + dot(wp, vec3(2.1, 1.7, 2.9))), 0.0, cos(TIME * 5.3 + dot(wp, vec3(1.9, 2.3, 1.3)))) * flutter * t;
	VERTEX += inverse(mat3(MODEL_MATRIX)) * disp;
	// soften blade lighting: bias normals upwards like a grass canopy
	NORMAL = normalize(mix(NORMAL, inverse(mat3(MODEL_MATRIX)) * vec3(0.0, 1.0, 0.0), 0.45));
	wpos = wp;
}

void fragment() {
	float n = rc_vnoise(wpos.xz * 0.35);
	ALBEDO = COLOR.rgb * mix(0.8, 1.15, n) * vec3(0.64, 0.7, 0.52);
	ROUGHNESS = 0.82;
	SPECULAR = 0.3;
	AO = mix(0.45, 1.0, UV.y) * mix(0.35, 1.0, rc_skyvis(wpos, vec3(0.0, 1.0, 0.0)));
	AO_LIGHT_AFFECT = 0.35;
	BACKLIGHT = ALBEDO * translucency * vec3(0.9, 1.0, 0.6);
}
