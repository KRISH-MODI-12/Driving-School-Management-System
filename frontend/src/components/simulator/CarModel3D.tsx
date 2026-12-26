import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { GLBAsset } from "./AssetLoader3D";

interface CarModel3DProps {
  carRef: React.RefObject<THREE.Group>;
  color?: string;
  braking?: boolean;
  reversing?: boolean;
  indicator?: "none" | "left" | "right" | "hazard";
  steerRef?: React.MutableRefObject<number>;
  speedRef?: React.MutableRefObject<number>;
  castShadow?: boolean;
  cockpitMode?: boolean;
}

export function CarModel3D({
  carRef,
  color = "#1d4ed8",
  braking = false,
  reversing = false,
  indicator = "none",
  steerRef,
  speedRef,
  castShadow = true,
  cockpitMode = false,
}: CarModel3DProps) {
  const flWheelPivot = useRef<THREE.Group>(null);
  const frWheelPivot = useRef<THREE.Group>(null);
  const steeringWheelRef = useRef<THREE.Group>(null);
  const wheelSpinRefs = useRef<(THREE.Group | null)[]>([null, null, null, null]);
  const blinkRef = useRef(0);
  const leftBlinkMat = useRef<THREE.MeshStandardMaterial>(null);
  const rightBlinkMat = useRef<THREE.MeshStandardMaterial>(null);

  const glbPartsRef = useRef<{
    wFL?: THREE.Object3D;
    wFR?: THREE.Object3D;
    wRL?: THREE.Object3D;
    wRR?: THREE.Object3D;
    steerWheel?: THREE.Object3D;
    body?: THREE.Object3D;
    roof?: THREE.Object3D;
    windows?: THREE.Object3D;
    brakeMat?: THREE.MeshStandardMaterial;
    revMat?: THREE.MeshStandardMaterial;
    indLMat?: THREE.MeshStandardMaterial;
    indRMat?: THREE.MeshStandardMaterial;
  }>({});

  useFrame((_, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    const steer = steerRef?.current ?? 0;
    const speed = speedRef?.current ?? 0;

    if (flWheelPivot.current) flWheelPivot.current.rotation.y = steer * 0.65;
    if (frWheelPivot.current) frWheelPivot.current.rotation.y = steer * 0.65;
    if (steeringWheelRef.current) steeringWheelRef.current.rotation.z = steer * 2.4;

    const spinDelta = -(speed * dt) / 0.34;
    for (const w of wheelSpinRefs.current) {
      if (w) w.rotation.x += spinDelta;
    }

    blinkRef.current += dt * 4.5;
    const blinkOn = Math.sin(blinkRef.current * Math.PI) > 0;
    const leftActive = (indicator === "left" || indicator === "hazard") && blinkOn;
    const rightActive = (indicator === "right" || indicator === "hazard") && blinkOn;
    if (leftBlinkMat.current) {
      leftBlinkMat.current.emissiveIntensity = leftActive ? 2.4 : 0.05;
    }
    if (rightBlinkMat.current) {
      rightBlinkMat.current.emissiveIntensity = rightActive ? 2.4 : 0.05;
    }

    // Animate loaded GLB nodes if present
    const gp = glbPartsRef.current;
    if (gp.wFL) {
      gp.wFL.rotation.y = steer * 0.65;
      gp.wFL.rotation.x += spinDelta;
    }
    if (gp.wFR) {
      gp.wFR.rotation.y = steer * 0.65;
      gp.wFR.rotation.x += spinDelta;
    }
    if (gp.wRL) gp.wRL.rotation.x += spinDelta;
    if (gp.wRR) gp.wRR.rotation.x += spinDelta;
    if (gp.steerWheel) gp.steerWheel.rotation.z = steer * 2.4;
    if (gp.roof) gp.roof.visible = !cockpitMode;
    if (gp.windows) gp.windows.visible = !cockpitMode;
    if (gp.brakeMat) gp.brakeMat.emissiveIntensity = braking ? 2.4 : 0.35;
    if (gp.revMat) gp.revMat.emissiveIntensity = reversing ? 1.8 : 0.1;
    if (gp.indLMat) gp.indLMat.emissiveIntensity = leftActive ? 2.4 : 0.05;
    if (gp.indRMat) gp.indRMat.emissiveIntensity = rightActive ? 2.4 : 0.05;
  });

  const wheelPositions: [number, number, number][] = [
    [-0.92, 0.34, -1.32],
    [0.92, 0.34, -1.32],
    [-0.92, 0.34, 1.32],
    [0.92, 0.34, 1.32],
  ];

  return (
    <group ref={carRef}>
      <GLBAsset
        url="/assets/3d/vehicles/indian_rhd_car.glb"
        castShadow={castShadow}
        onLoaded={(root) => {
          const cloneMat = (name: string) => {
            const obj = root.getObjectByName(name) as THREE.Mesh | undefined;
            if (!obj || !obj.material) return undefined;
            const cloned = (obj.material as THREE.MeshStandardMaterial).clone();
            obj.material = cloned;
            return cloned;
          };
          const wFL = root.getObjectByName("Wheel_FL");
          const wFR = root.getObjectByName("Wheel_FR");
          if (wFL) wFL.rotation.order = "YXZ";
          if (wFR) wFR.rotation.order = "YXZ";
          glbPartsRef.current = {
            wFL,
            wFR,
            wRL: root.getObjectByName("Wheel_RL"),
            wRR: root.getObjectByName("Wheel_RR"),
            steerWheel: root.getObjectByName("SteeringWheel"),
            body: root.getObjectByName("Body"),
            roof: root.getObjectByName("Roof"),
            windows: root.getObjectByName("Windows"),
            brakeMat: cloneMat("BrakeLights"),
            revMat: cloneMat("ReverseLights"),
            indLMat: cloneMat("Indicators_L"),
            indRMat: cloneMat("Indicators_R"),
          };
        }}
        fallback={
          <>
      {/* Lower chassis & skirts */}
      <mesh position={[0, 0.46, 0]} castShadow={castShadow} receiveShadow>
        <boxGeometry args={[1.9, 0.46, 4.3]} />
        <meshStandardMaterial color={color} metalness={0.5} roughness={0.26} />
      </mesh>
      {/* Front & Rear Bumpers */}
      <mesh position={[0, 0.32, -2.14]} castShadow={castShadow}>
        <boxGeometry args={[1.92, 0.22, 0.14]} />
        <meshStandardMaterial color="#0f172a" roughness={0.7} />
      </mesh>
      <mesh position={[0, 0.32, 2.14]} castShadow={castShadow}>
        <boxGeometry args={[1.92, 0.22, 0.14]} />
        <meshStandardMaterial color="#0f172a" roughness={0.7} />
      </mesh>
      {/* Hood */}
      <mesh position={[0, 0.72, -1.2]} rotation={[0.07, 0, 0]} castShadow={castShadow}>
        <boxGeometry args={[1.78, 0.14, 1.56]} />
        <meshStandardMaterial color={color} metalness={0.5} roughness={0.26} />
      </mesh>
      {/* Trunk */}
      <mesh position={[0, 0.74, 1.55]} castShadow={castShadow}>
        <boxGeometry args={[1.78, 0.16, 0.85]} />
        <meshStandardMaterial color={color} metalness={0.5} roughness={0.26} />
      </mesh>
      {/* Cabin Roof & Glasshouse (hidden in RHD cockpit mode to prevent roof occlusion) */}
      {!cockpitMode && (
        <>
          <mesh position={[0, 1.26, 0.22]} castShadow={castShadow}>
            <boxGeometry args={[1.52, 0.08, 1.96]} />
            <meshStandardMaterial color={color} metalness={0.5} roughness={0.26} />
          </mesh>
          <mesh position={[0, 0.99, 0.22]} castShadow={castShadow}>
            <boxGeometry args={[1.48, 0.48, 2.08]} />
            <meshStandardMaterial color="#0f172a" metalness={0.8} roughness={0.12} transparent opacity={0.78} />
          </mesh>
        </>
      )}
      {/* Windshield A-Pillars (visible in both exterior and cockpit views) */}
      <mesh position={[-0.72, 1.04, -0.7]} rotation={[0.35, 0, 0]}>
        <boxGeometry args={[0.07, 0.56, 0.08]} />
        <meshStandardMaterial color="#1e293b" />
      </mesh>
      <mesh position={[0.72, 1.04, -0.7]} rotation={[0.35, 0, 0]}>
        <boxGeometry args={[0.07, 0.56, 0.08]} />
        <meshStandardMaterial color="#1e293b" />
      </mesh>

      {/* Right-Hand-Drive (RHD) Interior Dashboard & Steering Wheel (x = +0.36) */}
      <mesh position={[0, 0.78, -0.58]}>
        <boxGeometry args={[1.42, 0.22, 0.32]} />
        <meshStandardMaterial color="#1e293b" roughness={0.8} />
      </mesh>
      {/* Instrument Cluster Glow */}
      <mesh position={[0.36, 0.84, -0.5]}>
        <boxGeometry args={[0.32, 0.1, 0.04]} />
        <meshStandardMaterial color="#0284c7" emissive="#38bdf8" emissiveIntensity={0.6} />
      </mesh>
      {/* RHD Steering Wheel */}
      <group position={[0.36, 0.86, -0.34]} rotation={[-0.35, 0, 0]} ref={steeringWheelRef}>
        <mesh>
          <torusGeometry args={[0.16, 0.025, 8, 20]} />
          <meshStandardMaterial color="#0f172a" roughness={0.6} />
        </mesh>
        <mesh>
          <boxGeometry args={[0.28, 0.03, 0.02]} />
          <meshStandardMaterial color="#334155" />
        </mesh>
      </group>
      {/* Interior Rear-View Mirror */}
      <mesh position={[0, 1.15, -0.45]}>
        <boxGeometry args={[0.22, 0.06, 0.04]} />
        <meshStandardMaterial color="#cbd5e1" metalness={0.9} roughness={0.1} />
      </mesh>

      {/* Exterior Side Mirrors */}
      <mesh position={[-0.98, 0.88, -0.58]} castShadow={castShadow}>
        <boxGeometry args={[0.2, 0.11, 0.14]} />
        <meshStandardMaterial color="#1e293b" />
      </mesh>
      <mesh position={[0.98, 0.88, -0.58]} castShadow={castShadow}>
        <boxGeometry args={[0.2, 0.11, 0.14]} />
        <meshStandardMaterial color="#1e293b" />
      </mesh>

      {/* Front Grille, Plate & Headlights */}
      <mesh position={[0, 0.46, -2.16]}>
        <boxGeometry args={[0.95, 0.22, 0.04]} />
        <meshStandardMaterial color="#0f172a" />
      </mesh>
      <mesh position={[0, 0.34, -2.22]}>
        <boxGeometry args={[0.48, 0.11, 0.02]} />
        <meshStandardMaterial color="#f8fafc" />
      </mesh>
      <mesh position={[-0.68, 0.54, -2.16]}>
        <boxGeometry args={[0.32, 0.14, 0.04]} />
        <meshStandardMaterial color="#fef08a" emissive="#fef08a" emissiveIntensity={0.95} />
      </mesh>
      <mesh position={[0.68, 0.54, -2.16]}>
        <boxGeometry args={[0.32, 0.14, 0.04]} />
        <meshStandardMaterial color="#fef08a" emissive="#fef08a" emissiveIntensity={0.95} />
      </mesh>

      {/* Rear Brake Lights, Reverse Lights, Plate */}
      <mesh position={[0, 0.35, 2.22]}>
        <boxGeometry args={[0.48, 0.11, 0.02]} />
        <meshStandardMaterial color="#f8fafc" />
      </mesh>
      <mesh position={[-0.68, 0.56, 2.16]}>
        <boxGeometry args={[0.34, 0.14, 0.04]} />
        <meshStandardMaterial color="#dc2626" emissive="#ef4444" emissiveIntensity={braking ? 2.5 : 0.35} />
      </mesh>
      <mesh position={[0.68, 0.56, 2.16]}>
        <boxGeometry args={[0.34, 0.14, 0.04]} />
        <meshStandardMaterial color="#dc2626" emissive="#ef4444" emissiveIntensity={braking ? 2.5 : 0.35} />
      </mesh>
      <mesh position={[-0.36, 0.54, 2.16]}>
        <boxGeometry args={[0.18, 0.1, 0.04]} />
        <meshStandardMaterial color="#f8fafc" emissive="#ffffff" emissiveIntensity={reversing ? 1.8 : 0.05} />
      </mesh>
      <mesh position={[0.36, 0.54, 2.16]}>
        <boxGeometry args={[0.18, 0.1, 0.04]} />
        <meshStandardMaterial color="#f8fafc" emissive="#ffffff" emissiveIntensity={reversing ? 1.8 : 0.05} />
      </mesh>

      {/* Indicator Blinkers (Front & Rear) */}
      <mesh position={[-0.88, 0.54, -2.16]}>
        <boxGeometry args={[0.12, 0.1, 0.05]} />
        <meshStandardMaterial ref={leftBlinkMat} color="#f59e0b" emissive="#f59e0b" emissiveIntensity={0.05} />
      </mesh>
      <mesh position={[0.88, 0.54, -2.16]}>
        <boxGeometry args={[0.12, 0.1, 0.05]} />
        <meshStandardMaterial ref={rightBlinkMat} color="#f59e0b" emissive="#f59e0b" emissiveIntensity={0.05} />
      </mesh>

      {/* Driving School Roof "L" Board */}
      {!cockpitMode && (
        <mesh position={[0, 1.37, 0.1]} castShadow={castShadow}>
          <boxGeometry args={[0.56, 0.16, 0.22]} />
          <meshStandardMaterial color="#fef08a" />
        </mesh>
      )}

      {/* 4 Articulated Wheels */}
      {wheelPositions.map(([wx, wy, wz], idx) => {
        const isFront = idx < 2;
        return (
          <group
            key={idx}
            position={[wx, wy, wz]}
            ref={isFront ? (idx === 0 ? flWheelPivot : frWheelPivot) : undefined}
          >
            <group
              ref={(el) => {
                wheelSpinRefs.current[idx] = el;
              }}
            >
              <mesh rotation={[0, 0, Math.PI / 2]} castShadow={castShadow}>
                <cylinderGeometry args={[0.34, 0.34, 0.25, 20]} />
                <meshStandardMaterial color="#0f172a" roughness={0.85} />
              </mesh>
              <mesh rotation={[0, 0, Math.PI / 2]}>
                <cylinderGeometry args={[0.21, 0.21, 0.26, 12]} />
                <meshStandardMaterial color="#e2e8f0" metalness={0.75} roughness={0.22} />
              </mesh>
            </group>
          </group>
        );
      })}
          </>
        }
      />
    </group>
  );
}

