// Canal water, stagnant and dirty: a slow current along the canal (west), three scrolling ripple layers,
// wind gusts sweeping the surface, duckweed mats that drift with the current and pile up against the walls,
// foam streaks, floating specks and a faint oil sheen on the open water.
// Main output: BaseColor. NormalWS is a world-space normal.
float3 wpos = rc.gd(WP) / 100.0;
float2 p = wpos.xz;
float2 flow = float2(-0.05, 0.0);  // current, m/s
float gust = 0.5 + 0.5 * sin(T * 0.35 + p.x * 0.02) * sin(T * 0.21 + p.y * 0.05);
float2 n1 = rc.unpackN(Texture2DSample(WaveNrm, WaveNrmSampler, (p + flow * T) * 0.045 + T * float2(0.008, 0.005))).xy;
float2 n2 = rc.unpackN(Texture2DSample(WaveNrm, WaveNrmSampler, (p + flow * T * 1.6) * 0.11 - T * float2(0.014, -0.018))).xy;
float2 n3 = rc.unpackN(Texture2DSample(WaveNrm, WaveNrmSampler, p * 0.37 + T * float2(-0.04, 0.03))).xy;
float2 nxy = n1 * 0.5 + n2 * 0.4 * gust + n3 * 0.2 * gust;
// distance to the nearest wall foot (the walls meet the bed 1.6 m in from the coping)
// (only inside the canal; the pond and the harbour have no walls to pile up against)
float inCanal = step(-61.0, wpos.z) * step(wpos.z, -39.0) * step(wpos.x, 316.0);
float wallD = lerp(50.0, min(wpos.z + 59.4, -40.6 - wpos.z), inCanal);
float edge = 1.0 - smoothstep(0.0, 3.5, wallD);
float2 sp = p - flow * T * 0.9;
// duckweed: large drifting mats plus a dense band along the walls
// (mats are broken up by fine grain so they read as thousands of tiny fronds, not one smooth green sheet)
float grain = rc.vnoise(sp * 14.0);
float mats = smoothstep(0.64, 0.76, rc.fbm3(sp * 0.12) + edge * 0.3) * smoothstep(0.15, 0.45, grain + 0.25);
float speck = step(0.9, rc.vnoise(sp * 9.0)) * 0.5;  // single fronds around the mats
float weed = saturate(mats + speck * smoothstep(0.35, 0.55, rc.fbm3(sp * 0.12)));
// foam / scum streaks stretched along the current
float streak = smoothstep(0.62, 0.8, rc.fbm3(float2(sp.x * 0.05, sp.y * 0.9) + 7.3)) * (1.0 - weed);
// floating debris specks (leaves, bits of plastic)
float bits = step(0.975, rc.vnoise(sp * 3.1 + 19.0)) * (1.0 - weed) * 0.7;
float scum = saturate(weed + streak * 0.6 + bits);
float2 k = nxy * 0.22 * (1.0 - scum * 0.85);
float3 ngd = normalize(float3(k.x, 1.0, -k.y));
NormalWS = rc.gd(ngd);
Rough = lerp(0.02 + 0.03 * (1.0 - gust), 0.7, scum);
// real water reflects ~2% head-on (Specular 0.25); the scum barely reflects at all
Spec = lerp(0.3, 0.08, scum);
// murky water: brown-green silt, darker in the middle, lighter and siltier near the walls
float depthTint = 0.5 + 0.5 * rc.vnoise(p * 0.05 + T * 0.01);
float3 murk = lerp(float3(0.018, 0.02, 0.012), float3(0.04, 0.036, 0.02), saturate(depthTint * 0.6 + edge * 0.5));
// oil sheen: thin-film hues where the surface is open and calm
float film = rc.fbm3(sp * 0.4 + 3.0);
float3 sheen = 0.5 + 0.5 * cos(6.2831 * (film * 2.0 + float3(0.0, 0.33, 0.67)));
murk += sheen * 0.012 * smoothstep(0.55, 0.75, film) * (1.0 - scum);
float3 duck = lerp(float3(0.03, 0.045, 0.012), float3(0.06, 0.075, 0.02), rc.vnoise(sp * 1.7)) * (0.75 + 0.5 * grain);
float3 foam = float3(0.09, 0.085, 0.07);
float3 debris = lerp(float3(0.07, 0.05, 0.03), float3(0.16, 0.15, 0.13), rc.vnoise(sp * 7.0));
float3 col = murk;
col = lerp(col, foam, streak * 0.55);
col = lerp(col, debris, bits);
col = lerp(col, duck, weed);
return col;
