// Murky canal water: opaque so it receives screen-space reflections; two scrolling normal layers,
// algae-tinted near the walls and slow drifting scum patches.
shader_type spatial;
render_mode cull_back;
#include "res://shaders/common.gdshaderinc"

uniform sampler2D wave_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform vec3 water_color : source_color = vec3(0.028, 0.04, 0.03);
uniform vec3 algae_color : source_color = vec3(0.09, 0.12, 0.05);
uniform float edge_z0 = -59.4;
uniform float edge_z1 = -40.6;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz;
	vec2 n1 = texture(wave_nrm, p * 0.07 + TIME * vec2(0.012, 0.004)).xy * 2.0 - 1.0;
	vec2 n2 = texture(wave_nrm, p * 0.16 - TIME * vec2(0.006, 0.013)).xy * 2.0 - 1.0;
	vec2 nxy = (n1 + n2) * 0.5;
	float edge = 1.0 - smoothstep(0.0, 2.5, min(wpos.z - edge_z0, edge_z1 - wpos.z));
	float scum = smoothstep(0.62, 0.75, rc_fbm3(p * 0.18 + vec2(TIME * 0.01, 0.0))) * 0.8 + edge * 0.6;
	scum = clamp(scum, 0.0, 1.0);
	NORMAL_MAP = vec3(nxy * 0.5 * (1.0 - scum * 0.7) + 0.5, 1.0);
	NORMAL_MAP_DEPTH = 0.5;
	ALBEDO = mix(water_color, algae_color, scum);
	ROUGHNESS = mix(0.025, 0.55, scum);
	METALLIC = 0.0;
	SPECULAR = 0.5;
	AO = mix(0.35, 1.0, rc_skyvis(wpos, vec3(0.0, 1.0, 0.0)));
}