export function StaticPropCar({
  position,
  rotationY = 0,
  color = "#64748b",
}: {
  position: [number, number, number];
  rotationY?: number;
  color?: string;
}) {
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <mesh position={[0, 0.48, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.88, 0.48, 4.2]} />
        <meshStandardMaterial color={color} metalness={0.4} roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.98, 0.2]} castShadow>
        <boxGeometry args={[1.48, 0.48, 2.0]} />
        <meshStandardMaterial color="#0f172a" metalness={0.7} roughness={0.18} />
      </mesh>
      {[
        [-0.9, 0.32, -1.25],
        [0.9, 0.32, -1.25],
        [-0.9, 0.32, 1.25],
        [0.9, 0.32, 1.25],
      ].map(([wx, wy, wz], idx) => (
        <mesh key={idx} position={[wx, wy, wz]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.32, 0.32, 0.22, 14]} />
          <meshStandardMaterial color="#0f172a" />
        </mesh>
      ))}
    </group>
  );
}

export function AutoRickshawProp({
  position,
  rotationY = 0,
}: {
  position: [number, number, number];
  rotationY?: number;
}) {
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <GLBAsset
        url="/assets/3d/vehicles/auto_rickshaw.glb"
        fallback={
          <>
            {/* Green lower body */}
            <mesh position={[0, 0.55, 0.1]} castShadow>
              <boxGeometry args={[1.35, 0.65, 2.4]} />
              <meshStandardMaterial color="#16a34a" roughness={0.5} />
            </mesh>
            {/* Yellow canopy */}
            <mesh position={[0, 1.22, 0.15]} castShadow>
              <boxGeometry args={[1.32, 0.72, 2.1]} />
              <meshStandardMaterial color="#facc15" roughness={0.6} />
            </mesh>
            {/* 3 wheels */}
            {[
              [0, 0.24, -0.95],
              [-0.65, 0.24, 0.85],
              [0.65, 0.24, 0.85],
            ].map(([wx, wy, wz], idx) => (
              <mesh key={idx} position={[wx, wy, wz]} rotation={[0, 0, Math.PI / 2]}>
                <cylinderGeometry args={[0.24, 0.24, 0.16, 12]} />
                <meshStandardMaterial color="#0f172a" />
              </mesh>
            ))}
          </>
        }
      />
    </group>
  );
}

