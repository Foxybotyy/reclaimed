// Decay decals (deferred, translucent): an irregular blob in a world-noise shape. Mode 0 oil / grime, 1 moss, 2 standing water, 3 damp down a wall.
// Main output: BaseColor. Alpha and Rough are the other outputs.
float3 wpos = rc.gd(WP) / 100.0;
float2 q = Mode > 2.5 ? float2(wpos.x + wpos.z, wpos.y) : wpos.xz;
float2 s = (UV - 0.5) * 2.0;
float r = length(s);
float n = rc.fbm3(q * 0.9 + Seed);
float fine = rc.vnoise(q * 7.0 + Seed);
float a;
float3 col;
Rough = 0.9;
if (Mode < 0.5) {
	a = smoothstep(0.1, 0.55, n + (1.0 - r) * 0.55 - 0.45) * (0.45 + 0.5 * fine) * 0.85;
	col = float3(0.012, 0.011, 0.01);
	Rough = 0.55;
} else if (Mode < 1.5) {
	a = smoothstep(0.25, 0.6, n + (1.0 - r) * 0.5 - 0.4) * smoothstep(0.2, 0.55, fine + 0.15) * 0.9;
	col = lerp(float3(0.012, 0.02, 0.006), float3(0.025, 0.035, 0.01), fine);
} else if (Mode < 2.5) {
	a = smoothstep(0.42, 0.52, n + (1.0 - r) * 0.6 - 0.45);
	col = float3(0.018, 0.02, 0.022);
	Rough = 0.04;
} else {
	// runs down: stretched noise, densest at the top edge of the box
	float streak = rc.vnoise(float2(q.x * 3.0, wpos.y * 0.25) + Seed);
	a = smoothstep(0.35, 0.7, streak + (1.0 - abs(s.x)) * 0.4 - 0.3) * (1.0 - smoothstep(0.75, 1.0, r)) * 0.7;
	col = lerp(float3(0.02, 0.02, 0.016), float3(0.03, 0.04, 0.018), fine);
	Rough = 0.7;
}
Alpha = saturate(a) * (1.0 - smoothstep(0.82, 1.0, r));
return col;
