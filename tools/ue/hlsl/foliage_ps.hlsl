// Foliage pixel (port of foliage.gdshaderinc fragment). Main output: BaseColor.
float3 wpos = rc.gd(WP) / 100.0;
float2 uv = UV0 * float2(UVScaleX, UVScaleY) + float2(UVOffsetX, UVOffsetY);
if (VineUV > 0.5) uv.y = uv.y * SY / (SX * 4.0) + frac(rc.gd(OP).x / 100.0 * 0.37);
float4 a = Texture2DSample(Albedo, AlbedoSampler, uv);
a.rgb *= AlbedoColor;
float3 col = a.rgb * Tint * float3(CRG, CBA.x) * Inst * lerp(0.85, 1.15, rc.vnoise(wpos.xz * 0.15));
float3 n = float3(0, 0, 1);
if (UseNormal > 0.5) { n = rc.unpackN(Texture2DSample(Normal, NormalSampler, uv)); n.y = -n.y; }
NormalTS = n;
Rough = UseRough > 0.5 ? Texture2DSample(RoughTex, RoughTexSampler, uv).g : 0.85;
Mask = a.a - AlphaCut + 0.5;
SSS = col * Translucency * float3(0.95, 1.0, 0.7);
return col;
