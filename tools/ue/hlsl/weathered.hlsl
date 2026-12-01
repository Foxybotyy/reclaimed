// Weathered architecture & props (port of weathered.gdshaderinc). Main output: BaseColor.
float3 wpos = rc.gd(WP) / 100.0;
float3 wnrm = normalize(rc.gd(WN));
float3 vcol = UseVColor > 0.5 ? float3(CRG, CBA.x) : float3(1, 1, 1);
float3 icol = UseInstColor > 0.5 ? Inst : float3(1, 1, 1);
float3 col = BaseColor;
float rough = PlainRough;
float metal = MetalMul;
float ao = 1.0;
float alpha = 1.0;
float disp = 0.5;
float3 n = float3(0, 0, 1);
float2 uv;
if (PropMode > 0.5) uv = UV0 * float2(UVScaleX, UVScaleY) + float2(UVOffsetX, UVOffsetY);
else if (AtlasFlip > 0.5) uv = float2(UV0.x, 1.0 - UV0.y);
else if (WorldUV > 0.5) {
	// architecture: project the texture in world space along each wall (u along the wall, v up), so neighbouring
	// wall pieces, floors and chunks line up with no seams, at the same real-world scale everywhere
	// the true face normal from screen-space derivatives: the meshes' vertex normals are smoothed at box corners,
	// which bent the projection into diagonal smears on short interior walls
	float3 fn = normalize(cross(ddy(wpos), ddx(wpos)));
	float hl = length(fn.xz);
	float2 t = float2(-fn.z, fn.x) / max(hl, 1e-4);
	uv = abs(fn.y) > 0.7 ? wpos.xz / Tile : float2(dot(wpos.xz, t), -wpos.y) / Tile;
}
else uv = float2(UV0.x, -UV0.y) / Tile;
if (UseTex > 0.5) {
	float4 a = Texture2DSample(Albedo, AlbedoSampler, uv);
	float3 arm = Texture2DSample(ARM, ARMSampler, uv).rgb;
	float3 n1 = rc.unpackN(Texture2DSample(Normal, NormalSampler, uv));
	if (AntiTile > 0.5) {
		float2 uv2 = mul(float2x2(0.8, 0.6, -0.6, 0.8), uv) * 0.71 + float2(0.37, 0.71);
		float bl = smoothstep(0.3, 0.7, rc.vnoise(uv * 0.21 + 3.1));
		a = lerp(a, Texture2DSample(Albedo, AlbedoSampler, uv2), bl);
		arm = lerp(arm, Texture2DSample(ARM, ARMSampler, uv2).rgb, bl);
		n1 = normalize(lerp(n1, rc.unpackN(Texture2DSample(Normal, NormalSampler, uv2)), bl));
	}
	if (DispScale > 0.0) {
		float h = Texture2DSample(Disp, DispSampler, uv).r;
		if (AntiTile > 0.5) h = lerp(h, Texture2DSample(Disp, DispSampler, mul(float2x2(0.8, 0.6, -0.6, 0.8), uv) * 0.71 + float2(0.37, 0.71)).r, smoothstep(0.3, 0.7, rc.vnoise(uv * 0.21 + 3.1)));
		disp = h;
	}
	alpha = a.a;
	if (PropMode > 0.5) {
		// glTF metallic-roughness texture: G = roughness, B = metal
		col *= a.rgb;
		rough = UseMR > 0.5 ? arm.g * RoughMul : RoughMul;
		metal = UseMR > 0.5 ? arm.b * MetalMul : MetalMul;
		ao = lerp(1.0, Texture2DSample(Occ, OccSampler, uv).r, AOStrength);
		n = UseNormal > 0.5 ? n1 : float3(0, 0, 1);
	} else if (CarPaint > 0.5) {
		float rn = rc.fbm4(wpos.xz * 3.1 + wpos.y * 4.3 + 13.0) * 0.75 + rc.vnoise(wpos.xz * 17.0 + wpos.y * 23.0) * 0.25;
		float low = 1.0 - smoothstep(0.25, 1.0, wpos.y - GroundY);
		float th = 0.7 - Rust * 0.3 - low * 0.25;
		float rm = smoothstep(th, th + 0.08, rn);
		float3 paint = pow(saturate(vcol * icol), 1.6) * (0.78 + 0.32 * rc.vnoise(wpos.xz * 0.9 + wpos.y));
		paint = lerp(paint, paint * 0.75 + float3(0.06, 0.055, 0.05), smoothstep(0.6, 1.0, wnrm.y) * 0.6);
		col = lerp(paint, a.rgb, rm);
		rough = lerp(0.32 + 0.3 * rc.vnoise(wpos.xz * 3.0) + 0.25 * smoothstep(0.6, 1.0, wnrm.y), arm.g, rm);
		metal = 0.0;
		n = normalize(lerp(float3(0, 0, 1), n1, 0.12 + 0.88 * rm));
		ao = lerp(1.0, arm.r, AOStrength);
	} else {
		if (Patchy > 0.0) {
			// cracks and peeling come in patches: elsewhere the wall keeps its paint (the texture's average colour,
			// a little of its detail, flatter normal)
			float pz = rc.fbm3(float2(dot(wpos.xz, float2(0.7071, 0.7071)), wpos.y) * 0.16 + 4.1);
			float clean = smoothstep(0.42, 0.62, pz) * Patchy;
			float3 avg = Texture2DSampleLevel(Albedo, AlbedoSampler, uv, 10).rgb;
			a.rgb = lerp(a.rgb, lerp(avg, a.rgb, 0.3), clean);
			n1 = normalize(lerp(n1, float3(0, 0, 1), clean * 0.75));
		}
		col *= a.rgb;
		rough = arm.g * RoughMul;
		metal = arm.b * MetalMul;
		ao = lerp(1.0, arm.r, AOStrength);
		n = n1;
	}
}
if (CarPaint < 0.5) col *= vcol * icol;
if (Weather > 0.5) {
	float3 an = abs(wnrm);
	float horiz = 1.0 - an.y;
	float along = dot(wpos.xz, float2(0.7071, 0.7071));
	// thin rain streaks that run down a few metres from ledges, not wall-high curtains
	float2 sp = float2(along * 5.5, wpos.y * 0.35);
	float streak = rc.vnoise(float2(sp.x * 2.3, sp.y)) * rc.vnoise(float2(sp.x * 4.1 + 3.7, frac(wpos.y / 3.3) * 2.0 + 1.3));
	float gr = saturate(smoothstep(0.2, 0.55, streak) * horiz * Grime * 0.7);
	float patchn = rc.fbm3(wpos.xz * 0.045 + wpos.y * 0.03 + 7.3);
	float base = 1.0 - smoothstep(0.0, 2.4, wpos.y - GroundY);
	col *= (1.0 - gr * 0.35) * (1.0 - base * 0.4 * Grime) * lerp(0.88, 1.08, patchn);
	float up = smoothstep(0.55, 0.95, wnrm.y);
	float lowm = 1.0 - smoothstep(0.0, MossHeight, wpos.y - GroundY);
	float mn = rc.fbm4(wpos.xz * 0.33 + wpos.y * 0.23);
	float mmask = saturate(max(up * 0.95, lowm * 0.85 + gr * 0.25) * Moss);
	float mo = smoothstep(1.0 - mmask, 1.0 - mmask + 0.18, mn) * smoothstep(0.12, 0.3, mmask);
	float2 tuv = an.y > 0.6 ? wpos.xz : (an.x > an.z ? wpos.zy : wpos.xy);
	col = lerp(col, Texture2DSample(MossAlb, MossAlbSampler, tuv * 0.42).rgb, mo);
	n = normalize(lerp(n, rc.unpackN(Texture2DSample(MossNrm, MossNrmSampler, tuv * 0.42)), mo));
	rough = lerp(rough, 0.95, mo);
	disp = lerp(disp, 0.5 + mn * 0.3, mo);
	rough = clamp(rough + gr * 0.08, 0.04, 1.0);
	ao *= lerp(1.0, 0.8, mo);
	// abandoned interiors: water damage on walls and ceilings (brown tide-marked stains, black mould), dust and grit
	// on floors. q = 2D coordinates on the surface (along the wall / across the floor or ceiling)
	float2 q = an.y > 0.7 ? wpos.xz : float2(along, wpos.y);
	if (Damp > 0.0 && wnrm.y < 0.7) {
		float st = rc.fbm4(q * 0.42 + 11.0);
		float stain = smoothstep(0.56, 0.66, st);
		float tide = smoothstep(0.54, 0.565, st) * (1.0 - smoothstep(0.575, 0.61, st));
		col = lerp(col, col * float3(0.8, 0.66, 0.45), stain * 0.55 * Damp);
		col = lerp(col, col * float3(0.45, 0.35, 0.22), tide * 0.7 * Damp);
		float mz = rc.fbm4(q * 2.3 + 3.3) * smoothstep(0.45, 0.7, rc.vnoise(q * 0.35 + 7.0));
		float mould = smoothstep(0.55, 0.72, mz);
		col = lerp(col, float3(0.05, 0.055, 0.04), mould * 0.5 * Damp);
		rough = lerp(rough, 0.95, (mould + stain * 0.3) * Damp);
		n = normalize(lerp(n, float3(0, 0, 1), mould * 0.5 * Damp));
	}
	if (Dust > 0.0 && wnrm.y > 0.7) {
		float du = smoothstep(0.35, 0.75, rc.fbm4(wpos.xz * 0.55 + 2.0));
		col = lerp(col, col * 0.55 + float3(0.07, 0.065, 0.055), du * 0.5 * Dust);
		float grit = step(0.93, rc.hash12(floor(wpos.xz * 45.0))) * smoothstep(0.3, 0.6, du);
		col = lerp(col, col * 0.6, grit * 0.5 * Dust);
		rough = lerp(rough, 0.92, du * Dust);
	}
	float wet = 1.0 - smoothstep(WetLevel, WetLevel + 0.9, wpos.y);
	col *= 1.0 - wet * 0.45;
	col = lerp(col, col * float3(0.75, 0.95, 0.7), wet * smoothstep(0.3, 0.7, mn));
	rough = lerp(rough, 0.18, wet * 0.8);
}
if (NormalFlipY > 0.5) n.y = -n.y;
n.xy *= NormalDepth;
NormalTS = normalize(n);
Rough = clamp(rough, 0.04, 1.0);
Metal = metal;
AO = ao;
Mask = alpha - AlphaCut + 0.5;
// material displacement: magnitude 6 cm, centre 0.5 -> DispScale cm of relief
Height = 0.5 + (disp - 0.5) * DispScale / 6.0;
return col;
