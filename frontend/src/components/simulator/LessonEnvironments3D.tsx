import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import {
  AutoRickshawProp,
  CityBusProp,
  MotorcycleProp,
  ScooterProp,
  StaticPropCar,
} from "./CarModel3D";
import {
  DrivingInstructorProp,
  type InstructorAction,
  PedestrianProp,
} from "./CharacterProps3D";

export interface ObstacleBox {
  x: number;
  z: number;
  halfW: number;
  halfL: number;
  label: string;
}

export const HILL_START_Z = -6;
export const HILL_END_Z = -26;
export const HILL_GRADE = 0.16;

export function getHillHeight(scenario: string, z: number): number {
  if (scenario !== "hill_start") return 0;
  if (z >= HILL_START_Z) return 0;
  if (z <= HILL_END_Z) return (HILL_START_Z - HILL_END_Z) * HILL_GRADE;
  return (HILL_START_Z - z) * HILL_GRADE;
}

export function getHillPitch(scenario: string, z: number): number {
  if (scenario !== "hill_start") return 0;
  if (z < HILL_START_Z && z > HILL_END_Z) return Math.atan(HILL_GRADE);
  return 0;
}

export function getScenarioObstacles(scenario: string): ObstacleBox[] {
  if (scenario === "basic_controls") {
    return [
      { x: -2.0, z: -12, halfW: 0.45, halfL: 0.45, label: "Hit chicane cone 1" },
      { x: 1.4, z: -20, halfW: 0.45, halfL: 0.45, label: "Hit chicane cone 2" },
      { x: -1.8, z: -28, halfW: 0.45, halfL: 0.45, label: "Hit chicane cone 3" },
    ];
  }
  if (scenario === "parallel_parking") {
    return [
      { x: -3.1, z: -13.5, halfW: 0.95, halfL: 2.1, label: "Collided with front parked car" },
      { x: -3.1, z: -29.5, halfW: 0.95, halfL: 2.1, label: "Collided with rear parked car" },
    ];
  }
  if (scenario === "reverse_parking") {
    return [
      { x: -4.2, z: -17.5, halfW: 2.1, halfL: 0.95, label: "Collided with left parked car" },
      { x: -4.2, z: -26.5, halfW: 2.1, halfL: 0.95, label: "Collided with right parked car" },
      { x: -6.8, z: -22.0, halfW: 0.35, halfL: 2.2, label: "Hit rear bay barrier" },
    ];
  }
  if (scenario === "roundabouts") {
    return [{ x: 0, z: -24, halfW: 3.8, halfL: 3.8, label: "Drove onto roundabout central island" }];
  }
  if (scenario === "lane_discipline") {
    return [
      { x: -2.6, z: -20, halfW: 0.45, halfL: 0.95, label: "Too close to left-lane scooter" },
      { x: -2.5, z: -34, halfW: 0.45, halfL: 1.0, label: "Too close to left-lane motorcycle" },
      { x: 2.4, z: -28, halfW: 1.3, halfL: 4.65, label: "Strayed into oncoming city bus" },
    ];
  }
  if (scenario === "overtaking_and_lane_changing") {
    return [
      { x: -2.3, z: -24, halfW: 0.78, halfL: 1.35, label: "Collided with slow auto-rickshaw" },
    ];
  }
  return [];
}

function makeAsphaltTexture(lowGraphics: boolean): THREE.CanvasTexture {
  const size = lowGraphics ? 256 : 512;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#1f2937";
    ctx.fillRect(0, 0, size, size);

    // Subtle longitudinal tire wear bands in left & right lanes
    const bandPositions = [0.24, 0.34, 0.66, 0.76];
    for (const bx of bandPositions) {
      const grad = ctx.createLinearGradient(bx * size - 18, 0, bx * size + 18, 0);
      grad.addColorStop(0, "rgba(15,23,42,0)");
      grad.addColorStop(0.5, "rgba(15,23,42,0.22)");
      grad.addColorStop(1, "rgba(15,23,42,0)");
      ctx.fillStyle = grad;
      ctx.fillRect(bx * size - 18, 0, 36, size);
    }

    // Aggregate speckle
    const specks = lowGraphics ? 1800 : 5500;
    for (let i = 0; i < specks; i++) {
      const light = i % 3 === 0;
      ctx.fillStyle = light ? "rgba(226,232,240,0.055)" : "rgba(2,6,23,0.14)";
      ctx.fillRect(Math.random() * size, Math.random() * size, 2, 2);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 24);
  tex.anisotropy = lowGraphics ? 1 : 4;
  return tex;
}

