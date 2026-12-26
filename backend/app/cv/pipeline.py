"""Sequential, memory-safe video analysis pipeline with sampled frame processing."""

from __future__ import annotations

import gc
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover - optional CV profile
    cv2 = None  # type: ignore
    np = None  # type: ignore

from app.cv.detectors import (
    BasicDrivingEventAnalyzer,
    HeuristicSeatbeltDetector,
    LazyMediaPipePoseEstimator,
    LazyYoloObjectDetector,
    OpenCVRoadSceneAnalyzer,
    PoseDriverOrientationAnalyzer,
    PoseSteeringHandAnalyzer,
)
from app.cv.interfaces import DetectionObservation


@dataclass
class PipelineOutput:
    frames_analyzed: int
    duration_seconds: float
    processing_time_ms: int
    seatbelt_status: str
    dominant_head_orientation: str
    hand_position_status: str
    posture_status: str
    events: list[DetectionObservation] = field(default_factory=list)
    summary_json: dict = field(default_factory=dict)


class DrivingVideoAnalysisPipeline:
    """Reusable, sequential CV pipeline optimized for low-VRAM laptops (RTX 2050 4GB / CPU)."""

    MODEL_NAME = "drivex-cv-lite"
    MODEL_VERSION = "1.0.0"

    def __init__(self, use_gpu: bool = False) -> None:
        self.use_gpu = use_gpu
        self.object_detector = LazyYoloObjectDetector(use_gpu=use_gpu)
        self.pose_estimator = LazyMediaPipePoseEstimator()
        self.seatbelt_detector = HeuristicSeatbeltDetector()
        self.orientation_analyzer = PoseDriverOrientationAnalyzer()
        self.hand_analyzer = PoseSteeringHandAnalyzer()
        self.road_analyzer = OpenCVRoadSceneAnalyzer()
        self.event_analyzer = BasicDrivingEventAnalyzer()

    def analyze_frame(
        self,
        frame: np.ndarray,
        prev_frame: np.ndarray | None,
        timestamp_sec: float,
        confidence_threshold: float,
    ) -> tuple[list[DetectionObservation], dict[str, str]]:
        """Analyze a single resized BGR frame sequentially."""
        events: list[DetectionObservation] = []

        # 1. Pose estimation
        pose_data = self.pose_estimator.estimate(frame, confidence_threshold)
        seatbelt = self.seatbelt_detector.analyze(frame, pose_data, confidence_threshold)
        head = self.orientation_analyzer.analyze(frame, pose_data, confidence_threshold)
        posture = self.orientation_analyzer.analyze_posture(pose_data, confidence_threshold)
        hands = self.hand_analyzer.analyze(frame, pose_data, confidence_threshold)

        # 2. Object & road scene detection
        objs = self.object_detector.detect(frame, confidence_threshold)
        road_obs = self.road_analyzer.analyze(frame, objs, confidence_threshold)

        # 3. Inferred driving events
        motion_events = self.event_analyzer.analyze(
            prev_frame, frame, objs, timestamp_sec, confidence_threshold
        )

        for obs in [*road_obs, *motion_events]:
            obs.timestamp_sec = round(timestamp_sec, 2)
            events.append(obs)

        # Record notable cabin observations as timestamped events when confidence meets threshold
        for cabin_obs in (seatbelt, head, hands, posture):
            if cabin_obs.confidence >= confidence_threshold:
                cabin_obs.timestamp_sec = round(timestamp_sec, 2)
                events.append(cabin_obs)

        frame_labels = {
            "seatbelt": seatbelt.label,
            "head": head.label,
            "hands": hands.label,
            "posture": posture.label,
        }
        return events, frame_labels

    def process_video(
        self,
        video_path: Path,
        *,
        sample_fps: float = 1.0,
        process_width: int = 640,
        confidence_threshold: float = 0.45,
        max_duration_sec: int = 600,
        progress_callback: Callable[[int], None] | None = None,
    ) -> PipelineOutput:
        """Process a recorded video file using sampled frames."""
        t0 = time.perf_counter()
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise RuntimeError(f"Could not open video file: {video_path.name}")

        try:
            native_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            duration_sec = (total_frames / native_fps) if native_fps > 0 else 0.0
            if duration_sec > max_duration_sec:
                raise ValueError(
                    f"Video duration ({duration_sec:.1f}s) exceeds maximum allowed ({max_duration_sec}s)."
                )

            frame_step = max(1, int(round(native_fps / max(0.2, sample_fps))))
            idx = 0
            frames_analyzed = 0
            prev_frame: np.ndarray | None = None

            all_events: list[DetectionObservation] = []
            seatbelt_votes: Counter[str] = Counter()
            head_votes: Counter[str] = Counter()
            hand_votes: Counter[str] = Counter()
            posture_votes: Counter[str] = Counter()

            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if idx % frame_step == 0:
                    h, w = frame.shape[:2]
                    if w > process_width:
                        new_h = max(1, int(h * (process_width / w)))
                        frame = cv2.resize(frame, (process_width, new_h), interpolation=cv2.INTER_AREA)

                    ts = idx / native_fps if native_fps > 0 else float(frames_analyzed)
                    frame_events, labels = self.analyze_frame(
                        frame, prev_frame, ts, confidence_threshold
                    )
                    all_events.extend(frame_events)
                    seatbelt_votes[labels["seatbelt"]] += 1
                    head_votes[labels["head"]] += 1
                    hand_votes[labels["hands"]] += 1
                    posture_votes[labels["posture"]] += 1

                    prev_frame = frame
                    frames_analyzed += 1

                    if progress_callback and total_frames > 0:
                        pct = min(95, int((idx / total_frames) * 100))
                        progress_callback(pct)
                idx += 1
        finally:
            cap.release()
            gc.collect()

        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        def _top(counter: Counter[str], default: str) -> str:
            return counter.most_common(1)[0][0] if counter else default

        return PipelineOutput(
            frames_analyzed=frames_analyzed,
            duration_seconds=round(duration_sec, 2),
            processing_time_ms=elapsed_ms,
            seatbelt_status=_top(seatbelt_votes, "insufficient_visibility"),
            dominant_head_orientation=_top(head_votes, "uncertain"),
            hand_position_status=_top(hand_votes, "insufficient_visibility"),
            posture_status=_top(posture_votes, "insufficient_visibility"),
            events=all_events[:250],
            summary_json={
                "seatbelt_distribution": dict(seatbelt_votes),
                "head_orientation_distribution": dict(head_votes),
                "hand_position_distribution": dict(hand_votes),
                "posture_distribution": dict(posture_votes),
                "disclaimer": "Educational observations only; requires human instructor review.",
            },
        )
