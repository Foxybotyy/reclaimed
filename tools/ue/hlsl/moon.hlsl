// The moon's disc (unlit, on a far sphere; its light is the Moon directional). Maria from low noise, small craters from cells.
float2 q = UV * float2(6.0, 3.0);
float maria = smoothstep(0.42, 0.62, rc.fbm3(q * 1.3 + 2.7));
float2 c = floor(q * 7.0);
float2 f = frac(q * 7.0) - 0.5;
float h = rc.hash12(c);
float crater = h > 0.72 ? smoothstep(0.34, 0.2, length(f + (float2(rc.hash12(c + 3.1), rc.hash12(c + 5.3)) - 0.5) * 0.4)) * 0.22 : 0.0;
float3 col = lerp(float3(0.95, 0.96, 1.0), float3(0.55, 0.58, 0.66), maria) * (1.0 - crater);
return col * Glow;
