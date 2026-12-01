// The night sky on a far dome centred on the city (additive, night only): a deep blue gradient and two layers of stars.
float3 d = normalize(WP.xyz);
float2 s = float2(atan2(d.y, d.x), asin(saturate(d.z)));
float3 col = float3(0, 0, 0);
for (int k = 0; k < 2; k++) {
	float2 q = s * (k == 0 ? 95.0 : 210.0);
	float2 c = floor(q);
	float2 f = frac(q);
	float h = rc.hash12(c + k * 17.0);
	float2 o = float2(rc.hash12(c + 3.3), rc.hash12(c + 7.7)) * 0.7 + 0.15;
	float star = h > 0.93 ? smoothstep(0.1, 0.0, length(f - o)) * (h - 0.93) / 0.07 : 0.0;
	col += star * lerp(float3(0.75, 0.82, 1.0), float3(1.0, 0.92, 0.8), rc.hash12(c + 11.0));
}
float3 air = lerp(float3(0.016, 0.026, 0.05), float3(0.0025, 0.005, 0.014), pow(saturate(d.z), 0.45));
return air * Sky + col * Glow * smoothstep(0.03, 0.22, d.z);
