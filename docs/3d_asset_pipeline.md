# DriveX 3D Asset Pipeline & Specification

## 1. Asset Directory Structure (`frontend/public/assets/3d/`)
- `vehicles/` — `indian_rhd_car.glb`, `auto_rickshaw.glb`, `indian_scooter.glb`, `motorcycle.glb`, `city_bus.glb`
- `characters/` — `driving_instructor.glb`, `pedestrian_male.glb`, `pedestrian_female.glb`
- `traffic/` — `indian_traffic_signal.glb`, `indian_road_signs.glb`
- `environments/` — `suburban_buildings.glb`, `hill_ramp_props.glb`
- `road-props/` — `traffic_cone.glb`, `wheel_stop.glb`, `road_barrier.glb`
- `animations/` — Mixamo GLB clips (`instructor_idle.glb`, `instructor_talking.glb`, `instructor_pointing.glb`)
- `textures/` — PBR texture atlases (asphalt albedo/normal/roughness, road markings)

> **Important**: `AssetLoader3D.tsx` checks each `.glb` via `HEAD` (ignoring Vite's HTML SPA fallback) and automatically renders the built-in procedural Three.js model until real `.glb` files are exported and placed in these folders.

---

## 2. Prioritized Asset Specification & Polygon/Texture Budgets (RTX 2050 4 GB VRAM)

| Priority | Asset | File Path | Poly Budget (Tris) | Texture Budget | Required Node Names / Rigging |
|---:|---|---|---:|---|---|
| 1 | Indian RHD Training Car | `vehicles/indian_rhd_car.glb` | ≤ 18,000 | 1024×1024 PBR | `Wheel_FL`, `Wheel_FR`, `Wheel_RL`, `Wheel_RR`, `SteeringWheel`, `BrakeLights`, `ReverseLights`, `Indicator_L`, `Indicator_R` |
| 2 | Auto-Rickshaw | `vehicles/auto_rickshaw.glb` | ≤ 6,500 | 512×512 PBR | `Wheel_F`, `Wheel_RL`, `Wheel_RR` |
| 3 | Indian Scooter | `vehicles/indian_scooter.glb` | ≤ 4,500 | 512×512 PBR | `Wheel_F`, `Wheel_R` |
| 4 | Motorcycle | `vehicles/motorcycle.glb` | ≤ 5,500 | 512×512 PBR | `Wheel_F`, `Wheel_R` |
| 5 | Driving Instructor | `characters/driving_instructor.glb` | ≤ 10,000 | 1024×1024 PBR | Mixamo Humanoid Rig (`Idle`, `Talking`, `Pointing`, `Demo`) |
| 6 | Pedestrians | `characters/pedestrian_*.glb` | ≤ 5,000 | 512×512 PBR | Mixamo Idle / Walk |
| 7 | Indian Buildings & Shops | `environments/suburban_buildings.glb` | ≤ 4,000/pack | 1024×1024 Atlas | Instanced low-draw-call facades |
| 8 | Traffic Lights & Signs | `traffic/indian_road_signs.glb` | ≤ 1,200 | 512×512 Atlas | Separate emissive Red/Yellow/Green meshes |
| 9 | Parking Props & Barriers | `road-props/road_barrier.glb` | ≤ 800 | 256×256 | Instanced (`InstancedMesh`) |

---

## 3. External AI Tool Prompts & Blender Optimization Workflow

### Tripo AI / Meshy Prompts
1. **Indian RHD Training Car**:
   `"Compact Indian hatchback driving school car, white/blue paint, yellow L-board on roof, right-hand drive interior with visible dashboard and steering wheel on right side, clean quad topology, PBR textures, separate wheel meshes, game-ready low-poly"`
2. **Auto-Rickshaw**:
   `"Indian three-wheeler auto-rickshaw, dark green lower body and bright yellow canopy, black windshield frame, clean game-ready PBR model, 5000 triangles"`
3. **Indian Scooter**:
   `"Modern Indian 110cc scooter, glossy red body, black seat, chrome mirrors, clean game-ready PBR model"`
4. **Driving Instructor**:
   `"Friendly Indian driving instructor in neat polo shirt and trousers, T-pose, clean humanoid topology ready for Mixamo auto-rigging, PBR textures"`

### Blender Cleanup Checklist
1. Import generated `.glb`/`.fbx` → Apply Scale (`Ctrl+A`), set origin at `(0, 0, 0)` ground center, forward facing `-Z`, `+Y` up, 1 unit = 1 meter.
2. Decimate / Remesh to stay within the triangle budget above.
3. Separate animated parts (`Wheel_FL`, `Wheel_FR`, `Wheel_RL`, `Wheel_RR`, `SteeringWheel`) before exporting `.glb` with compressed JPEG/WebP textures (`<= 1024px`).
4. For characters: upload T-pose FBX to **Mixamo**, download `Idle`, `Talking`, `Pointing` clips, and export as `.glb`.

---

## 4. Stage 5 Evaluation: Rapier.js (`@react-three/rapier`) vs Deterministic Kinematics

- **Current Implementation**: Deterministic longitudinal/lateral kinematics + AABB/OBB obstacle checks + slope pitch/height (`LessonEnvironments3D.tsx`, `DrivingSimulator3D.tsx`).
- **Evaluation**:
  - **Bundle & Startup**: `@react-three/rapier` adds ~1.5–2 MB WASM binary and async initialization latency.
  - **Educational Predictability**: Deterministic kinematics guarantees reproducible hill-start rollback, exact stop-line checks, and consistent server-side scoring (`evaluate_session_telemetry`) without rigid-body bounce or solver jitter on low-FPS laptops.
  - **Recommendation**: **Keep deterministic kinematics as the primary engine** for all 9 driving-school lessons; reserve `@react-three/rapier` for future optional free-roam or dynamic cone-knocking physics modes if explicitly desired.
