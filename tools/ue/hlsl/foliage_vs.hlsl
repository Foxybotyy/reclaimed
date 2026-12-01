// Foliage wind (port of foliage.gdshaderinc vertex). Returns the world position offset in cm.
float3 origin = rc.gd(OP) / 100.0;
float3 wp = rc.gd(WP) / 100.0;
float3 lp = rc.gd(LP) / 100.0;
// Many shrub / hedge materials carry a Height of only 0.07-0.4 m, which made everything above that slide as one
// rigid lump ("jelly"): ramp over at least 0.75 m so plants bend from the base instead.
float h01 = Hang > 0.5 ? saturate(-lp.y) : saturate(lp.y / max(Height, 0.75));
float phase = dot(origin.xz, float2(0.13, 0.17));
float gust = sin(T * 0.9 + phase) * 0.6 + sin(T * 2.3 + phase * 1.7) * 0.3 + 0.35;
float2 wind = float2(0.8, 0.6);
float ws = length(wind);
// tall trees: an old trunk barely bends; bark and leaves share this so the canopy stays on its branches
float bend = Height > 2.0 ? Bend * 0.3 : Bend;
float3 disp = float3(wind.x, 0.0, wind.y) * gust * bend * h01 * h01;
disp += float3(sin(T * 7.0 + dot(wp, float3(3.1, 2.7, 1.9))), sin(T * 6.3 + dot(wp, float3(1.3, 3.7, 2.1))) * 0.5, cos(T * 7.7 + dot(wp, float3(2.3, 1.7, 3.3)))) * Flutter * h01 * (0.3 + ws);
return rc.gd(disp) * 100.0;
