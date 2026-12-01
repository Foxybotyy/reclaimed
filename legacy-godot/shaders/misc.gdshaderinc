// Small special-purpose materials selected by flag: MARKING, CAGE, LITTER, UNLIT
#include "res://shaders/common.gdshaderinc"

uniform sampler2D tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 base_color : source_color = vec3(1.0);

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
#ifdef LITTER
	float cell = INSTANCE_CUSTOM.r;
	UV = (UV + vec2(mod(cell, 4.0), floor(cell / 4.0))) / 4.0;
#endif
}

void fragment() {
#ifdef MARKING
	float a = texture(tex, wpos.xz * 0.25).a;
	float wear = rc_fbm3(wpos.xz * 0.6);
	ALBEDO = COLOR.rgb * mix(0.55, 0.9, wear);
	ALPHA = a * smoothstep(0.25, 0.55, wear + 0.25);
	ALPHA_SCISSOR_THRESHOLD = 0.35;
	ROUGHNESS = 0.75;
#endif
#ifdef CAGE
	vec4 c = texture(tex, UV);
	ALBEDO = c.rgb;
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ROUGHNESS = 0.65;
	METALLIC = 0.4;
#endif
#ifdef LITTER
	vec4 c = texture(tex, UV);
	ALBEDO = c.rgb * COLOR.rgb;
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ROUGHNESS = 0.9;
	BACKLIGHT = ALBEDO * 0.25;
#endif
#ifdef UNLIT
	ALBEDO = base_color;
#endif
}
