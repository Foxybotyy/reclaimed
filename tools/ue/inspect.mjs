import { NodeIO } from '@gltf-transform/core';
const io = new NodeIO();
for (const f of process.argv.slice(2)) {
  const doc = await io.read(f);
  const root = doc.getRoot();
  const nodes = root.listNodes();
  let nonId = 0;
  for (const n of nodes) { const m = n.getMatrix(); const id=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]; if (m.some((v,i)=>Math.abs(v-id[i])>1e-6)) nonId++; }
  const meshes = root.listMeshes();
  let verts = 0, prims = 0; const attrs = new Set(); const mats = new Set();
  for (const me of meshes) for (const p of me.listPrimitives()) { prims++; verts += p.getAttribute('POSITION').getCount(); p.listSemantics().forEach(s=>attrs.add(s)); mats.add(p.getMaterial()?.getName()); }
  console.log(f, 'nodes', nodes.length, 'nonIdentity', nonId, 'meshes', meshes.length, 'prims', prims, 'verts', verts, 'attrs', [...attrs].join(','), 'mats', [...mats].slice(0,12).join(','), 'tex', root.listTextures().length);
  console.log('  node names', nodes.slice(0,8).map(n=>n.getName()+(n.getMesh()?'*':'')).join(' '));
}
