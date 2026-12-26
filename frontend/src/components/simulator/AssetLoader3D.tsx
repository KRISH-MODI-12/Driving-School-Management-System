import { useEffect, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

interface CachedGltf {
  scene: THREE.Group;
  animations: THREE.AnimationClip[];
}

const gltfCache = new Map<string, CachedGltf>();
const gltfFailed = new Set<string>();
const inFlight = new Map<string, Promise<CachedGltf | null>>();
const loader = new GLTFLoader();

function loadGltfCached(url: string): Promise<CachedGltf | null> {
  if (gltfCache.has(url)) return Promise.resolve(gltfCache.get(url)!);
  if (gltfFailed.has(url)) return Promise.resolve(null);
  if (inFlight.has(url)) return inFlight.get(url)!;

  const p = new Promise<CachedGltf | null>((resolve) => {
    fetch(url, { method: "HEAD" })
      .then((res) => {
        const ct = res.headers.get("content-type") || "";
        // Vite dev/preview returns 200 text/html SPA fallback for missing files
        if (!res.ok || ct.includes("text/html")) {
          gltfFailed.add(url);
          resolve(null);
          return;
        }
        loader.load(
          url,
          (gltf) => {
            const entry = { scene: gltf.scene, animations: gltf.animations || [] };
            gltfCache.set(url, entry);
            resolve(entry);
          },
          undefined,
          () => {
            gltfFailed.add(url);
            resolve(null);
          }
        );
      })
      .catch(() => {
        gltfFailed.add(url);
        resolve(null);
      });
  }).finally(() => {
    inFlight.delete(url);
  });

  inFlight.set(url, p);
  return p;
}

export function preloadGltfAsset(url: string): void {
  void loadGltfCached(url);
}

interface GLBAssetProps {
  url: string;
  scale?: number | [number, number, number];
  position?: [number, number, number];
  rotation?: [number, number, number];
  castShadow?: boolean;
  receiveShadow?: boolean;
  onLoaded?: (root: THREE.Group, animations: THREE.AnimationClip[]) => void;
  fallback: React.ReactNode;
}

/**
 * Reusable cached GLB/GLTF loader with automatic fallback to procedural geometry
 * when an external asset file has not been exported yet.
 */
export function GLBAsset({
  url,
  scale = 1,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  castShadow = true,
  receiveShadow = true,
  onLoaded,
  fallback,
}: GLBAssetProps) {
  const [sceneClone, setSceneClone] = useState<THREE.Group | null>(null);

  useEffect(() => {
    let mounted = true;
    loadGltfCached(url).then((entry) => {
      if (!mounted || !entry) return;
      const clone = entry.scene.clone(true);
      clone.traverse((obj) => {
        if ((obj as THREE.Mesh).isMesh) {
          const mesh = obj as THREE.Mesh;
          mesh.castShadow = castShadow;
          mesh.receiveShadow = receiveShadow;
        }
      });
      setSceneClone(clone);
      if (onLoaded) onLoaded(clone, entry.animations);
    });
    return () => {
      mounted = false;
    };
  }, [url, castShadow, receiveShadow]);

  useEffect(() => {
    return () => {
      if (sceneClone) {
        sceneClone.traverse((obj) => {
          if ((obj as THREE.Mesh).isMesh) {
            const mesh = obj as THREE.Mesh;
            mesh.geometry?.dispose();
            if (Array.isArray(mesh.material)) {
              mesh.material.forEach((m) => m.dispose());
            } else {
              mesh.material?.dispose();
            }
          }
        });
      }
    };
  }, [sceneClone]);

  if (!sceneClone) {
    return <>{fallback}</>;
  }

  return (
    <primitive
      object={sceneClone}
      scale={scale}
      position={position}
      rotation={rotation}
    />
  );
}
