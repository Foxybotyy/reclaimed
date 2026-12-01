// Muzzle flash on three crossed quads: a hot core at the barrel (UV.x 0) tapering to jagged tongues along the shot.
float2 s = float2(UV.x, UV.y - 0.5);
float spike = rc.vnoise(float2(s.y * 18.0, T * 37.0)) * 0.55 + 0.45;
float taper = saturate(1.0 - abs(s.y) * 2.0 / max(0.02, (1.0 - s.x) * (1.0 - s.x) + 0.04));
float reach = saturate(1.0 - s.x / spike);
float core = taper * taper * reach;
float3 col = lerp(float3(1.0, 0.42, 0.08), float3(1.0, 0.86, 0.6), core * core);
return col * core * Glow;
