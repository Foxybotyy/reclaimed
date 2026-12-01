// Streets & sidewalks reclaimed by nature: base PBR set blended with grass, dirt and moss
// from the baked overgrowth map, plus mirror-flat puddles (picked up by SSR).
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform sampler2D base_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D base_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D base_arm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dirt_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D overgrowth : filter_linear_mipmap;
uniform vec3 og_rect = vec3(-200.0, -150.0, 400.0);
uniform float tile = 3.0;
uniform float grass_amt = 1.0;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = wpos.xz / tile;
	// anti-tiling second lookup
	vec2 uv2 = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * uv * 0.71 + vec2(0.37, 0.71);
	float bl = smoothstep(0.3, 0.7, rc_vnoise(uv * 0.21 + 3.1));
	vec3 col = mix(texture(base_alb, uv).rgb, texture(base_alb, uv2).rgb, bl);
	vec3 arm = mix(texture(base_arm, uv).rgb, texture(base_arm, uv2).rgb, bl);
	vec3 nm = mix(texture(base_nrm, uv).rgb, texture(base_nrm, uv2).rgb, bl);
	vec3 ov = texture(overgrowth, (wpos.xz - og_rect.xy) / og_rect.z).rgb;
	float n = rc_fbm3(wpos.xz * 0.9);
	float n2 = rc_vnoise(wpos.xz * 3.1);
	float g = smoothstep(0.32, 0.62, ov.r * grass_amt + (n - 0.5) * 0.45 + (n2 - 0.5) * 0.12);
	vec3 grass = texture(grass_alb, wpos.xz * 0.5).rgb;
	vec3 dirt = texture(dirt_alb, wpos.xz / 1.3).rgb;
	vec3 moss = texture(moss_alb, wpos.xz / 3.0).rgb;
	vec3 over = mix(dirt, grass, smoothstep(0.3, 0.8, n2 * 0.6 + ov.r * 0.6));
	col = mix(col, moss, smoothstep(0.5, 0.9, ov.g * 0.8 + n * 0.3) * 0.55 * (1.0 - g));
	col = mix(col, over, g);
	col *= 1.0 - 0.25 * smoothstep(0.0, 0.5, g) * (1.0 - g);
	float puddle = smoothstep(0.35, 0.6, ov.b + (n - 0.5) * 0.3) * (1.0 - g);
	// damp darkening around puddles
	float damp = smoothstep(0.2, 0.5, ov.b + (n - 0.5) * 0.3) * (1.0 - g);
	col *= mix(1.0, 0.62, damp);
	col *= mix(1.0, 0.55, puddle);
	float rough = arm.g;
	rough = mix(rough, 0.95, g);
	rough = mix(rough, rough * 0.55, damp);
	rough = mix(rough, 0.02, puddle);
	nm = mix(nm, texture(grass_nrm, wpos.xz * 0.5).rgb, g);
	nm = mix(nm, vec3(0.5, 0.5, 1.0), clamp(puddle * 1.3, 0.0, 1.0));
	ALBEDO = col;
	ROUGHNESS = rough;
	METALLIC = 0.0;
	AO = mix(1.0, arm.r, 0.7) * mix(0.3, 1.0, rc_skyvis(wpos, vec3(0.0, 1.0, 0.0)));
	NORMAL_MAP = nm;
	NORMAL_MAP_DEPTH = 1.2;
}
