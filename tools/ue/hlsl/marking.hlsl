// Road markings (port of misc MARKING). Main output: BaseColor.
float3 wpos = rc.gd(WP) / 100.0;
float a = Texture2DSample(Tex, TexSampler, wpos.xz * 0.25).a;
float wear = rc.fbm3(wpos.xz * 0.6);
Mask = a * smoothstep(0.25, 0.55, wear + 0.25);
return float3(CRG, CBA.x) * lerp(0.55, 0.9, wear);
