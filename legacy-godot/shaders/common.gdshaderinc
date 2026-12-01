// Shared noise helpers.
float rc_hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float rc_vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(rc_hash12(i), rc_hash12(i + vec2(1.0, 0.0)), u.x), mix(rc_hash12(i + vec2(0.0, 1.0)), rc_hash12(i + vec2(1.0, 1.0)), u.x), u.y);
}

float rc_fbm3(vec2 p) {
	float s = 0.0;
	float a = 0.5;
	for (int i = 0; i < 3; i++) {
		s += a * rc_vnoise(p);
		p = p * 2.03 + 1.7;
		a *= 0.5;
	}
	return s / 0.875;
}

float rc_fbm4(vec2 p) {
	float s = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		s += a * rc_vnoise(p);
		p = p * 2.03 + 1.7;
		a *= 0.5;
	}
	return s / 0.9375;
}

// Baked sky visibility of the street canyons (R: ground, G: 15 m, B: 40 m above ground).
global uniform sampler2D skyvis;
global uniform vec3 world_rect;

float rc_skyvis(vec3 wp, vec3 wn) {
	vec2 p = wp.xz + wn.xz * 2.5;
	vec3 v = texture(skyvis, (p - world_rect.xy) / world_rect.z).rgb;
	float y = wp.y;
	float vis = y < 15.0 ? mix(v.r, v.g, clamp(y / 15.0, 0.0, 1.0)) : (y < 40.0 ? mix(v.g, v.b, (y - 15.0) / 25.0) : mix(v.b, 1.0, clamp((y - 40.0) / 40.0, 0.0, 1.0)));
	return vis * mix(0.55, 1.0, clamp(wn.y * 0.5 + 0.5, 0.0, 1.0));
}
