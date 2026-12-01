// Abandoned-building windows with interior mapping. Main output: Emissive.
// UV0 = position in the pane (m), UV1 = pane size, colour (seed, depth/10, side/3, sill/3) in UV2/UV3.
// Every pane gets its own room: peeling wallpaper, stained floor, ceiling lamp, furniture silhouettes,
// torn curtains, and grimy or broken glass. Most rooms are dim; only a few catch light.
float3 wpos = rc.gd(WP) / 100.0;
float3 V = normalize(-rc.gd(CV));
float3 N = normalize(rc.gd(WN));
float3 Tg = normalize(cross(float3(0, 1, 0), N));
float3 r = float3(dot(V, Tg), V.y, dot(V, N));
r.z = min(r.z, -0.05);
float seed = CRG.x;
float depth = max(CRG.y * 10.0, 1.0);
float sx = CBA.x * 3.0;
float sill = CBA.y * 3.0;
float ww = max(UV1.x, 0.1);
float wh = max(UV1.y, 0.1);
float3 p = float3(UV0.x, UV0.y, 0.0);
float xmin = -sx, xmax = ww + sx, ymin = -sill, ymax = wh + max(0.35, 2.75 - sill - wh);
float tx = r.x > 0.0 ? (xmax - p.x) / r.x : (xmin - p.x) / min(r.x, -1e-4);
float ty = r.y > 0.0 ? (ymax - p.y) / r.y : (ymin - p.y) / min(r.y, -1e-4);
float tz = -depth / r.z;
float t = min(tx, min(ty, tz));
float3 h = p + r * t;

// room palette: faded wallpaper / paint
float s0 = frac(seed * 7.13 + 0.31);
float3 wall_c = s0 < 0.2 ? float3(0.46, 0.42, 0.33) : s0 < 0.4 ? float3(0.33, 0.37, 0.33) : s0 < 0.6 ? float3(0.42, 0.33, 0.27)
              : s0 < 0.8 ? float3(0.30, 0.32, 0.36) : float3(0.40, 0.38, 0.34);
// distance to the room's edges -> cheap ambient occlusion in the corners
float cx = min(h.x - xmin, xmax - h.x);
float cy = min(h.y - ymin, ymax - h.y);
float cz = min(-h.z, h.z + depth);
float3 col;
if (t == tz) {
	// back wall: wallpaper stripes, damp stains, furniture
	float stripe = 0.9 + 0.1 * step(0.5, frac(h.x * 3.3 + seed * 5.0));
	float stain = smoothstep(0.45, 0.8, rc.fbm3(h.xy * 1.6 + seed * 31.0));
	col = wall_c * stripe * (1.0 - stain * 0.45) * lerp(1.0, 0.7, smoothstep(0.4, 0.0, h.y - ymin));
	float fx = frac(seed * 13.7);
	float fl = xmin + fx * (xmax - xmin) * 0.6;
	if (h.x > fl && h.x < fl + 1.2 && h.y < ymin + 0.9 + frac(seed * 5.3) * 0.9) col = float3(0.13, 0.10, 0.08) * (0.8 + 0.3 * rc.vnoise(h.xy * 8.0));
	if (frac(seed * 3.1) > 0.6 && abs(h.x - (xmin + xmax) * 0.5 + 0.6) < 0.45 && h.y < ymin + 2.05) col = float3(0.06, 0.05, 0.045);
	// a picture frame or a fallen shelf
	if (frac(seed * 71.3) > 0.55 && abs(h.x - (xmin + xmax) * 0.5 - 0.7) < 0.3 && abs(h.y - ymin - 1.6) < 0.22) col = lerp(col, float3(0.18, 0.14, 0.1), 0.8);
} else if (t == tx) {
	col = wall_c * 0.75 * (1.0 - 0.35 * smoothstep(0.5, 0.85, rc.fbm3(h.zy * 1.4 + seed * 17.0)));
	if (h.y < ymin + 0.9 && h.z < -depth * 0.35 && frac(seed * 9.1) > 0.5) col = float3(0.16, 0.13, 0.1);
} else if (r.y < 0.0) {
	// floor: boards or tiles under dust and debris
	float boards = step(0.5, frac(seed * 4.7));
	float3 fc = lerp(float3(0.20, 0.15, 0.10) * (0.85 + 0.15 * step(0.5, frac(h.x * 5.0))), float3(0.28, 0.27, 0.24), boards);
	float debris = smoothstep(0.55, 0.75, rc.vnoise(h.xz * 6.0 + seed * 10.0));
	col = lerp(fc, float3(0.32, 0.29, 0.25), 0.35 + debris * 0.4) * (0.75 + 0.25 * rc.vnoise(h.xz * 3.0 + seed * 10.0));
} else {
	// ceiling with a bare lamp / fallen plaster
	col = float3(0.42, 0.40, 0.37) * (0.8 + 0.2 * rc.fbm3(h.xz * 2.0 + seed));
	float2 lc = float2((xmin + xmax) * 0.5, -depth * 0.5);
	if (length(h.xz - lc) < 0.12) col = float3(0.9, 0.8, 0.6) * 2.5 * step(0.85, frac(seed * 61.0));
}
// corners and depth darken, plus per-room exposure: most rooms are dim, some catch the light
float corner = saturate(min(cx, min(cy, cz)) * 2.2);
col *= lerp(0.45, 1.0, corner);
col *= exp(-t * 0.28);
float lit = frac(seed * 91.7);
// seen from a sunlit street a room is far darker than the wall outside: keep interiors low or they read as white cards
col *= lit < 0.35 ? 0.09 : (lit < 0.85 ? 0.25 : 0.55);

