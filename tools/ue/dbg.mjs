import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(process.argv[2]);
for (const m of doc.getRoot().listMaterials()) console.log(m.getName(), m.getBaseColorTexture()?.getURI(), m.getNormalTexture()?.getURI(), m.getMetallicRoughnessTexture()?.getURI(), m.getAlphaMode());
console.log(doc.getRoot().listTextures().map(t=>t.getURI()+':'+t.getMimeType()+':'+(t.getImage()?.length)));
