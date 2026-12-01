"""Decodes an MCP image result (JSON with base64 'data') into a downscaled JPEG: decode_capture.py in.txt out.jpg [width]"""
import base64, io, json, re, sys
s = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r'"data"\s*:\s*"([A-Za-z0-9+/=]+)"', s)
img = base64.b64decode(m.group(1))
from PIL import Image
im = Image.open(io.BytesIO(img)).convert("RGB")
w = int(sys.argv[3]) if len(sys.argv) > 3 else 1600
im = im.resize((w, int(im.height * w / im.width)))
im.save(sys.argv[2], quality=85)
print(im.size)
