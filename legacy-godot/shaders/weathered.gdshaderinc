// Weathered architecture: PBR texture set in world-metre UVs + rain streaks, grime,
// moss on top faces and wall bases, and a wet band near water.
// Variant flags (set by MaterialFactory): NO_TEX, ANTITILE, VCOLOR, WEATHER, ATLAS_FLIP, SKYLINE, CARPAINT
#include "res://shaders/common.gdshaderinc"

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arm_tex : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D moss_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 base_color : source_color = vec3(1.0);
uniform float tile = 2.0;
uniform float rough_mul = 1.0;
uniform float metal_mul = 0.0;
uniform float plain_rough = 0.8;
uniform float normal_depth = 1.0;
uniform float ao_strength = 0.8;
uniform float moss = 0.5;
uniform float grime = 0.7;
uniform float moss_height = 1.2;
uniform float ground_y = 0.0;
uniform float wet_level = -1000.0;
uniform float rust = 0.5;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 col = base_color;
	float rough = plain_rough;
	float metal = metal_mul;
	float ao = 1.0;
	vec3 nmap = vec3(0.5, 0.5, 1.0);
#ifdef ATLAS_FLIP
	vec2 uv = vec2(UV.x, 1.0 - UV.y);
#else
	vec2 uv = vec2(UV.x, -UV.y) / tile;
#endif
#ifndef NO_TEX
	vec4 a = texture(albedo_tex, uv);
	vec3 arm = texture(arm_tex, uv).rgb;
	vec3 n1 = texture(normal_tex, uv).rgb;
#ifdef ANTITILE
	vec2 uv2 = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * uv * 0.71 + vec2(0.37, 0.71);
	float bl = smoothstep(0.3, 0.7, rc_vnoise(uv * 0.21 + 3.1));
	a = mix(a, texture(albedo_tex, uv2), bl);
	arm = mix(arm, texture(arm_tex, uv2).rgb, bl);
	n1 = mix(n1, texture(normal_tex, uv2).rgb, bl);
#endif
#ifdef CARPAINT
	// paint (instance colour) over a rust texture, revealed by noise and near the ground
	float rn = rc_fbm4(wpos.xz * 3.1 + wpos.y * 4.3 + 13.0) * 0.75 + rc_vnoise(wpos.xz * 17.0 + wpos.y * 23.0) * 0.25;
	float low = 1.0 - smoothstep(0.25, 1.0, wpos.y - ground_y);
	float th = 0.7 - rust * 0.3 - low * 0.25;
	float rm = smoothstep(th, th + 0.08, rn);
	vec3 paint = COLOR.rgb * (0.78 + 0.32 * rc_vnoise(wpos.xz * 0.9 + wpos.y));
	paint = mix(paint, paint * 0.75 + vec3(0.06, 0.055, 0.05), smoothstep(0.6, 1.0, wnrm.y) * 0.6);
	col = mix(paint, a.rgb, rm);
	rough = mix(0.68 + 0.22 * rc_vnoise(wpos.xz * 3.0), arm.g, rm);
	metal = 0.0;
	nmap = mix(vec3(0.5, 0.5, 1.0), n1, 0.12 + 0.88 * rm);
	ao = mix(1.0, arm.r, ao_strength);
#else
	col *= a.rgb;
	rough = arm.g * rough_mul;
	metal = arm.b * metal_mul;
	ao = mix(1.0, arm.r, ao_strength);
	nmap = n1;
#endif
#endif
#if defined(VCOLOR) && !defined(CARPAINT)
	col *= COLOR.rgb;
#endif
#ifdef WEATHER
	vec3 an = abs(wnrm);
	float horiz = 1.0 - an.y;
	float along = dot(wpos.xz, vec2(0.7071, 0.7071));
	vec2 sp = vec2(along * 1.9, wpos.y * 0.07);
	float streak = rc_vnoise(vec2(sp.x * 2.3, sp.y)) * rc_vnoise(vec2(sp.x * 5.1 + 3.7, sp.y * 1.6 + 1.3));
	float gr = clamp(smoothstep(0.12, 0.5, streak) * horiz * grime, 0.0, 1.0);
	float patchn = rc_fbm3(wpos.xz * 0.045 + wpos.y * 0.03 + 7.3);
	float base = 1.0 - smoothstep(0.0, 2.4, wpos.y - ground_y);
	col *= (1.0 - gr * 0.5) * (1.0 - base * 0.4 * grime) * mix(0.8, 1.15, patchn);
	float up = smoothstep(0.55, 0.95, wnrm.y);
	float lowm = 1.0 - smoothstep(0.0, moss_height, wpos.y - ground_y);
	float mn = rc_fbm4(wpos.xz * 0.33 + wpos.y * 0.23);
	float mmask = clamp(max(up * 0.95, lowm * 0.85 + gr * 0.25) * moss, 0.0, 1.0);
	float mo = smoothstep(1.0 - mmask, 1.0 - mmask + 0.18, mn) * smoothstep(0.12, 0.3, mmask);
	vec2 tuv = an.y > 0.6 ? wpos.xz : (an.x > an.z ? wpos.zy : wpos.xy);
	col = mix(col, texture(moss_tex, tuv * 0.42).rgb, mo);
	nmap = mix(nmap, texture(moss_nrm, tuv * 0.42).rgb, mo);
	rough = mix(rough, 0.95, mo);
	rough = clamp(rough + gr * 0.08, 0.04, 1.0);
	ao *= mix(1.0, 0.8, mo);
	float wet = 1.0 - smoothstep(wet_level, wet_level + 0.9, wpos.y);
	col *= 1.0 - wet * 0.45;
	col = mix(col, col * vec3(0.75, 0.95, 0.7), wet * smoothstep(0.3, 0.7, mn));
	rough = mix(rough, 0.18, wet * 0.8);
#endif
	ALBEDO = col;
	ROUGHNESS = clamp(rough, 0.04, 1.0);
	METALLIC = metal;
	AO = ao * mix(0.28, 1.0, rc_skyvis(wpos, wnrm));
	AO_LIGHT_AFFECT = 0.15;
	NORMAL_MAP = nmap;
	NORMAL_MAP_DEPTH = normal_depth;
}
