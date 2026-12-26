import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import {
  AlertTriangle,
  BookOpen,
  Camera,
  CheckCircle2,
  ChevronRight,
  Cpu,
  Eye,
  Pause,
  Play,
  RotateCcw,
  Video,
} from "lucide-react";
import type { MistakeEventPayload, VirtualLesson } from "../types/virtualCoach";
import { CarModel3D } from "./simulator/CarModel3D";
import {
  LessonEnvironments3D,
  getHillHeight,
  getHillPitch,
  getScenarioObstacles,
} from "./simulator/LessonEnvironments3D";
import { LESSON_GUIDES, type DemoKeyframe } from "./simulator/lessonContent";

export type SimulatorViewMode = "guide" | "demo" | "practice";

interface DrivingSimulator3DProps {
  lesson: VirtualLesson;
  initialMode?: SimulatorViewMode;
  onRequestStartPractice?: () => void;
  onComplete: (payload: {
    duration_seconds: number;
    completed_actions: string[];
    mistakes: MistakeEventPayload[];
    metrics: Record<string, number | boolean | string>;
  }) => void;
  onExit?: () => void;
  submitting: boolean;
}

function isWebGLAvailable(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!(
      window.WebGLRenderingContext &&
      (canvas.getContext("webgl") || canvas.getContext("experimental-webgl"))
    );
  } catch {
    return false;
  }
}

interface SimState {
  x: number;
  z: number;
  heading: number;
  speed: number;
  steer: number;
  gear: number; // 0=N, 1..4=Fwd, -1=Rev
  handbrake: boolean;
  braking: boolean;
  clutch: number; // 0..1
  throttle: number; // 0..1
  rpm: number;
  indicator: "none" | "left" | "right" | "hazard";
  signalPhase: "red" | "yellow" | "green";
  elapsedSec: number;
}

interface TelemetrySnapshot {
  speedKmh: number;
  rpm: number;
  gear: number;
  handbrake: boolean;
  braking: boolean;
  clutchPct: number;
  indicator: "none" | "left" | "right" | "hazard";
  signal: "red" | "yellow" | "green";
}

function sampleDemoKeyframe(keyframes: DemoKeyframe[], t: number): DemoKeyframe {
  if (keyframes.length === 0) {
    return {
      t: 0,
      x: -2.2,
      z: 0,
      heading: 0,
      steer: 0,
      speed: 0,
      gear: 1,
      brake: false,
      clutch: 0,
      throttle: 0,
      indicator: "none",
      stepLabel: "",
    };
  }
  if (t <= keyframes[0].t) return keyframes[0];
  if (t >= keyframes[keyframes.length - 1].t) return keyframes[keyframes.length - 1];
  for (let i = 0; i < keyframes.length - 1; i++) {
    const a = keyframes[i];
    const b = keyframes[i + 1];
    if (t >= a.t && t <= b.t) {
      const span = Math.max(0.001, b.t - a.t);
      const u = (t - a.t) / span;
      return {
        t,
        x: a.x + (b.x - a.x) * u,
        z: a.z + (b.z - a.z) * u,
        heading: a.heading + (b.heading - a.heading) * u,
        steer: a.steer + (b.steer - a.steer) * u,
        speed: a.speed + (b.speed - a.speed) * u,
        gear: u < 0.5 ? a.gear : b.gear,
        brake: u < 0.5 ? a.brake : b.brake,
        clutch: a.clutch + (b.clutch - a.clutch) * u,
        throttle: a.throttle + (b.throttle - a.throttle) * u,
        indicator: u < 0.5 ? a.indicator : b.indicator,
        signalPhase: u < 0.5 ? a.signalPhase : b.signalPhase,
        stepLabel: a.stepLabel,
      };
    }
  }
  return keyframes[keyframes.length - 1];
}

function getInitialLaneX(scenario: string): number {
  if (scenario === "parallel_parking") return -0.4;
  if (scenario === "reverse_parking") return 2.2;
  if (scenario === "roundabouts" || scenario === "traffic_signals") return -1.8;
  return -2.2; // Indian Left-Hand Traffic default
}

