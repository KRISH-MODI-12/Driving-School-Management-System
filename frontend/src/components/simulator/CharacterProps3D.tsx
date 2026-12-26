import { useEffect, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { GLBAsset } from "./AssetLoader3D";

export type InstructorAction =
  | "Idle"
  | "Talk"
  | "Point"
  | "ExplainControls"
  | "Demonstrate";

export function DrivingInstructorProp({
  position,
  rotationY = 0,
  action = "Idle",
  visible = true,
  castShadow = true,
}: {
  position: [number, number, number];
  rotationY?: number;
  action?: InstructorAction;
  visible?: boolean;
  castShadow?: boolean;
}) {
  const mixerRef = useRef<THREE.AnimationMixer | null>(null);
  const actionsMapRef = useRef<Record<string, THREE.AnimationAction>>({});
  const activeActionRef = useRef<THREE.AnimationAction | null>(null);

  useEffect(() => {
    const next = actionsMapRef.current[action] || actionsMapRef.current["Idle"];
    if (!next || next === activeActionRef.current) return;
    if (activeActionRef.current) {
      activeActionRef.current.fadeOut(0.25);
    }
    next.reset().fadeIn(0.25).play();
    activeActionRef.current = next;
  }, [action]);

  useEffect(() => {
    return () => {
      mixerRef.current?.stopAllAction();
      mixerRef.current = null;
      actionsMapRef.current = {};
      activeActionRef.current = null;
    };
  }, []);

  useFrame((_, rawDelta) => {
    if (!visible) return;
    const dt = Math.min(rawDelta, 0.05);
    mixerRef.current?.update(dt);
  });

  if (!visible) return null;

  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <GLBAsset
        url="/assets/3d/characters/driving_instructor.glb"
        castShadow={castShadow}
        onLoaded={(root, clips) => {
          const mixer = new THREE.AnimationMixer(root);
          const map: Record<string, THREE.AnimationAction> = {};
          for (const clip of clips) {
            map[clip.name] = mixer.clipAction(clip);
          }
          mixerRef.current = mixer;
          actionsMapRef.current = map;
          const initial = map[action] || map["Idle"];
          if (initial) {
            initial.reset().play();
            activeActionRef.current = initial;
          }
        }}
        fallback={
          <>
            <mesh position={[0, 0.45, 0]} castShadow={castShadow}>
              <boxGeometry args={[0.3, 0.88, 0.2]} />
              <meshStandardMaterial color="#1e293b" roughness={0.8} />
            </mesh>
            <mesh position={[0, 1.15, 0]} castShadow={castShadow}>
              <boxGeometry args={[0.4, 0.52, 0.24]} />
              <meshStandardMaterial color="#eab308" roughness={0.5} />
            </mesh>
            <mesh position={[0, 1.56, 0]} castShadow={castShadow}>
              <sphereGeometry args={[0.13, 10, 10]} />
              <meshStandardMaterial color="#c68b65" roughness={0.65} />
            </mesh>
          </>
        }
      />
    </group>
  );
}

export function PedestrianProp({
  position,
  rotationY = 0,
  mode = "idle",
  walkAxis = "z",
  walkSpan = 0,
  speed = 1.15,
  castShadow = true,
}: {
  position: [number, number, number];
  rotationY?: number;
  mode?: "idle" | "walk";
  walkAxis?: "x" | "z";
  walkSpan?: number;
  speed?: number;
  castShadow?: boolean;
}) {
  const groupRef = useRef<THREE.Group>(null);
  const mixerRef = useRef<THREE.AnimationMixer | null>(null);
  const actionsMapRef = useRef<Record<string, THREE.AnimationAction>>({});
  const phaseRef = useRef(0);

  useEffect(() => {
    const targetName = mode === "walk" ? "Walk" : "Idle";
    const next = actionsMapRef.current[targetName] || actionsMapRef.current["Idle"];
    if (!next) return;
    Object.values(actionsMapRef.current).forEach((a) => {
      if (a !== next) a.fadeOut(0.2);
    });
    next.reset().fadeIn(0.2).play();
  }, [mode]);

  useEffect(() => {
    return () => {
      mixerRef.current?.stopAllAction();
      mixerRef.current = null;
      actionsMapRef.current = {};
    };
  }, []);

  useFrame((_, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    mixerRef.current?.update(dt);

    if (mode === "walk" && walkSpan > 0 && groupRef.current) {
      phaseRef.current += dt * (speed / walkSpan);
      const wave = Math.sin(phaseRef.current);
      const dir = Math.cos(phaseRef.current) >= 0 ? 1 : -1;
      if (walkAxis === "x") {
        groupRef.current.position.x = position[0] + wave * walkSpan;
        groupRef.current.rotation.y = dir > 0 ? Math.PI / 2 : -Math.PI / 2;
      } else {
        groupRef.current.position.z = position[2] + wave * walkSpan;
        groupRef.current.rotation.y = dir > 0 ? 0 : Math.PI;
      }
    }
  });

  return (
    <group ref={groupRef} position={position} rotation={[0, rotationY, 0]}>
      <GLBAsset
        url="/assets/3d/characters/pedestrian.glb"
        castShadow={castShadow}
        onLoaded={(root, clips) => {
          const mixer = new THREE.AnimationMixer(root);
          const map: Record<string, THREE.AnimationAction> = {};
          for (const clip of clips) {
            map[clip.name] = mixer.clipAction(clip);
          }
          mixerRef.current = mixer;
          actionsMapRef.current = map;
          const initial = map[mode === "walk" ? "Walk" : "Idle"] || map["Idle"];
          initial?.reset().play();
        }}
        fallback={
          <>
            <mesh position={[0, 0.44, 0]} castShadow={castShadow}>
              <boxGeometry args={[0.28, 0.84, 0.18]} />
              <meshStandardMaterial color="#334155" roughness={0.85} />
            </mesh>
            <mesh position={[0, 1.12, 0]} castShadow={castShadow}>
              <boxGeometry args={[0.36, 0.5, 0.22]} />
              <meshStandardMaterial color="#0f766e" roughness={0.7} />
            </mesh>
            <mesh position={[0, 1.52, 0]} castShadow={castShadow}>
              <sphereGeometry args={[0.12, 10, 10]} />
              <meshStandardMaterial color="#c68b65" roughness={0.65} />
            </mesh>
          </>
        }
      />
    </group>
  );
}
