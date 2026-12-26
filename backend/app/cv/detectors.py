"""Lightweight, lazy-loaded CV detectors with CPU fallback and explicit uncertainty handling."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover - optional CV profile
    cv2 = None  # type: ignore
    np = None  # type: ignore

if TYPE_CHECKING:
    import numpy as np

from app.cv.interfaces import DetectionObservation


class LazyYoloObjectDetector:
    """Lazy-loaded Ultralytics YOLO nano detector (falls back gracefully if weights unavailable)."""

    name = "yolov8n"

    def __init__(self, use_gpu: bool = False) -> None:
        self.use_gpu = use_gpu
        self._model = None
        self._load_failed = False

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_failed:
            return False
        try:
            from ultralytics import YOLO  # type: ignore

            self._model = YOLO("yolov8n.pt")
            return True
        except Exception:
            self._load_failed = True
            return False

    def detect(self, frame: np.ndarray, confidence_threshold: float) -> list[DetectionObservation]:
        if not self._ensure_loaded() or self._model is None:
            return []
        device = 0 if self.use_gpu else "cpu"
        try:
            results = self._model.predict(
                source=frame, conf=confidence_threshold, device=device, verbose=False
            )
        except Exception:
            # Automatic CPU fallback if GPU inference fails
            try:
                results = self._model.predict(
                    source=frame, conf=confidence_threshold, device="cpu", verbose=False
                )
            except Exception:
                return []

        observations: list[DetectionObservation] = []
        relevant_classes = {"car", "motorcycle", "bus", "truck", "traffic light", "person", "stop sign"}
        for res in results:
            names = res.names or {}
            for box in res.boxes:
                cls_id = int(box.cls[0])
                label = str(names.get(cls_id, "object"))
                if label not in relevant_classes:
                    continue
                conf = float(box.conf[0])
                observations.append(
                    DetectionObservation(
                        module_name="object_detector",
                        event_type="road_object_detected",
                        label=label,
                        confidence=round(conf, 3),
                        observation_kind="direct",
                    )
                )
        return observations


class LazyMediaPipePoseEstimator:
    """Lazy-loaded MediaPipe pose/hand estimator with graceful CPU fallback (no face recognition)."""

    name = "mediapipe_pose"

    def __init__(self) -> None:
        self._pose = None
        self._load_failed = False

    def _ensure_loaded(self) -> bool:
        if self._pose is not None:
            return True
        if self._load_failed:
            return False
        try:
            import mediapipe as mp  # type: ignore

            if hasattr(mp, "solutions") and hasattr(mp.solutions, "pose"):
                self._pose = mp.solutions.pose.Pose(
                    static_image_mode=True,
                    model_complexity=0,
                    min_detection_confidence=0.4,
                )
                return True
            self._load_failed = True
            return False
        except Exception:
            self._load_failed = True
            return False

    def estimate(self, frame: np.ndarray, confidence_threshold: float) -> dict[str, Any]:
        if not self._ensure_loaded() or self._pose is None:
            return {"available": False, "landmarks": None}
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = self._pose.process(rgb)
            if not res.pose_landmarks:
                return {"available": True, "landmarks": None}
            lms = res.pose_landmarks.landmark
            return {"available": True, "landmarks": lms}
        except Exception:
            return {"available": False, "landmarks": None}


class HeuristicSeatbeltDetector:
    """Checks diagonal torso contrast across shoulder-to-hip when upper body is visible."""

    def analyze(
        self, frame: np.ndarray, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation:
        lms = pose_data.get("landmarks")
        if not lms:
            return DetectionObservation(
                module_name="seatbelt_detector",
                event_type="seatbelt_visibility",
                label="insufficient_visibility",
                confidence=0.0,
                observation_kind="direct",
            )

        # Left shoulder (11), right hip (24)
        sh = lms[11]
        hip = lms[24]
        if sh.visibility < confidence_threshold or hip.visibility < confidence_threshold:
            return DetectionObservation(
                module_name="seatbelt_detector",
                event_type="seatbelt_visibility",
                label="insufficient_visibility",
                confidence=round(float(min(sh.visibility, hip.visibility)), 3),
                observation_kind="direct",
            )

        h, w = frame.shape[:2]
        x1, y1 = int(np.clip(sh.x * w, 0, w - 1)), int(np.clip(sh.y * h, 0, h - 1))
        x2, y2 = int(np.clip(hip.x * w, 0, w - 1)), int(np.clip(hip.y * h, 0, h - 1))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 60, 150)

        # Sample points along the shoulder-to-hip diagonal
        xs = np.linspace(x1, x2, 24).astype(int)
        ys = np.linspace(y1, y2, 24).astype(int)
        edge_hits = float(np.mean(edges[ys, xs] > 0))
        if edge_hits >= 0.22:
            return DetectionObservation(
                module_name="seatbelt_detector",
                event_type="seatbelt_visibility",
                label="detected",
                confidence=round(min(0.85, 0.45 + edge_hits), 3),
                observation_kind="direct",
            )
        return DetectionObservation(
            module_name="seatbelt_detector",
            event_type="seatbelt_visibility",
            label="uncertain",
            confidence=round(max(0.25, edge_hits + 0.2), 3),
            observation_kind="direct",
        )


class PoseDriverOrientationAnalyzer:
    """Approximates head orientation & upper-body posture from pose landmarks (never identity)."""

    def analyze(
        self, frame: np.ndarray, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation:
        lms = pose_data.get("landmarks")
        if not lms:
            return DetectionObservation(
                module_name="driver_orientation",
                event_type="head_orientation",
                label="uncertain",
                confidence=0.0,
                observation_kind="direct",
            )

        nose = lms[0]
        left_ear = lms[7]
        right_ear = lms[8]
        left_sh = lms[11]
        right_sh = lms[12]

        vis = min(nose.visibility, left_sh.visibility, right_sh.visibility)
        if vis < confidence_threshold:
            return DetectionObservation(
                module_name="driver_orientation",
                event_type="head_orientation",
                label="uncertain",
                confidence=round(float(vis), 3),
                observation_kind="direct",
            )

        mid_sh_x = (left_sh.x + right_sh.x) / 2.0
        mid_sh_y = (left_sh.y + right_sh.y) / 2.0
        dx = nose.x - mid_sh_x
        ear_span = abs(left_ear.x - right_ear.x) + 1e-5

        if nose.y > mid_sh_y - 0.04:
            label = "looking_downward"
        elif dx / ear_span > 0.35:
            label = "looking_right"
        elif dx / ear_span < -0.35:
            label = "looking_left"
        else:
            label = "facing_forward"

        return DetectionObservation(
            module_name="driver_orientation",
            event_type="head_orientation",
            label=label,
            confidence=round(float(vis), 3),
            observation_kind="direct",
        )

    def analyze_posture(
        self, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation:
        lms = pose_data.get("landmarks")
        if not lms:
            return DetectionObservation(
                module_name="driver_posture",
                event_type="posture_observation",
                label="insufficient_visibility",
                confidence=0.0,
                observation_kind="direct",
            )
        l_sh = lms[11]
        r_sh = lms[12]
        vis = min(l_sh.visibility, r_sh.visibility)
        if vis < confidence_threshold:
            return DetectionObservation(
                module_name="driver_posture",
                event_type="posture_observation",
                label="insufficient_visibility",
                confidence=round(float(vis), 3),
                observation_kind="direct",
            )
        tilt = abs(l_sh.y - r_sh.y)
        label = "visible_leaning" if tilt > 0.08 else "upright_approximate"
        return DetectionObservation(
            module_name="driver_posture",
            event_type="posture_observation",
            label=label,
            confidence=round(float(vis), 3),
            observation_kind="direct",
        )


class PoseSteeringHandAnalyzer:
    """Estimates visible wrist presence in lower-cabin steering region."""

    def analyze(
        self, frame: np.ndarray, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation:
        lms = pose_data.get("landmarks")
        if not lms:
            return DetectionObservation(
                module_name="steering_hands",
                event_type="hand_position",
                label="insufficient_visibility",
                confidence=0.0,
                observation_kind="direct",
            )
        lw = lms[15]
        rw = lms[16]
        left_ok = lw.visibility >= confidence_threshold and 0.0 <= lw.x <= 1.0 and 0.0 <= lw.y <= 1.0
        right_ok = rw.visibility >= confidence_threshold and 0.0 <= rw.x <= 1.0 and 0.0 <= rw.y <= 1.0

        if left_ok and right_ok:
            return DetectionObservation(
                module_name="steering_hands",
                event_type="hand_position",
                label="hands_visibly_positioned",
                confidence=round(float(min(lw.visibility, rw.visibility)), 3),
                observation_kind="direct",
            )
        if left_ok or right_ok:
            return DetectionObservation(
                module_name="steering_hands",
                event_type="hand_position",
                label="one_hand_visible",
                confidence=round(float(max(lw.visibility, rw.visibility)), 3),
                observation_kind="direct",
            )
        return DetectionObservation(
            module_name="steering_hands",
            event_type="hand_position",
            label="hands_not_detected",
            confidence=0.3,
            observation_kind="direct",
        )


class OpenCVRoadSceneAnalyzer:
    """Lightweight lane-marking & road-context observation from forward-facing frames."""

    def analyze(
        self, frame: np.ndarray, objects: list[DetectionObservation], confidence_threshold: float
    ) -> list[DetectionObservation]:
        h, w = frame.shape[:2]
        roi = frame[int(h * 0.55) :, :]
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 70, 160)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=40, minLineLength=30, maxLineGap=20)

        results: list[DetectionObservation] = []
        if lines is not None and len(lines) >= 2:
            results.append(
                DetectionObservation(
                    module_name="road_scene",
                    event_type="lane_markings_visible",
                    label="lane_markings_detected",
                    confidence=0.65,
                    observation_kind="direct",
                )
            )
        for obj in objects:
            if obj.label in {"car", "truck", "bus", "motorcycle", "traffic light"} and obj.confidence >= confidence_threshold:
                results.append(obj)
        return results


class BasicDrivingEventAnalyzer:
    """Detects sudden visual frame motion (inferred event) without fabricating speed/braking."""

    def analyze(
        self,
        prev_frame: np.ndarray | None,
        curr_frame: np.ndarray,
        objects: list[DetectionObservation],
        timestamp_sec: float,
        confidence_threshold: float,
    ) -> list[DetectionObservation]:
        events: list[DetectionObservation] = []
        if prev_frame is None:
            return events

        prev_g = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
        curr_g = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY)
        diff = cv2.absdiff(prev_g, curr_g)
        motion_score = float(np.mean(diff)) / 255.0

        if motion_score >= 0.22:
            events.append(
                DetectionObservation(
                    module_name="event_analyzer",
                    event_type="sudden_visual_movement",
                    label="sudden_camera_or_scene_motion",
                    confidence=round(min(0.9, motion_score + 0.4), 3),
                    observation_kind="inferred",
                    timestamp_sec=timestamp_sec,
                )
            )
        return events
