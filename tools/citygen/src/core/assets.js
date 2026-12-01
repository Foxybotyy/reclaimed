import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const BASE = import.meta.env.BASE_URL + 'assets/';

/** Central loader with caching + progress reporting. */
export class Assets {
  constructor(renderer) {
    this.renderer = renderer;
    this.manager = new THREE.LoadingManager();
    this.texLoader = new THREE.TextureLoader(this.manager);
    this.gltfLoader = new GLTFLoader(this.manager);
    this.gltfLoader.setMeshoptDecoder(MeshoptDecoder);
    this.hdrLoader = new HDRLoader(this.manager);
    this.hdrLoader.setDataType(THREE.HalfFloatType);
    this.cache = new Map();
    this.aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    this.onProgress = null;
    this.manager.onProgress = (_url, loaded, total) => this.onProgress?.(loaded, total);
  }

  _cached(key, fn) {
    if (!this.cache.has(key)) this.cache.set(key, fn());
    return this.cache.get(key);
  }

  texture(path, { srgb = false, repeat = true } = {}) {
    return this._cached('tex:' + path + srgb, () => {
      const t = this.texLoader.load(BASE + path);
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.anisotropy = this.aniso;
      return t;
    });
  }

  /** Poly Haven PBR set: diffuse (sRGB), OpenGL normal, ARM (ao/rough/metal). */
  pbr(id) {
    const ext = 'jpg';
    return {
      map: this.texture(`tex/${id}/diff.${ext}`, { srgb: true }),
      normalMap: this.texture(`tex/${id}/nor.${ext}`),
      arm: this.texture(`tex/${id}/arm.${ext}`),
    };
  }

  gltf(id) {
    return this._cached('gltf:' + id, () => this.gltfLoader.loadAsync(BASE + `models/${id}.glb`));
  }

  hdr(id) {
    return this._cached('hdr:' + id, () => this.hdrLoader.loadAsync(BASE + `hdri/${id}.hdr`));
  }
}
