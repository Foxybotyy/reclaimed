"""Bakes Poly Haven's separate alpha maps into the base colour textures of every
alpha-tested material, so the optimised GLBs carry proper cut-out foliage.

Usage: python tools/merge_alpha.py   (needs Pillow)
Writes raw-assets/models/<id>/<id>.proc.gltf next to each source glTF.
"""
import glob
import json
import os
import urllib.request

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MODELS = os.path.join(ROOT, 'raw-assets', 'models')
GLASS_WORDS = ('glass',)


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'reclaimed-asset-tool/1.0'})
    with urllib.request.urlopen(req) as r:
        return r.read()


def files_json(asset_id):
    cache = os.path.join(MODELS, asset_id, '_files.json')
    if not os.path.exists(cache):
        open(cache, 'wb').write(fetch(f'https://api.polyhaven.com/files/{asset_id}'))
    return json.load(open(cache))


def find_alpha_key(files, suffix):
    keys = [k for k in files if k not in ('gltf', 'blend', 'fbx', 'usd')]
    lower = {k.lower(): k for k in keys}
    for cand in (suffix, suffix.replace('opacity', 'alpha'), 'alpha', 'opacity'):
        if cand and cand.lower() in lower:
            return lower[cand.lower()]
    for k in keys:
        if 'alpha' in k.lower() or 'opacity' in k.lower():
            return k
    return None


def process(path):
    asset_id = os.path.basename(path)[:-5]
    d = json.load(open(path))
    changed = False
    for m in d.get('materials', []):
        mode = m.get('alphaMode', 'OPAQUE')
        if mode == 'OPAQUE':
            continue
        if any(w in m['name'].lower() for w in GLASS_WORDS):
            continue
        tex = m['pbrMetallicRoughness'].get('baseColorTexture')
        if not tex:
            continue
        img = d['images'][d['textures'][tex['index']]['source']]
        name = img['name']
        suffix = name.split('-', 1)[1] if '-' in name else 'alpha'
        for prefix in (asset_id + '_',):
            if suffix.startswith(prefix):
                suffix = suffix[len(prefix):]
        files = files_json(asset_id)
        key = find_alpha_key(files, suffix)
        if not key:
            print('  no alpha map for', asset_id, m['name'])
            continue
        entry = files[key]['1k']
        url = (entry.get('png') or entry.get('jpg'))['url']
        alpha_path = os.path.join(MODELS, asset_id, 'textures', f'_{key}_1k.' + url.rsplit('.', 1)[1])
        if not os.path.exists(alpha_path):
            open(alpha_path, 'wb').write(fetch(url))
        src = os.path.join(MODELS, asset_id, img['uri'].replace('/', os.sep))
        out_rel = img['uri'].rsplit('.', 1)[0] + '_rgba.png'
        out = os.path.join(MODELS, asset_id, out_rel.replace('/', os.sep))
        if not os.path.exists(out):
            rgb = Image.open(src).convert('RGB')
            a = Image.open(alpha_path).convert('L').resize(rgb.size)
            rgb.putalpha(a)
            rgb.save(out, optimize=True)
        img['uri'] = out_rel
        img['mimeType'] = 'image/png'
        m['alphaMode'] = 'MASK'
        m['alphaCutoff'] = 0.5
        changed = True
        print('  merged', asset_id, m['name'], '<-', key)
    json.dump(d, open(path[:-5] + '.proc.gltf', 'w'))
    return changed


for p in sorted(glob.glob(os.path.join(MODELS, '*', '*.gltf'))):
    if p.endswith('.proc.gltf'):
        continue
    process(p)
print('done')