// curtains / blinds hanging just behind the glass
float cs = frac(seed * 23.17);
float curtain = 0.0;
if (cs > 0.3) {
	float tc = -0.06 / r.z;
	float2 q = p.xy + r.xy * tc;
	float cov = cs > 0.82 ? 0.95 : 0.3 + 0.3 * frac(seed * 31.0);
	float edge = q.x / ww;
	float torn = rc.vnoise(float2(q.x * 6.0, seed * 40.0)) * 0.35;
	bool blinds = frac(seed * 57.0) > 0.7;
	if (blinds) {
		if (q.y > wh * (1.0 - cov) - torn && q.y < wh + 0.1) {
			float slat = step(0.35, frac(q.y * 14.0));
			if (slat > 0.5) { curtain = 1.0; col = float3(0.62, 0.58, 0.5) * (0.45 + 0.2 * frac(seed * 3.7)) * (lit < 0.35 ? 0.35 : 0.6); }
		}
	} else if ((edge < cov * 0.5 || edge > 1.0 - cov * 0.5) && q.y > -0.1 + torn && q.y < wh + 0.1) {
		curtain = 1.0;
		float3 cc = lerp(float3(0.5, 0.45, 0.37), float3(0.38, 0.17, 0.13), step(0.6, frac(seed * 41.0)));
		col = cc * (0.55 + 0.35 * sin(q.x * 38.0 + seed * 9.0)) * (0.35 + 0.25 * frac(seed * 3.7)) * (lit < 0.35 ? 0.35 : 0.6);
	}
}

// the glass itself: grime streaks running down from the frame, dirty corners, cracks, missing panes
float broken = step(0.74, frac(seed * 53.3));
float2 g = p.xy / float2(ww, wh);
float streak = rc.vnoise(float2(g.x * 18.0 + seed * 7.0, g.y * 1.5)) * smoothstep(0.2, 1.0, g.y);
float edges = 1.0 - smoothstep(0.0, 0.12, min(min(g.x, 1.0 - g.x), min(g.y, 1.0 - g.y)));
float dirt = saturate(rc.fbm3(p.xy * 3.0 + seed * 9.0) * 0.6 + streak * 0.5 + edges * 0.6);
// a single radial crack star on a few panes
float2 cc0 = float2(frac(seed * 17.3), frac(seed * 29.1)) * float2(ww, wh);
float2 dv = p.xy - cc0;
float ang = atan2(dv.y, dv.x);
float rays = pow(abs(sin(ang * 3.5 + seed * 20.0)), 60.0) * smoothstep(0.6, 0.0, length(dv));
float crack = frac(seed * 77.1) > 0.88 ? saturate(rays + smoothstep(0.012, 0.0, abs(length(dv) - 0.18)) * 0.6) : 0.0;
// a broken pane: jagged hole, no glass left inside it
// broken glass leaves a star-shaped hole round the impact point: straight-edged shards whose length jumps from one
// sector to the next (a smooth noise blob looked like a cut-out)
float a9 = (ang + 3.14159) / 6.28318 * 9.0;
float sec0 = floor(a9);
float sh0 = frac(sin(sec0 * 12.9898 + seed * 78.233) * 43758.5453);
float sh1 = frac(sin(fmod(sec0 + 1.0, 9.0) * 12.9898 + seed * 78.233) * 43758.5453);
float shardR = lerp(0.15, 1.0, lerp(sh0, sh1, frac(a9))) * max(ww, wh) * 0.75;
float hole = broken * step(length(dv), shardR);
float glassOn = 1.0 - hole;
// a thin pale edge where glass meets a hole (the shard edge catches light)
float shardEdge = broken * (1.0 - hole) * smoothstep(0.035, 0.0, length(dv) - shardR);
Albedo = lerp(float3(0.008, 0.011, 0.011), float3(0.06, 0.058, 0.05), saturate(dirt * 0.8 + crack) * glassOn) + shardEdge * 0.12;
Rough = lerp(lerp(0.14, 0.55, dirt), 1.0, hole);
Spec = lerp(0.2, 0.0, hole) * lerp(1.0, 0.6, dirt);
return col * InteriorLight * TimeMul * (1.0 - saturate(dirt * 0.55 + crack * 0.6) * glassOn);
