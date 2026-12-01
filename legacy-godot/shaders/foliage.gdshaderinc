// Foliage: alpha-tested scanned leaves with wind sway, leaf flutter and shadowed back-light
// translucency (Godot BACKLIGHT respects shadows). Flags: HANG (vines hang from y=0 down),
// VINE_UV (tile vine texture along the strand), USE_ALPHA (alpha scissor)
#include "res://shaders/common.gdshaderinc"

global uniform vec4 wind;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D rough_tex : hint_default_white, filter_linear_mipmap_anisotropic;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform vec3 tint : source_color = vec3(1.0);
uniform bool has_normal = false;
uniform bool has_rough = false;
uniform vec4 rough_mask = vec4(0.0, 1.0, 0.0, 0.0);
uniform float bend = 0.06;
uniform float flutter = 0.01;
uniform float height = 1.0;
uniform float translucency = 0.6;
uniform float alpha_cut = 0.5;
uniform float rough_base = 0.85;

varying vec3 wpos;
varying float vfade;

void vertex() {
	vec3 origin = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
#ifdef HANG
	float h01 = clamp(-VERTEX.y, 0.0, 1.0);
#else
	float h01 = clamp(VERTEX.y / height, 0.0, 1.0);
#endif
	float phase = dot(origin.xz, vec2(0.13, 0.17));
	float gust = sin(TIME * 0.9 + phase) * 0.6 + sin(TIME * 2.3 + phase * 1.7) * 0.3 + 0.35;
	float ws = length(wind.xy);
	vec3 disp = vec3(wind.x, 0.0, wind.y) * gust * bend * h01 * h01;
	disp += vec3(sin(TIME * 7.0 + dot(wp, vec3(3.1, 2.7, 1.9))), sin(TIME * 6.3 + dot(wp, vec3(1.3, 3.7, 2.1))) * 0.5, cos(TIME * 7.7 + dot(wp, vec3(2.3, 1.7, 3.3)))) * flutter * h01 * (0.3 + ws);
	VERTEX += inverse(mat3(MODEL_MATRIX)) * disp;
#ifdef VINE_UV
	float sy = length(MODEL_MATRIX[1].xyz);
	float sx = length(MODEL_MATRIX[0].xyz);
	UV.y = UV.y * sy / (sx * 4.0) + fract(origin.x * 0.37);
#endif
	wpos = wp;
}

void fragment() {
	vec4 a = texture(albedo_tex, UV) * albedo_color;
	ALBEDO = a.rgb * tint * COLOR.rgb * mix(0.85, 1.15, rc_vnoise(wpos.xz * 0.15));
#ifdef USE_ALPHA
	ALPHA = a.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_cut;
#endif
	ROUGHNESS = has_rough ? dot(texture(rough_tex, UV), rough_mask) : rough_base;
	if (has_normal) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
	}
	SPECULAR = 0.35;
	AO = mix(0.35, 1.0, rc_skyvis(wpos, vec3(0.0, 1.0, 0.0)));
	AO_LIGHT_AFFECT = 0.0;
	BACKLIGHT = ALBEDO * translucency * vec3(0.95, 1.0, 0.7);
}
