float4 c = Texture2DSample(Tex, TexSampler, UV0);
Mask = c.a;
return c.rgb;