function TrainingScene({
  lesson,
  viewMode,
  instructionsPaused,
  demoPlaying,
  demoTimeRef,
  onDemoProgress,
  cameraMode,
  lowGraphics,
  keysRef,
  simRef,
  oncomingZRef,
  onTelemetryUpdate,
  onAction,
  onMistake,
  resetSignal,
}: {
  lesson: VirtualLesson;
  viewMode: SimulatorViewMode;
  instructionsPaused: boolean;
  demoPlaying: boolean;
  demoTimeRef: React.MutableRefObject<number>;
  onDemoProgress: (t: number, label: string) => void;
  cameraMode: "third_person" | "cockpit";
  lowGraphics: boolean;
  keysRef: React.MutableRefObject<Set<string>>;
  simRef: React.MutableRefObject<SimState>;
  oncomingZRef: React.MutableRefObject<number>;
  onTelemetryUpdate: (s: TelemetrySnapshot) => void;
  onAction: (action: string) => void;
  onMistake: (type: MistakeEventPayload["mistake_type"], desc: string, t: number) => void;
  resetSignal: number;
}) {
  const carGroupRef = useRef<THREE.Group>(null);
  const steerValRef = useRef(0);
  const speedValRef = useRef(0);
  const camTargetVec = useRef(new THREE.Vector3());
  const { camera } = useThree();
  const lastUiSync = useRef(0);
  const lastMistakeTime = useRef<Record<string, number>>({});
  const obstacles = useMemo(() => getScenarioObstacles(lesson.scenario), [lesson.scenario]);
  const guide = LESSON_GUIDES[lesson.scenario] ?? LESSON_GUIDES.basic_controls;

  useEffect(() => {
    simRef.current = {
      x: getInitialLaneX(lesson.scenario),
      z: 0,
      heading: 0,
      speed: 0,
      steer: 0,
      gear: lesson.scenario === "clutch_and_gears" ? 0 : 1,
      handbrake: false,
      braking: false,
      clutch: 0,
      throttle: 0,
      rpm: 850,
      indicator: "none",
      signalPhase: lesson.scenario === "traffic_signals" ? "red" : "green",
      elapsedSec: 0,
    };
    oncomingZRef.current = -60;
    lastMistakeTime.current = {};
    lastUiSync.current = -1;
    onTelemetryUpdate({
      speedKmh: 0,
      rpm: 850,
      gear: simRef.current.gear,
      handbrake: false,
      braking: false,
      clutchPct: 0,
      indicator: "none",
      signal: simRef.current.signalPhase,
    });
  }, [resetSignal, lesson.scenario, simRef, oncomingZRef]);

  function emitMistakeThrottled(
    type: MistakeEventPayload["mistake_type"],
    desc: string,
    t: number
  ) {
    const prev = lastMistakeTime.current[type] ?? -10;
    if (t - prev >= 3.0) {
      lastMistakeTime.current[type] = t;
      onMistake(type, desc, Number(t.toFixed(1)));
    }
  }

  useFrame((_, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    const s = simRef.current;

    if (viewMode === "demo") {
      if (demoPlaying) {
        demoTimeRef.current = Math.min(guide.demoDurationSec, demoTimeRef.current + dt);
      }
      const kf = sampleDemoKeyframe(guide.demoKeyframes, demoTimeRef.current);
      s.x = kf.x;
      s.z = kf.z;
      s.heading = kf.heading;
      s.steer = kf.steer;
      s.speed = kf.speed;
      s.gear = kf.gear;
      s.braking = kf.brake;
      s.clutch = kf.clutch;
      s.throttle = kf.throttle;
      s.rpm = Math.round(900 + Math.abs(kf.speed) * 280 + kf.throttle * 1100);
      s.indicator = kf.indicator;
      s.signalPhase = kf.signalPhase ?? "green";
      s.elapsedSec += dt;
      onDemoProgress(demoTimeRef.current, kf.stepLabel);
    } else if (viewMode === "practice" && !instructionsPaused) {
      const keys = keysRef.current;
      s.elapsedSec += dt;

      if (lesson.scenario === "traffic_signals") {
        const cycle = s.elapsedSec % 14;
        s.signalPhase = cycle < 6 ? "red" : cycle < 8 ? "yellow" : "green";
      }

      const up = keys.has("KeyW") || keys.has("ArrowUp");
      const down = keys.has("KeyS") || keys.has("ArrowDown");
      const left = keys.has("KeyA") || keys.has("ArrowLeft");
      const right = keys.has("KeyD") || keys.has("ArrowRight");
      const clutchHeld = keys.has("KeyQ") || keys.has("ShiftLeft");

      const targetSteer = left ? 0.55 : right ? -0.55 : 0;
      s.steer += (targetSteer - s.steer) * Math.min(1, dt * 8);
      if (left) onAction("steer_left");
      if (right) onAction("steer_right");

      s.clutch = clutchHeld ? 0.45 : up && s.gear >= 1 && s.speed < 2 ? 0.45 : 0;
      s.braking = down || s.handbrake;
      s.throttle = up ? 0.65 : 0;

      if (s.handbrake || s.gear === 0) {
        s.speed *= Math.max(0, 1 - dt * (s.handbrake ? 6 : 1.5));
        if (up && s.gear === 0) {
          s.rpm = Math.min(4500, s.rpm + dt * 2400);
        }
      } else if (up && s.gear > 0) {
        if (lesson.scenario === "clutch_and_gears" && s.gear >= 2 && s.speed < 2.2 && !clutchHeld) {
          s.speed = 0;
          emitMistakeThrottled(
            "engine_stall",
            "Engine stalled: speed too low for higher gear — shift to 1st or use clutch (Q)",
            s.elapsedSec
          );
        } else {
          const maxSpeed = s.gear * 4.4;
          s.speed = Math.min(maxSpeed, s.speed + dt * 4.8);
          onAction("accelerate_smooth");
          if (s.gear === 1 && (clutchHeld || s.speed > 0.6)) onAction("clutch_bite_reached");
          if (s.gear === 1 && s.speed > 4.2) {
            emitMistakeThrottled(
              "gear_mismatch",
              "High RPM in 1st gear — shift up to 2nd gear (Key 2)",
              s.elapsedSec
            );
          }
        }
      } else if (up && s.gear === -1) {
        s.speed = Math.max(-5.5, s.speed - dt * 4.0);
        onAction("accelerate_smooth");
      } else if (down) {
        if (s.speed > 0.2) {
          s.speed = Math.max(0, s.speed - dt * 8.5);
          onAction("brake_pressed");
        } else if (s.gear === -1) {
          s.speed = Math.max(-5.0, s.speed - dt * 3.5);
          onAction("gear_reverse");
        } else {
          s.speed = 0;
          onAction("brake_pressed");
        }
      } else {
        if (lesson.scenario === "hill_start" && s.z < -6 && s.z > -25 && Math.abs(s.speed) < 0.35) {
          s.speed -= dt * 1.7;
          if (s.speed < -0.75) {
            emitMistakeThrottled(
              "rollback",
              "Rolled backwards on incline — hold brake until clutch reaches biting point",
              s.elapsedSec
            );
          }
        } else {
          s.speed *= Math.max(0, 1 - dt * 1.8);
        }
      }

      // Realistic RPM calculation from speed & gear ratio
      const ratio = s.gear > 0 ? 4.2 / s.gear : 2.5;
      s.rpm =
        s.gear === 0 && up
          ? s.rpm
          : Math.round(Math.min(5800, 850 + Math.abs(s.speed) * 260 * ratio + (up ? 450 : 0)));

      if (Math.abs(s.speed) > 0.05) {
        const dir = s.speed >= 0 ? 1 : -1;
        s.heading += s.steer * dir * Math.min(1, Math.abs(s.speed) / 3) * dt * 1.8;
      }
      s.x -= Math.sin(s.heading) * s.speed * dt;
      s.z -= Math.cos(s.heading) * s.speed * dt;

      const maxLateral =
        lesson.scenario === "roundabouts"
          ? 11.5
          : lesson.scenario === "reverse_parking"
            ? 6.5
            : 5.0;
      if (Math.abs(s.x) > maxLateral) {
        s.x = Math.sign(s.x) * maxLateral;
        s.speed *= 0.4;
        emitMistakeThrottled("boundary_cross", "Crossed road boundary curb", s.elapsedSec);
      }

      for (const o of obstacles) {
        if (Math.abs(s.x - o.x) < o.halfW + 0.85 && Math.abs(s.z - o.z) < o.halfL + 1.5) {
          s.speed *= -0.25;
          emitMistakeThrottled("collision", o.label, s.elapsedSec);
        }
      }

      // Scenario-specific objectives & Indian road rule enforcement
      if (lesson.scenario === "traffic_signals") {
        if (s.z <= -17.5 && s.z >= -21.5 && Math.abs(s.speed) < 0.25 && s.signalPhase === "red") {
          onAction("stop_at_line");
        }
        if (s.z < -21.5 && s.signalPhase === "red") {
          emitMistakeThrottled(
            "signal_violation",
            "Crossed the white stop line while traffic light was RED",
            s.elapsedSec
          );
        }
      }
      if (lesson.scenario === "parallel_parking" && s.z < -18 && s.z > -25 && s.x < -1.8 && Math.abs(s.speed) < 0.4) {
        onAction("park_aligned");
      }
      if (lesson.scenario === "reverse_parking" && s.z < -20 && s.z > -24 && s.x < -2.2 && Math.abs(s.speed) < 0.4) {
        onAction("park_aligned");
      }
      if (lesson.scenario === "roundabouts" && s.z < -36) {
        onAction("roundabout_exit");
      }
      if (lesson.scenario === "lane_discipline" && s.x > 0.2 && s.indicator === "none" && Math.abs(s.speed) > 1.0) {
        emitMistakeThrottled(
          "lane_deviation",
          "Moved out of the left lane without activating indicator (Key I)",
          s.elapsedSec
        );
      }
      if (lesson.scenario === "overtaking_and_lane_changing") {
        // 1. Solid yellow center line violation (z between 0 and -16)
        if (s.z > -16 && s.x > -0.2) {
          emitMistakeThrottled(
            "unsafe_overtaking",
            "Prohibited: crossed solid yellow center line (MVR 2017 Reg. 14)",
            s.elapsedSec
          );
        }
        // 2. Unsafe overtaking into oncoming traffic in right lane
        if (s.x > 0.2 && oncomingZRef.current < s.z && s.z - oncomingZRef.current < 24) {
          emitMistakeThrottled(
            "unsafe_overtaking",
            "Unsafe overtaking: oncoming vehicle approaching in right lane",
            s.elapsedSec
          );
        }
        // 3. Successful right-side pass of slow auto-rickshaw (at z = -24)
        if (s.z < -27 && s.x > 0.2) {
          onAction("overtake_right");
        }
        // 4. Safe return to left lane well clear of auto-rickshaw
        if (s.z < -31 && s.x < -1.0) {
          onAction("return_left");
        }
      }
    }

    steerValRef.current = s.steer;
    speedValRef.current = s.speed;

    const hillY = getHillHeight(lesson.scenario, s.z);
    const hillPitch = getHillPitch(lesson.scenario, s.z);

    if (carGroupRef.current) {
      carGroupRef.current.position.set(s.x, hillY, s.z);
      carGroupRef.current.rotation.set(hillPitch, s.heading, 0);
    }

    const sinH = Math.sin(s.heading);
    const cosH = Math.cos(s.heading);
    if (viewMode === "demo" && cameraMode === "third_person") {
      // Cinematic gentle 3/4 hero orbit around the vehicle during WATCH demonstration
      const sweep = Math.sin(demoTimeRef.current * 0.35) * 0.55;
      const camAngle = s.heading + sweep;
      camTargetVec.current.set(
        s.x + Math.sin(camAngle) * 7.2,
        hillY + 3.1,
        s.z + Math.cos(camAngle) * 7.2
      );
      camera.position.lerp(camTargetVec.current, Math.min(1, dt * 4.5));
      camera.lookAt(s.x - sinH * 2.5, hillY + 0.95, s.z - cosH * 2.5);
    } else if (cameraMode === "third_person") {
      camTargetVec.current.set(s.x + sinH * 6.8, hillY + 3.4, s.z + cosH * 6.8);
      camera.position.lerp(camTargetVec.current, Math.min(1, dt * 6));
      camera.lookAt(s.x - sinH * 4, hillY + 0.9, s.z - cosH * 4);
    } else {
      // Right-hand-drive cockpit camera (driver seat on right: +0.36 lateral offset)
      const rightX = cosH * 0.36;
      const rightZ = -sinH * 0.36;
      camera.position.set(s.x + rightX - sinH * 0.04, hillY + 1.12, s.z + rightZ - cosH * 0.04);
      camera.lookAt(s.x + rightX - sinH * 10, hillY + 0.96, s.z + rightZ - cosH * 10);
    }

    if (s.elapsedSec - lastUiSync.current > 0.14) {
      lastUiSync.current = s.elapsedSec;
      onTelemetryUpdate({
        speedKmh: Math.round(Math.abs(s.speed) * 3.6),
        rpm: s.rpm,
        gear: s.gear,
        handbrake: s.handbrake,
        braking: s.braking,
        clutchPct: Math.round(s.clutch * 100),
        indicator: s.indicator,
        signal: s.signalPhase,
      });
    }
  });

  return (
    <>
      <LessonEnvironments3D
        scenario={lesson.scenario}
        signalPhase={simRef.current.signalPhase}
        lowGraphics={lowGraphics}
        oncomingZRef={oncomingZRef}
        viewMode={viewMode}
        cockpitMode={cameraMode === "cockpit"}
      />
      <CarModel3D
        carRef={carGroupRef}
        braking={simRef.current.braking}
        reversing={simRef.current.gear === -1}
        indicator={simRef.current.indicator}
        steerRef={steerValRef}
        speedRef={speedValRef}
        castShadow={!lowGraphics}
        cockpitMode={cameraMode === "cockpit"}
      />
    </>
  );
}

