// Splits static chunk glbs into one glb per mesh (ue_export/meshes/split/<mesh name>.glb). Interchange names the asset
// of a single-mesh file after the file, and merged the meshes of some multi-mesh chunks (static_19, static_21) into
// one asset named after the chunk, leaving the level on stale s### meshes; importing the split files avoids both.
// usage: node tools/ue/split_statics.mjs static_19 static_21
import { NodeIO } from '@gltf-transform/core';
import { prune } from '@gltf-transform/functions';

const io = new NodeIO();
for (const chunk of process.argv.slice(2)) {
  const src = `ue_export/meshes/statics/${chunk}.glb`;
  const names = (await io.read(src)).getRoot().listNodes().filter((n) => n.getMesh()).map((n) => n.getName());
  for (const keep of names) {
    const doc = await io.read(src);
    const root = doc.getRoot();
    for (const n of root.listNodes()) if (n.getMesh() && n.getName() !== keep) n.dispose();
    await doc.transform(prune());
    await io.write(`ue_export/meshes/split/${keep}.glb`, doc);
  }
  console.log(chunk, 'split into', names.length);
}
