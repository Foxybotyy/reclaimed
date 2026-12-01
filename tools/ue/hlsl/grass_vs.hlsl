// Grass wind (port of grass.gdshader vertex). Returns the world position offset in cm.
float3 origin = rc.gd(OP) / 100.0;
float3 wp = rc.gd(WP) / 100.0;
float t = UV0.y;
float phase = dot(origin.xz, float2(0.21, 0.17));
float gust = sin(T * 1.1 + phase) * 0.55 + sin(T * 2.7 + phase * 1.9) * 0.3 + 0.35;
float3 disp = float3(0.8, 0.0, 0.6) * gust * 0.16 * t * t;
disp += float3(sin(T * 6.0 + dot(wp, float3(2.1, 1.7, 2.9))), 0.0, cos(T * 5.3 + dot(wp, float3(1.9, 2.3, 1.3)))) * 0.012 * t;
return rc.gd(disp) * 100.0;
