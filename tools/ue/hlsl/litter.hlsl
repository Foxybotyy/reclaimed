// Paper litter (port of misc LITTER). Main output: BaseColor.
float2 uv = (UV0 + float2(fmod(Cell, 4.0), floor(Cell / 4.0))) / 4.0;
float4 c = Texture2DSample(Tex, TexSampler, uv);
Mask = c.a;
return c.rgb * Inst * (Cell < 8.0 ? 0.55 : 0.7);