export function DrivingSimulator3D({
  lesson,
  initialMode = "guide",
  onRequestStartPractice,
  onComplete,
  onExit,
  submitting,
}: DrivingSimulator3DProps) {
  const [webglSupported] = useState(() => isWebGLAvailable());
  const [viewMode, setViewMode] = useState<SimulatorViewMode>(initialMode);
  const [cameraMode, setCameraMode] = useState<"third_person" | "cockpit">("third_person");
  const [lowGraphics, setLowGraphics] = useState(false);
  const [instructionsPaused, setInstructionsPaused] = useState(false);
  const [resetSignal, setResetSignal] = useState(0);
  const [activeStepIdx, setActiveStepIdx] = useState(0);

  const [demoPlaying, setDemoPlaying] = useState(true);
  const [demoTime, setDemoTime] = useState(0);
  const [demoStepLabel, setDemoStepLabel] = useState("");
  const demoTimeRef = useRef(0);
  const oncomingZRef = useRef(-60);

  const [telemetry, setTelemetry] = useState<TelemetrySnapshot>({
    speedKmh: 0,
    rpm: 850,
    gear: lesson.scenario === "clutch_and_gears" ? 0 : 1,
    handbrake: false,
    braking: false,
    clutchPct: 0,
    indicator: "none",
    signal: lesson.scenario === "traffic_signals" ? "red" : "green",
  });
  const [completedActions, setCompletedActions] = useState<string[]>([]);
  const completedRef = useRef<Set<string>>(new Set());
  const [mistakes, setMistakes] = useState<MistakeEventPayload[]>([]);

  const keysRef = useRef<Set<string>>(new Set());
  const startMsRef = useRef(Date.now());
  const maxSpeedRef = useRef(0);
  const simRef = useRef<SimState>({
    x: getInitialLaneX(lesson.scenario),
    z: 0,
    heading: 0,
    speed: 0,
    steer: 0,
    gear: lesson.scenario === "clutch_and_gears" ? 0 : 1,
    handbrake: false,
    braking: false,
    clutch: 0,
    throttle: 0,
    rpm: 850,
    indicator: "none",
    signalPhase: lesson.scenario === "traffic_signals" ? "red" : "green",
    elapsedSec: 0,
  });

  const guide = LESSON_GUIDES[lesson.scenario] ?? LESSON_GUIDES.basic_controls;

  useEffect(() => {
    setViewMode(initialMode);
  }, [initialMode, lesson.id]);

  function markAction(action: string) {
    if (completedRef.current.has(action)) return;
    completedRef.current.add(action);
    setCompletedActions(Array.from(completedRef.current));
  }

  function recordMistake(
    mistake_type: MistakeEventPayload["mistake_type"],
    description: string,
    occurred_at_sec: number
  ) {
    setMistakes((prev) => [...prev, { mistake_type, description, occurred_at_sec }]);
  }

  function resetPractice() {
    const initialDone = lesson.scenario === "clutch_and_gears" ? [] : ["gear_1"];
    completedRef.current = new Set(initialDone);
    setCompletedActions(initialDone);
    setMistakes([]);
    setActiveStepIdx(0);
    setInstructionsPaused(false);
    maxSpeedRef.current = 0;
    startMsRef.current = Date.now();
    setResetSignal((n) => n + 1);
  }

  useEffect(() => {
    resetPractice();
    demoTimeRef.current = 0;
    setDemoTime(0);
    setDemoPlaying(true);
  }, [lesson.id]);

  useEffect(() => {
    if (telemetry.speedKmh > maxSpeedRef.current) {
      maxSpeedRef.current = telemetry.speedKmh;
    }
  }, [telemetry.speedKmh]);

  useEffect(() => {
    if (viewMode !== "practice") return;
    const currentStep = guide.steps[activeStepIdx];
    if (currentStep && completedActions.includes(currentStep.expectedAction)) {
      if (activeStepIdx < guide.steps.length - 1) {
        setActiveStepIdx((idx) => idx + 1);
      }
    }
  }, [completedActions, activeStepIdx, guide.steps, viewMode]);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        target?.isContentEditable
      ) {
        return;
      }
      if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"].includes(e.code)) {
        e.preventDefault();
      }
      keysRef.current.add(e.code);

      if (e.code === "KeyC") {
        setCameraMode((m) => (m === "third_person" ? "cockpit" : "third_person"));
      } else if (e.code === "KeyR") {
        resetPractice();
      } else if (e.code === "Space") {
        simRef.current.handbrake = !simRef.current.handbrake;
      } else if (e.code === "KeyI") {
        simRef.current.indicator =
          simRef.current.indicator === "none"
            ? "left"
            : simRef.current.indicator === "left"
              ? "right"
              : "none";
        markAction("indicator_on");
      } else if (e.code === "KeyH") {
        simRef.current.indicator = simRef.current.indicator === "hazard" ? "none" : "hazard";
      } else if (e.code === "KeyM") {
        markAction("mirror_check");
      } else if (e.code === "KeyB") {
        markAction("blind_spot_check");
      } else if (e.code === "Digit0") {
        simRef.current.gear = 0;
        markAction("gear_neutral");
      } else if (e.code === "Digit1") {
        simRef.current.gear = 1;
        markAction("gear_1");
      } else if (e.code === "Digit2") {
        simRef.current.gear = 2;
        markAction("gear_2");
      } else if (e.code === "Digit3") {
        simRef.current.gear = 3;
        markAction("gear_3");
      } else if (e.code === "Digit4") {
        simRef.current.gear = 4;
      } else if (e.code === "Digit5") {
        simRef.current.gear = -1;
        markAction("gear_reverse");
      }
    }
    function onKeyUp(e: KeyboardEvent) {
      keysRef.current.delete(e.code);
    }

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
    };
  }, [lesson.scenario]);

  function handleFinish() {
    const duration_seconds = Math.max(1, Math.round((Date.now() - startMsRef.current) / 1000));
    onComplete({
      duration_seconds,
      completed_actions: completedActions,
      mistakes,
      metrics: {
        max_speed_kmh: maxSpeedRef.current,
        mistakes_count: mistakes.length,
        mode: webglSupported ? "3d" : "fallback_2d",
      },
    });
  }

  const currentStep = guide.steps[activeStepIdx] ?? guide.steps[0];
  const lastMistake = mistakes[mistakes.length - 1];

  return (
    <div className="space-y-4">
      {/* Mode Switcher Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-950">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setViewMode("guide")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
              viewMode === "guide"
                ? "bg-slate-900 text-white dark:bg-brand-600"
                : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" />
            1. LEARN
          </button>
          <button
            type="button"
            onClick={() => {
              demoTimeRef.current = 0;
              setDemoTime(0);
              setDemoPlaying(true);
              setViewMode("demo");
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
              viewMode === "demo"
                ? "bg-indigo-600 text-white"
                : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
            }`}
          >
            <Video className="h-3.5 w-3.5" />
            2. WATCH
          </button>
          <button
            type="button"
            onClick={() => {
              if (onRequestStartPractice) onRequestStartPractice();
              resetPractice();
              setViewMode("practice");
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
              viewMode === "practice"
                ? "bg-emerald-600 text-white"
                : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
            }`}
          >
            <Play className="h-3.5 w-3.5" />
            3. PRACTICE
          </button>
        </div>

        <button
          type="button"
          onClick={() => setLowGraphics((v) => !v)}
          className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
        >
          <Cpu className="h-3.5 w-3.5" />
          Graphics: {lowGraphics ? "Low (Fast)" : "Standard"}
        </button>
      </div>

      {/* Mode 1: Lesson Guide */}
      {viewMode === "guide" && (
        <div className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 text-sm dark:border-slate-800 dark:bg-slate-900 md:grid-cols-2">
          <div className="space-y-3">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                1. What Will You Learn?
              </h3>
              <p className="mt-1 text-slate-700 dark:text-slate-200">{guide.whatYouLearn}</p>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                2. Why Is This Skill Important?
              </h3>
              <p className="mt-1 text-slate-700 dark:text-slate-200">{guide.whyImportant}</p>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                3. Controls To Use
              </h3>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {guide.controlsToUse.map((ctrl) => (
                  <span
                    key={ctrl}
                    className="rounded-md bg-slate-100 px-2 py-1 font-mono text-xs text-slate-800 dark:bg-slate-800 dark:text-slate-200"
                  >
                    {ctrl}
                  </span>
                ))}
              </div>
            </div>
          </div>
          <div className="space-y-3">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                4. Step-by-Step Instructions
              </h3>
              <ol className="mt-1.5 list-inside list-decimal space-y-1 text-xs text-slate-700 dark:text-slate-200">
                {guide.steps.map((st, idx) => (
                  <li key={idx}>
                    <strong>{st.title}:</strong> {st.detail}
                  </li>
                ))}
              </ol>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-red-600">
                5. Common Mistakes
              </h3>
              <ul className="mt-1 list-inside list-disc text-xs text-slate-600 dark:text-slate-300">
                {guide.commonMistakes.map((m, idx) => (
                  <li key={idx}>{m}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-600">
                6. Successful Completion
              </h3>
              <p className="mt-1 text-xs text-slate-700 dark:text-slate-200">
                {guide.successCriteria}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Mode 2 & 3: 3D Canvas (Demo or Practice) */}
      {(viewMode === "demo" || viewMode === "practice") && (
        <>
          {/* HUD Instrument Cluster */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center gap-3">
              <span>
                Speed: <strong>{telemetry.speedKmh} km/h</strong>
              </span>
              <span>
                RPM: <strong>{telemetry.rpm}</strong>
              </span>
              <span>
                Gear:{" "}
                <strong className="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">
                  {telemetry.gear === -1 ? "R" : telemetry.gear === 0 ? "N" : telemetry.gear}
                </strong>
              </span>
              <span>
                Clutch: <strong>{telemetry.clutchPct}%</strong>
              </span>
              <span>
                Brake:{" "}
                <strong className={telemetry.braking ? "text-red-600" : ""}>
                  {telemetry.braking ? "ON" : "OFF"}
                </strong>
              </span>
              <span>
                Indicator:{" "}
                <strong className={telemetry.indicator !== "none" ? "text-amber-500" : ""}>
                  {telemetry.indicator.toUpperCase()}
                </strong>
              </span>
              {lesson.scenario === "traffic_signals" && (
                <span>
                  Signal:{" "}
                  <strong
                    className={
                      telemetry.signal === "red"
                        ? "text-red-600"
                        : telemetry.signal === "yellow"
                          ? "text-amber-500"
                          : "text-emerald-600"
                    }
                  >
                    {telemetry.signal.toUpperCase()}
                  </strong>
                </span>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setCameraMode((m) => (m === "third_person" ? "cockpit" : "third_person"))
                }
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 dark:border-slate-700"
              >
                <Camera className="h-3.5 w-3.5" />
                {cameraMode === "third_person" ? "3rd Person (C)" : "RHD Cockpit (C)"}
              </button>
              {viewMode === "practice" && (
                <>
                  <button
                    type="button"
                    onClick={() => setInstructionsPaused((p) => !p)}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 dark:border-slate-700"
                  >
                    {instructionsPaused ? (
                      <>
                        <Play className="h-3.5 w-3.5" /> Resume Practice
                      </>
                    ) : (
                      <>
                        <Pause className="h-3.5 w-3.5" /> Pause Instructions
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={resetPractice}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 dark:border-slate-700"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Retry (R)
                  </button>
                </>
              )}
            </div>
          </div>

          {/* Demo Controls */}
          {viewMode === "demo" && (
            <div className="space-y-2 rounded-xl border border-indigo-200 bg-indigo-50/70 p-3 text-xs dark:border-indigo-900 dark:bg-indigo-950/40">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold text-indigo-900 dark:text-indigo-200">
                  Animated Demonstration: {demoStepLabel || "Starting..."}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setDemoPlaying((p) => !p)}
                    className="inline-flex items-center gap-1 rounded bg-indigo-600 px-2.5 py-1 font-medium text-white"
                  >
                    {demoPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                    {demoPlaying ? "Pause" : "Play"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      demoTimeRef.current = 0;
                      setDemoTime(0);
                      setDemoPlaying(true);
                    }}
                    className="inline-flex items-center gap-1 rounded border border-indigo-300 bg-white px-2.5 py-1 text-indigo-800 dark:border-indigo-700 dark:bg-slate-900 dark:text-indigo-200"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Replay
                  </button>
                  {onExit && (
                    <button
                      type="button"
                      onClick={onExit}
                      className="rounded border border-slate-300 bg-white px-2.5 py-1 text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    >
                      Exit
                    </button>
                  )}
                </div>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-indigo-200 dark:bg-indigo-900">
                <div
                  className="h-full bg-indigo-600 transition-all"
                  style={{
                    width: `${Math.min(100, Math.round((demoTime / guide.demoDurationSec) * 100))}%`,
                  }}
                />
              </div>
            </div>
          )}

          {/* 3D Canvas with Non-Obstructing In-Game Learning Overlay */}
          {webglSupported ? (
            <div className="relative h-[420px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-900 dark:border-slate-800">
              {viewMode === "practice" && (
                <div className="pointer-events-auto absolute left-3 top-3 z-10 max-w-md rounded-xl border border-slate-700/80 bg-slate-950/85 p-3 text-xs text-slate-100 backdrop-blur">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold uppercase tracking-wide text-emerald-400">
                      {lesson.title} — Step {activeStepIdx + 1} of {guide.steps.length}
                    </span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-amber-300">
                      {currentStep.requiredControl}
                    </span>
                  </div>
                  <p className="mt-1 font-semibold text-white">{currentStep.title}</p>
                  <p className="mt-0.5 text-slate-300">{currentStep.detail}</p>
                  <div className="mt-2 flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      {(lesson.scenario === "overtaking_and_lane_changing" ||
                        lesson.scenario === "lane_discipline") && (
                        <>
                          <button
                            type="button"
                            onClick={() => markAction("mirror_check")}
                            className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-0.5 text-[11px] hover:bg-slate-700"
                          >
                            <Eye className="h-3 w-3" /> Mirrors (M)
                          </button>
                          <button
                            type="button"
                            onClick={() => markAction("blind_spot_check")}
                            className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-0.5 text-[11px] hover:bg-slate-700"
                          >
                            Blind Spot (B)
                          </button>
                        </>
                      )}
                    </div>
                    {activeStepIdx < guide.steps.length - 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          setActiveStepIdx((i) => Math.min(guide.steps.length - 1, i + 1))
                        }
                        className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-0.5 text-[11px] font-medium text-white hover:bg-emerald-500"
                      >
                        Next Step <ChevronRight className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                </div>
              )}

              {viewMode === "practice" && lastMistake && (
                <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-10 flex items-center gap-2 rounded-lg border border-red-500/60 bg-red-950/90 px-3 py-2 text-xs text-red-100">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />
                  <span>
                    <strong>Mistake ({lastMistake.occurred_at_sec}s):</strong>{" "}
                    {lastMistake.description}
                  </span>
                </div>
              )}

              <Canvas
                shadows={!lowGraphics}
                dpr={lowGraphics ? 1 : [1, 1.5]}
                camera={{ position: [getInitialLaneX(lesson.scenario), 3.4, 6.8], fov: 55 }}
              >
                <TrainingScene
                  lesson={lesson}
                  viewMode={viewMode}
                  instructionsPaused={instructionsPaused}
                  demoPlaying={demoPlaying}
                  demoTimeRef={demoTimeRef}
                  onDemoProgress={(t, lbl) => {
                    if (Math.abs(t - demoTime) > 0.12) setDemoTime(t);
                    if (lbl !== demoStepLabel) setDemoStepLabel(lbl);
                  }}
                  cameraMode={cameraMode}
                  lowGraphics={lowGraphics}
                  keysRef={keysRef}
                  simRef={simRef}
                  oncomingZRef={oncomingZRef}
                  onTelemetryUpdate={setTelemetry}
                  onAction={markAction}
                  onMistake={recordMistake}
                  resetSignal={resetSignal}
                />
              </Canvas>
            </div>
          ) : (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-5 text-sm dark:border-amber-800 dark:bg-amber-950/40">
              <h4 className="font-semibold text-amber-800 dark:text-amber-300">
                WebGL Unavailable — Interactive Step Practice Mode
              </h4>
              <p className="mt-1 text-xs text-amber-700 dark:text-amber-200">
                Complete each guided step below to practice the lesson sequence safely.
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {lesson.steps.map((s) => (
                  <button
                    key={s.expected_action}
                    type="button"
                    onClick={() => markAction(s.expected_action)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                      completedActions.includes(s.expected_action)
                        ? "bg-emerald-600 text-white"
                        : "bg-white text-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    }`}
                  >
                    {s.instruction}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Practice Checklist & Finish */}
          {viewMode === "practice" && (
            <div className="grid gap-4 rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900 md:grid-cols-2">
              <div>
                <h4 className="mb-2 font-semibold">Lesson Objectives</h4>
                <ul className="space-y-1">
                  {lesson.steps.map((s) => {
                    const done = completedActions.includes(s.expected_action);
                    return (
                      <li key={s.expected_action} className="flex items-center gap-2">
                        <CheckCircle2
                          className={`h-4 w-4 ${done ? "text-emerald-600" : "text-slate-300"}`}
                        />
                        <span className={done ? "line-through text-slate-400" : ""}>
                          {s.instruction}
                        </span>
                      </li>
                    );
                  })}
                </ul>
                <p className="mt-2 text-[11px] text-slate-500">
                  Controls: W/S (Throttle/Brake) · A/D (Steer) · Q (Clutch) · Space (Handbrake) ·
                  0 (Neutral) · 1-5 (Gears/Rev) · M (Mirrors) · B (Blind Spot) · I (Indicator) · C
                  (RHD Cockpit/3rd Person) · R (Retry)
                </p>
              </div>
              <div className="flex flex-col justify-between">
                <div>
                  <h4 className="mb-1 font-semibold">Recorded Mistakes ({mistakes.length})</h4>
                  {mistakes.length === 0 ? (
                    <p className="text-slate-500">No mistakes detected so far.</p>
                  ) : (
                    <ul className="list-inside list-disc text-red-600">
                      {mistakes.slice(-4).map((m, idx) => (
                        <li key={idx}>
                          [{m.occurred_at_sec}s] {m.description}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleFinish}
                  className="mt-3 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                >
                  {submitting ? "Submitting Score..." : "Finish Lesson & Save Score"}
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
