import { Document, NodeIO } from '@gltf-transform/core';
const doc = new Document(); const buf = doc.createBuffer();
const acc = (arr, type) => doc.createAccessor().setArray(new Float32Array(arr)).setType(type).setBuffer(buf);
const prim = doc.createPrimitive()
  .setAttribute('POSITION', acc([1,0,0, 0,2,0, 0,0,3], 'VEC3'))
  .setAttribute('NORMAL', acc([0.577,0.577,0.577, 0.577,0.577,0.577, 0.577,0.577,0.577], 'VEC3'))
  .setAttribute('TEXCOORD_0', acc([0.1,0.2, 0.3,0.4, 0.5,0.6], 'VEC2'))
  .setAttribute('TEXCOORD_1', acc([11,12, 13,14, 15,16], 'VEC2'))
  .setAttribute('TEXCOORD_2', acc([0.123,0.456, 0.2,0.3, 0.4,0.5], 'VEC2'))
  .setAttribute('TEXCOORD_3', acc([0.789,0.25, 0.6,0.7, 0.8,0.9], 'VEC2'))
  .setAttribute('COLOR_0', acc([0.5,0.25,0.75,1, 0.2,0.2,0.2,1, 1,1,1,1], 'VEC4'))
  .setMaterial(doc.createMaterial('TestMat'));
doc.createScene().addChild(doc.createNode('axis_test').setMesh(doc.createMesh('axis_test').addPrimitive(prim)));
await new NodeIO().write(process.argv[2], doc);