function makeSidewalkTexture(lowGraphics: boolean): THREE.CanvasTexture {
  const size = lowGraphics ? 128 : 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#94a3b8";
    ctx.fillRect(0, 0, size, size);
    ctx.strokeStyle = "rgba(51,65,85,0.28)";
    ctx.lineWidth = 2;
    const step = size / 4;
    for (let x = 0; x <= size; x += step) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, size);
      ctx.stroke();
    }
    for (let y = 0; y <= size; y += step) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(size, y);
      ctx.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 50);
  return tex;
}

function makeBuildingFacadeTexture(baseColor: string, shopColor: string): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = baseColor;
    ctx.fillRect(0, 0, 256, 256);

    // Upper floor windows (3 rows x 3 cols)
    for (let row = 0; row < 3; row++) {
      for (let col = 0; col < 3; col++) {
        const wx = 24 + col * 76;
        const wy = 22 + row * 52;
        ctx.fillStyle = "#1e293b";
        ctx.fillRect(wx, wy, 48, 32);
        ctx.fillStyle = "#7dd3fc";
        ctx.fillRect(wx + 4, wy + 4, 18, 24);
        ctx.fillRect(wx + 26, wy + 4, 18, 24);
        // Balcony ledge
        ctx.fillStyle = "#cbd5e1";
        ctx.fillRect(wx - 4, wy + 32, 56, 5);
      }
    }

    // Ground floor Indian shopfront band
    ctx.fillStyle = shopColor;
    ctx.fillRect(0, 184, 256, 22);
    ctx.fillStyle = "#334155";
    ctx.fillRect(16, 208, 102, 48);
    ctx.fillRect(138, 208, 102, 48);
    // Rolling shutter ribs
    ctx.strokeStyle = "#64748b";
    ctx.lineWidth = 2;
    for (let sy = 214; sy < 254; sy += 6) {
      ctx.beginPath();
      ctx.moveTo(18, sy);
      ctx.lineTo(116, sy);
      ctx.moveTo(140, sy);
      ctx.lineTo(238, sy);
      ctx.stroke();
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeRoadSignTexture(kind: "speed" | "keep_left" | "no_overtake" | "hill" | "roundabout"): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 128;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 128, 128);
    if (kind === "keep_left") {
      ctx.fillStyle = "#2563eb";
      ctx.beginPath();
      ctx.arc(64, 64, 60, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.arc(64, 64, 54, 0, Math.PI * 2);
      ctx.stroke();
      // Down-left arrow
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.moveTo(82, 38);
      ctx.lineTo(44, 76);
      ctx.lineTo(36, 68);
      ctx.lineTo(36, 92);
      ctx.lineTo(60, 92);
      ctx.lineTo(52, 84);
      ctx.lineTo(90, 46);
      ctx.closePath();
      ctx.fill();
    } else if (kind === "no_overtake" || kind === "speed") {
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.arc(64, 64, 60, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#dc2626";
      ctx.lineWidth = 12;
      ctx.beginPath();
      ctx.arc(64, 64, 52, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = "#0f172a";
      ctx.font = "bold 40px sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(kind === "speed" ? "40" : "NO", 64, 66);
      if (kind === "no_overtake") {
        ctx.strokeStyle = "#dc2626";
        ctx.lineWidth = 8;
        ctx.beginPath();
        ctx.moveTo(28, 100);
        ctx.lineTo(100, 28);
        ctx.stroke();
      }
    } else {
      // Warning triangle (hill / roundabout)
      ctx.fillStyle = "#facc15";
      ctx.beginPath();
      ctx.moveTo(64, 10);
      ctx.lineTo(118, 112);
      ctx.lineTo(10, 112);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = "#dc2626";
      ctx.lineWidth = 10;
      ctx.stroke();
      ctx.fillStyle = "#0f172a";
      ctx.font = "bold 32px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(kind === "hill" ? "16%" : "O", 64, 92);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function InstancedCenterDashes({
  count = 16,
  startZ = 4,
  stepZ = 8,
  color = "#f8fafc",
}: {
  count?: number;
  startZ?: number;
  stepZ?: number;
  color?: string;
}) {
  const ref = useRef<THREE.InstancedMesh>(null);
  useEffect(() => {
    if (!ref.current) return;
    const dummy = new THREE.Object3D();
    for (let i = 0; i < count; i++) {
      dummy.position.set(0, 0.016, startZ - i * stepZ);
      dummy.rotation.set(-Math.PI / 2, 0, 0);
      dummy.updateMatrix();
      ref.current.setMatrixAt(i, dummy.matrix);
    }
    ref.current.instanceMatrix.needsUpdate = true;
  }, [count, startZ, stepZ]);

  return (
    <instancedMesh ref={ref} args={[undefined, undefined, count]}>
      <planeGeometry args={[0.18, 3.6]} />
      <meshStandardMaterial color={color} roughness={0.6} />
    </instancedMesh>
  );
}

function InstancedCurbs({
  halfWidth,
  startZ = 30,
  endZ = -96,
}: {
  halfWidth: number;
  startZ?: number;
  endZ?: number;
}) {
  const blockLen = 2.0;
  const perSide = Math.floor((startZ - endZ) / blockLen);
  const total = perSide * 2;
  const whiteRef = useRef<THREE.InstancedMesh>(null);
  const blackRef = useRef<THREE.InstancedMesh>(null);

  useEffect(() => {
    if (!whiteRef.current || !blackRef.current) return;
    const dummy = new THREE.Object3D();
    let wi = 0;
    let bi = 0;
    for (let side of [-1, 1]) {
      for (let i = 0; i < perSide; i++) {
        const z = startZ - i * blockLen - blockLen * 0.5;
        dummy.position.set(side * (halfWidth + 0.14), 0.09, z);
        dummy.rotation.set(0, 0, 0);
        dummy.updateMatrix();
        if (i % 2 === 0) {
          whiteRef.current.setMatrixAt(wi++, dummy.matrix);
        } else {
          blackRef.current.setMatrixAt(bi++, dummy.matrix);
        }
      }
    }
    whiteRef.current.count = wi;
    blackRef.current.count = bi;
    whiteRef.current.instanceMatrix.needsUpdate = true;
    blackRef.current.instanceMatrix.needsUpdate = true;
  }, [halfWidth, perSide, startZ]);

  return (
    <>
      <instancedMesh ref={whiteRef} args={[undefined, undefined, total]}>
        <boxGeometry args={[0.26, 0.18, blockLen - 0.04]} />
        <meshStandardMaterial color="#f1f5f9" roughness={0.75} />
      </instancedMesh>
      <instancedMesh ref={blackRef} args={[undefined, undefined, total]}>
        <boxGeometry args={[0.26, 0.18, blockLen - 0.04]} />
        <meshStandardMaterial color="#1e293b" roughness={0.85} />
      </instancedMesh>
    </>
  );
}

function TreeProp({ position, scale = 1 }: { position: [number, number, number]; scale?: number }) {
  return (
    <group position={position} scale={scale}>
      <mesh position={[0, 1.15, 0]} castShadow>
        <cylinderGeometry args={[0.17, 0.25, 2.3, 7]} />
        <meshStandardMaterial color="#78350f" roughness={0.92} />
      </mesh>
      <mesh position={[0, 2.75, 0]} castShadow>
        <dodecahedronGeometry args={[1.3, 1]} />
        <meshStandardMaterial color="#15803d" roughness={0.88} />
      </mesh>
      <mesh position={[0.65, 2.35, 0.35]}>
        <dodecahedronGeometry args={[0.85, 0]} />
        <meshStandardMaterial color="#166534" roughness={0.9} />
      </mesh>
      <mesh position={[-0.6, 2.45, -0.3]}>
        <dodecahedronGeometry args={[0.8, 0]} />
        <meshStandardMaterial color="#22c55e" roughness={0.88} />
      </mesh>
    </group>
  );
}

function IndianBuildingProp({
  position,
  size,
  color,
  shopColor = "#0284c7",
}: {
  position: [number, number, number];
  size: [number, number, number];
  color: string;
  shopColor?: string;
}) {
  const facadeTex = useMemo(() => makeBuildingFacadeTexture(color, shopColor), [color, shopColor]);
  return (
    <group position={position}>
      <mesh position={[0, size[1] / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={size} />
        <meshStandardMaterial map={facadeTex} roughness={0.82} />
      </mesh>
      {/* Roof parapet & overhead Sintex-style water tank */}
      <mesh position={[0, size[1] + 0.16, 0]}>
        <boxGeometry args={[size[0] + 0.24, 0.32, size[2] + 0.24]} />
        <meshStandardMaterial color="#cbd5e1" roughness={0.9} />
      </mesh>
      <mesh position={[size[0] * 0.22, size[1] + 0.82, 0]} castShadow>
        <cylinderGeometry args={[0.45, 0.45, 1.0, 10]} />
        <meshStandardMaterial color="#0f172a" roughness={0.45} />
      </mesh>
      {/* Ground-floor shop awning */}
      <mesh position={[0, 2.25, 0]}>
        <boxGeometry args={[size[0] + 0.55, 0.14, size[2] + 0.55]} />
        <meshStandardMaterial color={shopColor} roughness={0.55} />
      </mesh>
    </group>
  );
}

function IndianRoadSign({
  position,
  kind,
}: {
  position: [number, number, number];
  kind: "speed" | "keep_left" | "no_overtake" | "hill" | "roundabout";
}) {
  const tex = useMemo(() => makeRoadSignTexture(kind), [kind]);
  return (
    <group position={position}>
      <mesh position={[0, 1.35, 0]}>
        <cylinderGeometry args={[0.045, 0.055, 2.7, 6]} />
        <meshStandardMaterial color="#64748b" metalness={0.55} roughness={0.4} />
      </mesh>
      <mesh position={[0, 2.65, 0.03]}>
        <planeGeometry args={[0.78, 0.78]} />
        <meshStandardMaterial map={tex} transparent roughness={0.4} />
      </mesh>
      <mesh position={[0, 2.65, -0.01]}>
        <cylinderGeometry args={[0.41, 0.41, 0.04, 16]} />
        <meshStandardMaterial color="#475569" metalness={0.4} />
      </mesh>
    </group>
  );
}

function StreetLamp({ position, inwardDir = 1 }: { position: [number, number, number]; inwardDir?: number }) {
  return (
    <group position={position}>
      <mesh position={[0, 2.45, 0]}>
        <cylinderGeometry args={[0.065, 0.1, 4.9, 6]} />
        <meshStandardMaterial color="#475569" metalness={0.55} />
      </mesh>
      <mesh position={[inwardDir * 0.45, 4.82, 0]} rotation={[0, 0, inwardDir * -0.15]}>
        <boxGeometry args={[0.95, 0.08, 0.08]} />
        <meshStandardMaterial color="#64748b" metalness={0.55} />
      </mesh>
      <mesh position={[inwardDir * 0.88, 4.72, 0]}>
        <boxGeometry args={[0.38, 0.1, 0.22]} />
        <meshStandardMaterial color="#fef9c3" emissive="#fde047" emissiveIntensity={0.7} />
      </mesh>
    </group>
  );
}

function RoundaboutTrafficClockwise({ lowGraphics }: { lowGraphics: boolean }) {
  const car1Ref = useRef<THREE.Group>(null);
  const autoRef = useRef<THREE.Group>(null);
  const angleRef = useRef(0);

  useFrame((_, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    angleRef.current -= dt * 0.42; // clockwise LHT
    const r = 7.4;
    if (car1Ref.current) {
      const a1 = angleRef.current;
      car1Ref.current.position.set(Math.cos(a1) * r, 0, -24 + Math.sin(a1) * r);
      car1Ref.current.rotation.y = -a1 + Math.PI;
    }
    if (autoRef.current) {
      const a2 = angleRef.current + Math.PI;
      autoRef.current.position.set(Math.cos(a2) * r, 0, -24 + Math.sin(a2) * r);
      autoRef.current.rotation.y = -a2 + Math.PI;
    }
  });

  return (
    <>
      <group ref={car1Ref}>
        <StaticPropCar position={[0, 0, 0]} color={lowGraphics ? "#ef4444" : "#dc2626"} />
      </group>
      <group ref={autoRef}>
        <AutoRickshawProp position={[0, 0, 0]} />
      </group>
    </>
  );
}

function OncomingOvertakeTraffic({
  oncomingZRef,
}: {
  oncomingZRef?: React.MutableRefObject<number>;
}) {
  const carRef = useRef<THREE.Group>(null);

  useFrame((_, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    if (!oncomingZRef) return;
    oncomingZRef.current += dt * 7.5;
    if (oncomingZRef.current > 12) oncomingZRef.current = -72;
    if (carRef.current) {
      carRef.current.position.set(2.3, 0, oncomingZRef.current);
    }
  });

  return (
    <group ref={carRef} position={[2.3, 0, -60]}>
      <StaticPropCar position={[0, 0, 0]} rotationY={Math.PI} color="#dc2626" />
    </group>
  );
}

export function LessonEnvironments3D({
  scenario,
  signalPhase,
  lowGraphics,
  oncomingZRef,
  viewMode = "learn",
  cockpitMode = false,
}: {
  scenario: string;
  signalPhase: "red" | "yellow" | "green";
  lowGraphics: boolean;
  oncomingZRef?: React.MutableRefObject<number>;
  viewMode?: "learn" | "demo" | "practice" | "guide";
  cockpitMode?: boolean;
}) {
  const asphaltTex = useMemo(() => makeAsphaltTexture(lowGraphics), [lowGraphics]);
  const sidewalkTex = useMemo(() => makeSidewalkTexture(lowGraphics), [lowGraphics]);
  const obstacles = useMemo(() => getScenarioObstacles(scenario), [scenario]);

  const isMultiLane = scenario === "lane_discipline";
  const isProvingPad = scenario === "clutch_and_gears";
  const roadWidth = isProvingPad ? 18.0 : isMultiLane ? 13.6 : 11.2;
  const halfRoad = roadWidth / 2;

  const instructorAction: InstructorAction =
    viewMode === "practice"
      ? "Idle"
      : scenario === "basic_controls"
        ? viewMode === "demo"
          ? "Demonstrate"
          : "ExplainControls"
        : scenario === "traffic_signals" || scenario === "lane_discipline" || scenario === "roundabouts"
          ? "Point"
          : "Talk";

  const showInstructor =
    !cockpitMode &&
    (viewMode === "learn" || viewMode === "guide" || viewMode === "demo" || scenario === "basic_controls");

  const instructorX = -(halfRoad + 0.75);

  return (
    <>
      {/* Sky, Atmospheric Fog & Warm Indian Daylight */}
      <color attach="background" args={["#bae6fd"]} />
      <fog attach="fog" args={["#dbeafe", 48, 140]} />
      <hemisphereLight args={["#e0f2fe", "#3f6212", 0.6]} />
      <ambientLight intensity={0.42} />
      <directionalLight
        position={[24, 34, 18]}
        color="#fffbeb"
        intensity={1.38}
        castShadow={!lowGraphics}
        shadow-mapSize-width={lowGraphics ? 512 : 1024}
        shadow-mapSize-height={lowGraphics ? 512 : 1024}
        shadow-camera-left={-32}
        shadow-camera-right={32}
        shadow-camera-top={32}
        shadow-camera-bottom={-52}
      />

      {/* Base Terrain */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.06, -34]} receiveShadow>
        <planeGeometry args={[160, 200]} />
        <meshStandardMaterial color="#4d7c0f" roughness={0.96} />
      </mesh>

      {scenario === "roundabouts" ? (
        <>
          {/* 4-Way Converging Asphalt Approaches + Paved Shoulders */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -24]} receiveShadow>
            <planeGeometry args={[10.8, 110]} />
            <meshStandardMaterial map={asphaltTex} roughness={0.85} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -24]} receiveShadow>
            <planeGeometry args={[110, 10.8]} />
            <meshStandardMaterial map={asphaltTex} roughness={0.85} />
          </mesh>
          {/* Circular Asphalt Ring + Outer Apron */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.012, -24]} receiveShadow>
            <ringGeometry args={[4.2, 11.6, 48]} />
            <meshStandardMaterial color="#1f2937" roughness={0.85} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.016, -24]}>
            <ringGeometry args={[11.4, 11.65, 48]} />
            <meshStandardMaterial color="#facc15" />
          </mesh>
          {/* Central Raised Stone-Curbed Island */}
          <mesh position={[0, 0.25, -24]} receiveShadow castShadow>
            <cylinderGeometry args={[4.15, 4.3, 0.5, 32]} />
            <meshStandardMaterial color="#94a3b8" roughness={0.85} />
          </mesh>
          <mesh position={[0, 0.51, -24]} receiveShadow>
            <cylinderGeometry args={[3.7, 3.7, 0.08, 32]} />
            <meshStandardMaterial color="#15803d" roughness={0.95} />
          </mesh>
          {/* Yield Stop Bar at Entry */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-2.6, 0.02, -11.8]}>
            <planeGeometry args={[4.8, 0.45]} />
            <meshStandardMaterial color="#f8fafc" />
          </mesh>
          <TreeProp position={[0, 0.5, -24]} scale={1.15} />
          <IndianRoadSign position={[-6.4, 0, -10]} kind="roundabout" />
          <RoundaboutTrafficClockwise lowGraphics={lowGraphics} />
          <PedestrianProp
            position={[-7.2, 0, -13.5]}
            rotationY={Math.PI * 0.25}
            mode="idle"
            castShadow={!lowGraphics}
          />
          <PedestrianProp
            position={[7.2, 0, -14]}
            mode="walk"
            walkAxis="z"
            walkSpan={3.5}
            castShadow={!lowGraphics}
          />
        </>
      ) : scenario === "hill_start" ? (
        <>
          {/* Flat Base Approach */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 1]} receiveShadow>
            <planeGeometry args={[11.2, 14]} />
            <meshStandardMaterial map={asphaltTex} roughness={0.85} />
          </mesh>
          {/* 16% Inclined Asphalt Ramp */}
          <mesh
            position={[0, (HILL_START_Z - HILL_END_Z) * HILL_GRADE * 0.5, (HILL_START_Z + HILL_END_Z) / 2]}
            rotation={[-Math.PI / 2 + Math.atan(HILL_GRADE), 0, 0]}
            receiveShadow
          >
            <planeGeometry
              args={[11.2, Math.hypot(HILL_START_Z - HILL_END_Z, (HILL_START_Z - HILL_END_Z) * HILL_GRADE)]}
            />
            <meshStandardMaterial color="#1f2937" roughness={0.85} />
          </mesh>
          {/* Flanking Concrete Retaining Embankments & Guardrails */}
          {[-5.9, 5.9].map((gx, gi) => (
            <mesh
              key={gi}
              position={[gx, (HILL_START_Z - HILL_END_Z) * HILL_GRADE * 0.5 + 0.35, (HILL_START_Z + HILL_END_Z) / 2]}
              rotation={[Math.atan(HILL_GRADE), 0, 0]}
              castShadow
            >
              <boxGeometry args={[0.45, 0.85, Math.hypot(HILL_START_Z - HILL_END_Z, (HILL_START_Z - HILL_END_Z) * HILL_GRADE)]} />
              <meshStandardMaterial color="#cbd5e1" roughness={0.85} />
            </mesh>
          ))}
          {/* Hill Stop Line */}
          <mesh position={[0, 1.0, -12]} rotation={[-Math.PI / 2 + Math.atan(HILL_GRADE), 0, 0]}>
            <planeGeometry args={[10, 0.5]} />
            <meshStandardMaterial color="#facc15" />
          </mesh>
          {/* Upper Plateau */}
          <mesh
            rotation={[-Math.PI / 2, 0, 0]}
            position={[0, (HILL_START_Z - HILL_END_Z) * HILL_GRADE, -36]}
            receiveShadow
          >
            <planeGeometry args={[11.2, 20]} />
            <meshStandardMaterial color="#1f2937" roughness={0.85} />
          </mesh>
          <IndianRoadSign position={[-6.2, 0, -4]} kind="hill" />
        </>
      ) : (
        <>
          {/* Road Shoulders */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, -34]} receiveShadow>
            <planeGeometry args={[roadWidth + 4.4, 142]} />
            <meshStandardMaterial color="#78716c" roughness={0.95} />
          </mesh>
          {/* Main Asphalt Road */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -34]} receiveShadow>
            <planeGeometry args={[roadWidth, 140]} />
            <meshStandardMaterial map={asphaltTex} roughness={0.85} />
          </mesh>
          {/* Yellow Edge Lines */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-(halfRoad - 0.35), 0.014, -34]}>
            <planeGeometry args={[0.16, 140]} />
            <meshStandardMaterial color="#facc15" />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[halfRoad - 0.35, 0.014, -34]}>
            <planeGeometry args={[0.16, 140]} />
            <meshStandardMaterial color="#facc15" />
          </mesh>
          {/* Indian Concrete Sidewalks + Black/White Curbs */}
          <InstancedCurbs halfWidth={halfRoad} startZ={26} endZ={-94} />
          <mesh position={[-(halfRoad + 1.15), 0.08, -34]} receiveShadow>
            <boxGeometry args={[1.8, 0.16, 140]} />
            <meshStandardMaterial map={sidewalkTex} roughness={0.9} />
          </mesh>
          <mesh position={[halfRoad + 1.15, 0.08, -34]} receiveShadow>
            <boxGeometry args={[1.8, 0.16, 140]} />
            <meshStandardMaterial map={sidewalkTex} roughness={0.9} />
          </mesh>
        </>
      )}

      {/* Center Lane Markings */}
      {(scenario === "basic_controls" ||
        scenario === "clutch_and_gears" ||
        scenario === "lane_discipline" ||
        scenario === "traffic_signals") && <InstancedCenterDashes count={16} startZ={6} stepZ={8} />}

      {/* Lesson 1: Safe Training Road */}
      {scenario === "basic_controls" && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-2.2, 0.02, -36]}>
            <planeGeometry args={[4.0, 6.2]} />
            <meshStandardMaterial color="#10b981" transparent opacity={0.35} />
          </mesh>
          {obstacles.map((o, idx) => (
            <group key={idx} position={[o.x, 0, o.z]}>
              <mesh position={[0, 0.03, 0]}>
                <boxGeometry args={[0.56, 0.06, 0.56]} />
                <meshStandardMaterial color="#1e293b" />
              </mesh>
              <mesh position={[0, 0.44, 0]} castShadow>
                <coneGeometry args={[0.3, 0.82, 12]} />
                <meshStandardMaterial color="#f97316" />
              </mesh>
              <mesh position={[0, 0.46, 0]}>
                <cylinderGeometry args={[0.15, 0.2, 0.16, 12]} />
                <meshStandardMaterial color="#f8fafc" />
              </mesh>
            </group>
          ))}
          <IndianRoadSign position={[-6.1, 0, -6]} kind="keep_left" />
          <PedestrianProp
            position={[6.7, 0.16, -16]}
            mode="walk"
            walkAxis="z"
            walkSpan={5}
            castShadow={!lowGraphics}
          />
          <PedestrianProp
            position={[-6.7, 0.16, -24]}
            rotationY={Math.PI * 0.4}
            mode="idle"
            castShadow={!lowGraphics}
          />
        </>
      )}

      {/* Lesson 2: Open Proving Ground for Manual Gear Shifting */}
      {scenario === "clutch_and_gears" && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-2.4, 0.02, -14]}>
            <planeGeometry args={[5.2, 0.65]} />
            <meshStandardMaterial color="#38bdf8" />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-2.4, 0.02, -32]}>
            <planeGeometry args={[5.2, 0.65]} />
            <meshStandardMaterial color="#22c55e" />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-2.4, 0.02, -56]}>
            <planeGeometry args={[5.2, 5.5]} />
            <meshStandardMaterial color="#f59e0b" transparent opacity={0.35} />
          </mesh>
          <IndianRoadSign position={[-9.5, 0, -14]} kind="speed" />
          <IndianRoadSign position={[-9.5, 0, -32]} kind="speed" />
        </>
      )}

      {/* Lesson 4: Parallel Parking (Marked Roadside Bay) */}
      {scenario === "parallel_parking" && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-3.1, 0.02, -21.5]}>
            <planeGeometry args={[2.8, 6.2]} />
            <meshStandardMaterial color="#0ea5e9" transparent opacity={0.3} />
          </mesh>
          {/* Crisp white bay border */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-1.7, 0.022, -21.5]}>
            <planeGeometry args={[0.14, 6.4]} />
            <meshStandardMaterial color="#f8fafc" />
          </mesh>
          <StaticPropCar position={[-3.1, 0, -13.5]} color="#64748b" />
          <StaticPropCar position={[-3.1, 0, -29.5]} color="#475569" />
        </>
      )}

      {/* Lesson 5: Reverse Perpendicular Parking Bays */}
      {scenario === "reverse_parking" && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-4.5, 0.015, -22]} receiveShadow>
            <planeGeometry args={[5.8, 16]} />
            <meshStandardMaterial color="#334155" roughness={0.85} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-3.8, 0.022, -22]}>
            <planeGeometry args={[5.2, 3.0]} />
            <meshStandardMaterial color="#0ea5e9" transparent opacity={0.32} />
          </mesh>
          {[-20.2, -23.8].map((bz, bi) => (
            <mesh key={bi} rotation={[-Math.PI / 2, 0, 0]} position={[-4.2, 0.025, bz]}>
              <planeGeometry args={[5.4, 0.14]} />
              <meshStandardMaterial color="#f8fafc" />
            </mesh>
          ))}
          <StaticPropCar position={[-4.2, 0, -17.5]} rotationY={Math.PI / 2} color="#64748b" />
          <StaticPropCar position={[-4.2, 0, -26.5]} rotationY={Math.PI / 2} color="#475569" />
          <mesh position={[-6.8, 0.2, -22]} castShadow>
            <boxGeometry args={[0.35, 0.4, 3.4]} />
            <meshStandardMaterial color="#eab308" />
          </mesh>
        </>
      )}

      {/* Lesson 6: Indian Signalized Junction + Zebra Crossing */}
      {scenario === "traffic_signals" && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, -26]} receiveShadow>
            <planeGeometry args={[64, 11.4]} />
            <meshStandardMaterial color="#1f2937" roughness={0.85} />
          </mesh>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-2.6, 0.02, -20.5]}>
            <planeGeometry args={[5.2, 0.5]} />
            <meshStandardMaterial color="#ffffff" />
          </mesh>
          {[-4.2, -3.0, -1.8, -0.6, 0.6, 1.8, 3.0, 4.2].map((zx, idx) => (
            <mesh key={idx} rotation={[-Math.PI / 2, 0, 0]} position={[zx, 0.02, -21.8]}>
              <planeGeometry args={[0.55, 1.6]} />
              <meshStandardMaterial color="#f8fafc" />
            </mesh>
          ))}
          <group position={[-5.9, 0, -20.5]}>
            <mesh position={[0, 2.3, 0]}>
              <cylinderGeometry args={[0.1, 0.12, 4.6, 8]} />
              <meshStandardMaterial color="#334155" />
            </mesh>
            <mesh position={[0, 4.3, 0]}>
              <boxGeometry args={[0.62, 1.55, 0.5]} />
              <meshStandardMaterial color="#0f172a" />
            </mesh>
            <mesh position={[0, 4.75, 0.26]}>
              <sphereGeometry args={[0.16, 12, 12]} />
              <meshStandardMaterial
                color="#ef4444"
                emissive="#ef4444"
                emissiveIntensity={signalPhase === "red" ? 2.5 : 0.1}
              />
            </mesh>
            <mesh position={[0, 4.3, 0.26]}>
              <sphereGeometry args={[0.16, 12, 12]} />
              <meshStandardMaterial
                color="#eab308"
                emissive="#eab308"
                emissiveIntensity={signalPhase === "yellow" ? 2.5 : 0.1}
              />
            </mesh>
            <mesh position={[0, 3.85, 0.26]}>
              <sphereGeometry args={[0.16, 12, 12]} />
              <meshStandardMaterial
                color="#22c55e"
                emissive="#22c55e"
                emissiveIntensity={signalPhase === "green" ? 2.5 : 0.1}
              />
            </mesh>
          </group>
          <CityBusProp position={[2.4, 0, -32]} rotationY={Math.PI} />
          {/* Safe Pedestrian Crossing Awareness: crosses zebra only on RED, waits on sidewalk otherwise */}
          <PedestrianProp
            position={signalPhase === "red" ? [0, 0.02, -21.8] : [-5.2, 0.16, -21.8]}
            rotationY={Math.PI * 0.5}
            mode={signalPhase === "red" ? "walk" : "idle"}
            walkAxis="x"
            walkSpan={signalPhase === "red" ? 3.8 : 0}
            speed={1.25}
            castShadow={!lowGraphics}
          />
          <PedestrianProp
            position={[6.7, 0.16, -14]}
            mode="walk"
            walkAxis="z"
            walkSpan={4}
            castShadow={!lowGraphics}
          />
        </>
      )}

      {/* Lesson 7: Multilane Indian Arterial Road */}
      {scenario === "lane_discipline" && (
        <>
          {/* Raised Center Median Strip ahead */}
          <mesh position={[0, 0.11, -34]}>
            <boxGeometry args={[0.38, 0.22, 110]} />
            <meshStandardMaterial color="#cbd5e1" roughness={0.85} />
          </mesh>
          <ScooterProp position={[-2.6, 0, -20]} />
          <MotorcycleProp position={[-2.5, 0, -34]} />
          <CityBusProp position={[2.4, 0, -28]} rotationY={Math.PI} />
          <IndianRoadSign position={[-7.2, 0, -6]} kind="keep_left" />
          <PedestrianProp
            position={[-7.9, 0.16, -15]}
            mode="walk"
            walkAxis="z"
            walkSpan={5}
            castShadow={!lowGraphics}
          />
          <PedestrianProp
            position={[7.9, 0.16, -25]}
            rotationY={-Math.PI * 0.5}
            mode="idle"
            castShadow={!lowGraphics}
          />
        </>
      )}

      {/* Lesson 9: Two-Way Indian Highway Overtaking */}
      {scenario === "overtaking_and_lane_changing" && (
        <>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, -8]}>
            <planeGeometry args={[0.24, 16]} />
            <meshStandardMaterial color="#facc15" />
          </mesh>
          <IndianRoadSign position={[-6.1, 0, -4]} kind="no_overtake" />
          <InstancedCenterDashes count={7} startZ={-19} stepZ={7} />
          <AutoRickshawProp position={[-2.3, 0, -24]} />
          <OncomingOvertakeTraffic oncomingZRef={oncomingZRef} />
        </>
      )}

      {/* Driving Instructor beside learner's red coupe on left sidewalk (hidden in cockpit mode) */}
      <DrivingInstructorProp
        position={[instructorX, scenario === "roundabouts" || scenario === "hill_start" ? 0 : 0.16, -2.8]}
        rotationY={Math.PI * 0.68}
        action={instructorAction}
        visible={showInstructor}
        castShadow={!lowGraphics}
      />

      {/* Indian Residential Buildings, Roadside Shops, Trees & Streetlights */}
      {[-8, -26, -44].map((tz, i) => {
        const sideOffset = isProvingPad ? 13.5 : isMultiLane ? 11.2 : 9.8;
        const bldOffset = isProvingPad ? 21 : isMultiLane ? 17.5 : 15.8;
        const shopColors = ["#0284c7", "#ea580c", "#16a34a"];
        return (
          <group key={i}>
            <TreeProp position={[-sideOffset, 0, tz]} scale={i % 2 === 0 ? 1.0 : 1.18} />
            <TreeProp position={[sideOffset, 0, tz - 4]} scale={i % 2 === 0 ? 1.12 : 0.95} />
            <StreetLamp position={[-(halfRoad + 0.55), 0, tz - 2]} inwardDir={1} />
            <StreetLamp position={[halfRoad + 0.55, 0, tz - 2]} inwardDir={-1} />
            {!isProvingPad && (
              <>
                <IndianBuildingProp
                  position={[-bldOffset, 0, tz - 6]}
                  size={[6.4, 6.2 + i * 2, 8.2]}
                  color={i % 2 === 0 ? "#e2e8f0" : "#fef3c7"}
                  shopColor={shopColors[i % shopColors.length]}
                />
                <IndianBuildingProp
                  position={[bldOffset, 0, tz]}
                  size={[6.4, 7.2 + i, 8.2]}
                  color={i % 2 === 0 ? "#fed7aa" : "#e0f2fe"}
                  shopColor={shopColors[(i + 1) % shopColors.length]}
                />
              </>
            )}
          </group>
        );
      })}
    </>
  );
}