export function ScooterProp({
  position,
  rotationY = 0,
}: {
  position: [number, number, number];
  rotationY?: number;
}) {
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <GLBAsset
        url="/assets/3d/vehicles/indian_scooter.glb"
        fallback={
          <>
            <mesh position={[0, 0.55, 0]} castShadow>
              <boxGeometry args={[0.42, 0.45, 1.5]} />
              <meshStandardMaterial color="#e11d48" metalness={0.35} roughness={0.4} />
            </mesh>
            <mesh position={[0, 0.92, -0.5]} castShadow>
              <boxGeometry args={[0.55, 0.45, 0.2]} />
              <meshStandardMaterial color="#1e293b" />
            </mesh>
            <mesh position={[0, 0.22, -0.55]} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[0.22, 0.22, 0.12, 12]} />
              <meshStandardMaterial color="#0f172a" />
            </mesh>
            <mesh position={[0, 0.22, 0.55]} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[0.22, 0.22, 0.12, 12]} />
              <meshStandardMaterial color="#0f172a" />
            </mesh>
          </>
        }
      />
    </group>
  );
}

export function MotorcycleProp({
  position,
  rotationY = 0,
  speed = 0,
}: {
  position: [number, number, number];
  rotationY?: number;
  speed?: number;
}) {
  const wheelsRef = useRef<(THREE.Object3D | undefined)[]>([]);
  useFrame((_, dt) => {
    if (speed === 0) return;
    const spinDelta = -(speed * dt) / 0.28;
    for (const w of wheelsRef.current) {
      if (w) w.rotation.x += spinDelta;
    }
  });

  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <GLBAsset
        url="/assets/3d/vehicles/motorcycle.glb"
        onLoaded={(root) => {
          wheelsRef.current = [
            root.getObjectByName("Wheel_F"),
            root.getObjectByName("Wheel_R"),
          ];
        }}
        fallback={
          <>
            <mesh position={[0, 0.68, -0.15]} castShadow>
              <boxGeometry args={[0.32, 0.34, 0.95]} />
              <meshStandardMaterial color="#1d4ed8" metalness={0.45} roughness={0.35} />
            </mesh>
            <mesh position={[0, 0.72, 0.38]} castShadow>
              <boxGeometry args={[0.28, 0.14, 0.62]} />
              <meshStandardMaterial color="#111827" roughness={0.85} />
            </mesh>
            <mesh position={[0, 0.96, -0.5]} castShadow>
              <boxGeometry args={[0.68, 0.08, 0.12]} />
              <meshStandardMaterial color="#334155" metalness={0.6} roughness={0.35} />
            </mesh>
            <mesh position={[0, 0.28, -0.68]} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[0.28, 0.28, 0.12, 14]} />
              <meshStandardMaterial color="#0f172a" />
            </mesh>
            <mesh position={[0, 0.28, 0.68]} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[0.28, 0.28, 0.12, 14]} />
              <meshStandardMaterial color="#0f172a" />
            </mesh>
          </>
        }
      />
    </group>
  );
}

