// Window glass with interior mapping: every pane shows a fake room (walls, floor, ceiling,
// furniture silhouettes, curtains) with parallax. Reflections come from SSR / sky.
// UV = position inside the pane (metres), UV2 = pane size, COLOR = (seed, depth/10, side/3, sill/3).
shader_type spatial;
render_mode cull_back;
#include "res://shaders/common.gdshaderinc"

global uniform vec3 interior_light;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

vec3 room_color(float seed, float k) {
	float s = fract(seed * 7.13 + k * 0.31);
	return s < 0.25 ? vec3(0.55, 0.50, 0.42) : s < 0.5 ? vec3(0.42, 0.45, 0.40) : s < 0.75 ? vec3(0.50, 0.42, 0.36) : vec3(0.35, 0.38, 0.40);
}

void fragment() {
	vec3 V = normalize(wpos - CAMERA_POSITION_WORLD);
	vec3 N = normalize(wnrm);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), N));
	vec3 r = vec3(dot(V, T), V.y, dot(V, N));
	r.z = min(r.z, -0.05);
	float seed = COLOR.r;
	float depth = max(COLOR.g * 10.0, 1.0);
	float sx = COLOR.b * 3.0;
	float sill = COLOR.a * 3.0;
	float ww = max(UV2.x, 0.1);
	float wh = max(UV2.y, 0.1);
	vec3 p = vec3(UV.x, UV.y, 0.0);
	float xmin = -sx, xmax = ww + sx, ymin = -sill, ymax = wh + max(0.35, 2.75 - sill - wh);
	float tx = r.x > 0.0 ? (xmax - p.x) / r.x : (xmin - p.x) / min(r.x, -1e-4);
	float ty = r.y > 0.0 ? (ymax - p.y) / r.y : (ymin - p.y) / min(r.y, -1e-4);
	float tz = -depth / r.z;
	float t = min(tx, min(ty, tz));
	vec3 h = p + r * t;
	vec3 wall_c = room_color(seed, 1.0);
	vec3 col;
	if (t == tz) {
		col = wall_c * 0.9;
		float fx = fract(seed * 13.7);
		if (h.x > xmin + fx * (xmax - xmin) * 0.6 && h.x < xmin + fx * (xmax - xmin) * 0.6 + 1.2 && h.y < ymin + 1.0 + fract(seed * 5.3) * 0.9) col = vec3(0.16, 0.12, 0.09);
		if (fract(seed * 3.1) > 0.6 && abs(h.x - (xmin + xmax) * 0.5 + 0.6) < 0.45 && h.y < ymin + 2.05) col = vec3(0.08, 0.07, 0.06);
	} else if (t == tx) {
		col = wall_c * 0.72;
		if (h.y < ymin + 0.9 && h.z < -depth * 0.35 && fract(seed * 9.1) > 0.5) col = vec3(0.2, 0.17, 0.13);
	} else if (r.y < 0.0) {
		col = mix(vec3(0.22, 0.17, 0.12), vec3(0.32, 0.30, 0.27), step(0.5, fract(seed * 4.7)));
		col *= 0.75 + 0.25 * rc_vnoise(h.xz * 3.0 + seed * 10.0);
	} else {
		col = vec3(0.5, 0.48, 0.45);
	}
	col *= exp(-t * 0.22) * (0.7 + 0.5 * fract(seed * 17.3));
	float cs = fract(seed * 23.17);
	if (cs > 0.35) {
		float tc = -0.06 / r.z;
		vec2 q = p.xy + r.xy * tc;
		float cov = cs > 0.8 ? 0.95 : 0.35 + 0.25 * fract(seed * 31.0);
		float edge = q.x / ww;
		if ((edge < cov * 0.5 || edge > 1.0 - cov * 0.5) && q.y > -0.1 && q.y < wh + 0.1) {
			vec3 cc = mix(vec3(0.55, 0.5, 0.42), vec3(0.45, 0.2, 0.16), step(0.6, fract(seed * 41.0)));
			col = cc * (0.65 + 0.35 * sin(q.x * 38.0 + seed * 9.0)) * (0.55 + 0.25 * fract(seed * 3.7));
		}
	}
	float broken = step(0.72, fract(seed * 53.3));
	float dirt = rc_fbm3(wpos.xy * 1.7 + wpos.zy * 1.3);
	EMISSION = col * interior_light * (1.0 - dirt * 0.35 * (1.0 - broken));
	ALBEDO = mix(vec3(0.0), vec3(0.06, 0.055, 0.05), dirt * (1.0 - broken));
	ROUGHNESS = mix(0.03 + rc_fbm3(wpos.xz * 2.0 + wpos.y) * 0.22, 1.0, broken);
	METALLIC = 0.0;
	SPECULAR = mix(0.5, 0.0, broken);
	AO = mix(0.25, 1.0, rc_skyvis(wpos, wnrm));
}
