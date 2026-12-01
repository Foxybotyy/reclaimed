// Dark city map for the HUD (UI material), drawn by tools/ue/make_map.py. Mode 0 = round heading-up minimap, Mode 1 = the whole sheet (map screen, M).
// Map space: u = (godot x + 490) / 1000, v = (godot z + 200) / 625 (UE x / 100, UE y / 100), uniform 2.048 px/m.
// Ply = (u, v, yaw radians, 0); O0..O3 = objective markers (u, v, on, kind 1 can / 2 relay); Base = (u, v, on, 0).
// Returns the colour; Alpha holds the opacity.
float2 MS = float2(1000.0, 625.0);
float yaw = Ply.z;
float2 f = float2(cos(yaw), sin(yaw));        // forward in (east, south) metres
float2 rt = float2(-sin(yaw), cos(yaw));      // right
float pulse = 0.5 + 0.5 * sin(T * 4.0);
float3 ink = float3(0.015, 0.018, 0.022);
float3 white = float3(0.93, 0.95, 0.97);
float3 accent = float3(1.0, 0.62, 0.14);
float3 col;
float a = 1.0;

// markers: colour by kind
float4 M[5] = { O0, O1, O2, O3, float4(Base.xy, Base.z, 3.0) };
float3 kc[4] = { float3(1, 1, 1), accent, float3(0.95, 0.2, 0.18), float3(0.2, 0.85, 0.5) };

if (Mode < 0.5) {
	float R = 85.0;                            // metres from centre to rim
	float2 s = UV - 0.5;
	float r = length(s);
	a = (1.0 - smoothstep(0.495, 0.5, r)) * lerp(0.9, 1.0, smoothstep(0.455, 0.47, r));
	float2 m = s * (2.0 * R);
	float2 w = m.x * rt - m.y * f;
	float2 muv = Ply.xy + w / MS;
	col = Texture2DSample(Map, MapSampler, muv).rgb;
	if (any(muv < 0.0) || any(muv > 1.0)) col = float3(0.006, 0.007, 0.009);
	col *= 0.7 + 0.3 * smoothstep(0.5, 0.25, r);                    // vignette towards the rim
	// markers, pinned to the rim when off the map
	for (int i = 0; i < 5; i++) {
		if (M[i].z < 0.5) continue;
		float2 dm = (M[i].xy - Ply.xy) * MS;
		float2 sp = float2(dot(dm, rt), -dot(dm, f)) / (2.0 * R);
		float edge = length(sp) > 0.43 ? 1.0 : 0.0;
		sp = edge > 0.5 ? normalize(sp) * 0.43 : sp;
		float dd = length(s - sp);
		float rad = (M[i].w > 1.5 && M[i].w < 2.5) ? 0.03 + 0.012 * pulse : 0.028;
		col = lerp(col, ink, 1.0 - smoothstep(rad, rad + 0.008, dd));
		col = lerp(col, kc[(int)M[i].w], 1.0 - smoothstep(rad - 0.01, rad - 0.004, dd));
	}
	// player arrow (always pointing up)
	float2 p = s / 0.055;
	float tri = max(abs(p.x) * 1.7 + p.y * 0.85 - 0.75, -p.y - 0.55 + abs(p.x) * 0.9);
	col = lerp(col, ink, 1.0 - smoothstep(0.0, 0.12, tri - 0.18));
	col = lerp(col, white, 1.0 - smoothstep(0.0, 0.08, tri));
	// hairline rim and a north tick that turns with the view
	col = lerp(col, white * 0.75, smoothstep(0.484, 0.488, r));
	float2 n = float2(dot(float2(0, -1), rt), -dot(float2(0, -1), f));
	float2 np = n * 0.447;
	float nt = length(s - np);
	col = lerp(col, accent, 1.0 - smoothstep(0.013, 0.019, nt));
} else {
	// the whole sheet; q = uniform space (1 unit = map height)
	col = Texture2DSample(Map, MapSampler, UV).rgb;
	float2 asp = float2(MS.x / MS.y, 1.0);
	float2 q = (UV - Ply.xy) * asp;
	for (int i = 0; i < 5; i++) {
		if (M[i].z < 0.5) continue;
		float dd = length((UV - M[i].xy) * asp);
		bool relay = M[i].w > 1.5 && M[i].w < 2.5;
		float rad = relay ? 0.012 + 0.005 * pulse : 0.011;
		col = lerp(col, ink, 1.0 - smoothstep(rad, rad + 0.003, dd));
		col = lerp(col, kc[(int)M[i].w], 1.0 - smoothstep(rad - 0.004, rad - 0.0015, dd));
		if (relay) col = lerp(col, kc[2], (1.0 - smoothstep(0.0015, 0.003, abs(dd - (0.02 + 0.012 * pulse)))) * 0.8);
	}
	// player arrow rotated to the heading, with a pulsing halo so it is easy to find
	float2 p = float2(dot(q, rt), -dot(q, f)) / 0.016;
	float tri = max(abs(p.x) * 1.7 + p.y * 0.85 - 0.75, -p.y - 0.55 + abs(p.x) * 0.9);
	float halo = abs(length(q) - (0.03 + 0.01 * pulse));
	col = lerp(col, accent, (1.0 - smoothstep(0.001, 0.0025, halo)) * 0.8);
	col = lerp(col, ink, 1.0 - smoothstep(0.0, 0.12, tri - 0.18));
	col = lerp(col, white, 1.0 - smoothstep(0.0, 0.08, tri));
}
Alpha = a;
return col;
