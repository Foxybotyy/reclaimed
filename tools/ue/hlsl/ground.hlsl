// Reclaimed streets (port of ground.gdshader). Main output: BaseColor. NormalWS is a world-space normal.
float3 wpos = rc.gd(WP) / 100.0;
float2 uv = wpos.xz / Tile;
float2 uv2 = mul(float2x2(0.8, 0.6, -0.6, 0.8), uv) * 0.71 + float2(0.37, 0.71);
float bl = smoothstep(0.3, 0.7, rc.vnoise(uv * 0.21 + 3.1));
float3 col = lerp(Texture2DSample(BaseAlb, BaseAlbSampler, uv).rgb, Texture2DSample(BaseAlb, BaseAlbSampler, uv2).rgb, bl);
float3 arm = lerp(Texture2DSample(BaseARM, BaseARMSampler, uv).rgb, Texture2DSample(BaseARM, BaseARMSampler, uv2).rgb, bl);
float hgt = lerp(Texture2DSample(BaseDisp, BaseDispSampler, uv).r, Texture2DSample(BaseDisp, BaseDispSampler, uv2).r, bl);
float3 nm = normalize(lerp(rc.unpackN(Texture2DSample(BaseNrm, BaseNrmSampler, uv)), rc.unpackN(Texture2DSample(BaseNrm, BaseNrmSampler, uv2)), bl));
float3 ov = Texture2DSample(Overgrowth, OvergrowthSampler, (wpos.xz - float2(-520.0, -240.0)) / 1040.0).rgb;
float nn = rc.fbm3(wpos.xz * 0.9);
float n2 = rc.vnoise(wpos.xz * 3.1);
float g = smoothstep(0.32, 0.62, ov.r * GrassAmt + (nn - 0.5) * 0.45 + (n2 - 0.5) * 0.12);
float3 grass = Texture2DSample(GrassAlb, GrassAlbSampler, wpos.xz * 0.5).rgb;
float3 dirt = Texture2DSample(DirtAlb, DirtAlbSampler, wpos.xz / 1.3).rgb;
float3 moss = Texture2DSample(MossAlb, MossAlbSampler, wpos.xz / 3.0).rgb;
float3 over = lerp(dirt, grass, smoothstep(0.3, 0.8, n2 * 0.6 + ov.r * 0.6));
col = lerp(col, moss, smoothstep(0.5, 0.9, ov.g * 0.8 + nn * 0.3) * 0.55 * (1.0 - g));
col = lerp(col, over, g);
col *= 1.0 - 0.25 * smoothstep(0.0, 0.5, g) * (1.0 - g);
float puddle = smoothstep(0.35, 0.6, ov.b + (nn - 0.5) * 0.3) * (1.0 - g);
float damp = smoothstep(0.2, 0.5, ov.b + (nn - 0.5) * 0.3) * (1.0 - g);
col *= lerp(1.0, 0.62, damp);
col *= lerp(1.0, 0.55, puddle);
float rough = arm.g;
rough = lerp(rough, 0.95, g);
rough = lerp(rough, rough * 0.55, damp);
rough = lerp(rough, 0.02, puddle);
nm = normalize(lerp(nm, rc.unpackN(Texture2DSample(GrassNrm, GrassNrmSampler, wpos.xz * 0.5)), g));
// puddles: flat water with drip rings and wind ripples (heightfield -> normal by finite differences)
float3 rip = float3(0, 0, 1);
if (puddle > 0.01) {
	float e = 0.02;
	float h0 = 0, hx = 0, hz = 0;
	for (int k = 0; k < 3; k++) {
		float2 q = wpos.xz + (k == 1 ? float2(e, 0) : (k == 2 ? float2(0, e) : float2(0, 0)));
		float2 c = floor(q / 1.4);
		float2 f = q / 1.4 - c;
		float hsh = rc.hash12(c);
		float2 o = float2(rc.hash12(c + 7.1), rc.hash12(c + 3.3)) * 0.6 + 0.2;
		float ph = frac(T * (0.25 + hsh * 0.3) + hsh);
		float r = length(f - o) * 1.4;
		float ring = sin((r - ph * 1.1) * 38.0) * exp(-abs(r - ph * 1.1) * 9.0) * (1.0 - ph) * 0.004;
		float wind = (rc.vnoise(q * 6.0 + T * float2(0.9, 0.4)) - 0.5) * 0.0025 * (0.5 + 0.5 * sin(T * 0.5 + q.x * 0.1));
		float h = ring + wind;
		if (k == 0) h0 = h; else if (k == 1) hx = h; else hz = h;
	}
	rip = normalize(float3(-(hx - h0) / e, (hz - h0) / e, 1.0));
}
nm = normalize(lerp(nm, rip, saturate(puddle * 1.3)));
nm.xy *= 1.2;
// texture space (u = +x, v = +z, GL green = -v) -> Godot world -> UE world
float3 ngd = normalize(float3(nm.x, nm.z, -nm.y));
NormalWS = rc.gd(ngd);
Rough = rough;
AO = lerp(1.0, arm.r, 0.7);
// relief: asphalt / slabs keep their scanned height, grass and puddles flatten out
hgt = lerp(hgt, 0.55, g);
hgt = lerp(hgt, 0.2, puddle);
Height = 0.5 + (hgt - 0.5) * GroundDisp / 6.0;
return col;
