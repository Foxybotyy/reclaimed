import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
for (const f of process.argv.slice(2)) {
  const doc = await io.read(f); const lo=[1e9,1e9,1e9], hi=[-1e9,-1e9,-1e9];
  for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) { const a=p.getAttribute('POSITION'); const e=[]; for (let i=0;i<a.getCount();i++){a.getElement(i,e); for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],e[k]);hi[k]=Math.max(hi[k],e[k]);}} }
  console.log(f.split('/').pop(), lo.map(v=>v.toFixed(2)).join(','), '|', hi.map(v=>v.toFixed(2)).join(','));
}
