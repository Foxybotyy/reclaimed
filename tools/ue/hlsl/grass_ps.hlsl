// Grass clumps (port of grass.gdshader fragment). Main output: BaseColor.
float3 wpos = rc.gd(WP) / 100.0;
float nz = rc.vnoise(wpos.xz * 0.35);
float3 col = float3(CRG, CBA.x) * Inst * lerp(0.8, 1.15, nz) * float3(1.05, 1.15, 0.8);
AO = lerp(0.75, 1.0, UV0.y);
SSS = col * 0.7 * float3(0.9, 1.0, 0.6);
return col;
