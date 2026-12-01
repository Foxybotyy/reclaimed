// shared helpers (inlined into every Custom node). Godot space = UE (x, z, y) / 100.
struct RC {
	float hash12(float2 p) { float3 p3 = frac(float3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return frac((p3.x + p3.y) * p3.z); }
	float vnoise(float2 p) {
		float2 i = floor(p); float2 f = frac(p); float2 u = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(hash12(i), hash12(i + float2(1, 0)), u.x), lerp(hash12(i + float2(0, 1)), hash12(i + float2(1, 1)), u.x), u.y);
	}
	float fbm3(float2 p) { float s = 0, a = 0.5; for (int i = 0; i < 3; i++) { s += a * vnoise(p); p = p * 2.03 + 1.7; a *= 0.5; } return s / 0.875; }
	float fbm4(float2 p) { float s = 0, a = 0.5; for (int i = 0; i < 4; i++) { s += a * vnoise(p); p = p * 2.03 + 1.7; a *= 0.5; } return s / 0.9375; }
	float3 gd(float3 v) { return float3(v.x, v.z, v.y); }
	float3 unpackN(float4 s) { float2 xy = s.rg * 2.0 - 1.0; return float3(xy, sqrt(saturate(1.0 - dot(xy, xy)))); }
};
RC rc;