export function CityBusProp({
  position,
  rotationY = 0,
  speed = 0,
}: {
  position: [number, number, number];
  rotationY?: number;
  speed?: number;
}) {
  const wheelsRef = useRef<(THREE.Object3D | undefined)[]>([]);
  useFrame((_, dt) => {
    if (speed === 0) return;
    const spinDelta = -(speed * dt) / 0.48;
    for (const w of wheelsRef.current) {
      if (w) w.rotation.x += spinDelta;
    }
  });

  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <GLBAsset
        url="/assets/3d/vehicles/city_bus.glb"
        onLoaded={(root) => {
          wheelsRef.current = [
            root.getObjectByName("Wheel_FL"),
            root.getObjectByName("Wheel_FR"),
            root.getObjectByName("Wheel_RL"),
            root.getObjectByName("Wheel_RR"),
          ];
        }}
        fallback={
          <>
            <mesh position={[0, 1.82, 0]} castShadow receiveShadow>
              <boxGeometry args={[2.44, 2.8, 9.1]} />
              <meshStandardMaterial color="#dc2626" metalness={0.25} roughness={0.45} />
            </mesh>
            <mesh position={[0, 2.08, 0]}>
              <boxGeometry args={[2.46, 0.95, 8.6]} />
              <meshStandardMaterial color="#0f172a" metalness={0.6} roughness={0.2} />
            </mesh>
            {[
              [-1.14, 0.48, -2.85],
              [1.14, 0.48, -2.85],
              [-1.14, 0.48, 2.55],
              [1.14, 0.48, 2.55],
            ].map(([wx, wy, wz], idx) => (
              <mesh key={idx} position={[wx, wy, wz]} rotation={[0, 0, Math.PI / 2]}>
                <cylinderGeometry args={[0.48, 0.48, 0.26, 14]} />
                <meshStandardMaterial color="#0f172a" />
              </mesh>
            ))}
          </>
        }
      />
    </group>
  );
}
