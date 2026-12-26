"""Replaceable Computer Vision detector interfaces and structured output dataclasses."""

from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np


@dataclass
class DetectionObservation:
    module_name: str
    event_type: str
    label: str
    confidence: float
    observation_kind: str = "direct"  # direct | inferred
    timestamp_sec: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class ObjectDetector(Protocol):
    name: str
    def detect(self, frame: np.ndarray, confidence_threshold: float) -> list[DetectionObservation]: ...


class PoseEstimator(Protocol):
    name: str
    def estimate(self, frame: np.ndarray, confidence_threshold: float) -> dict[str, Any]: ...


class SeatbeltDetector(Protocol):
    def analyze(
        self, frame: np.ndarray, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation: ...


class DriverOrientationAnalyzer(Protocol):
    def analyze(
        self, frame: np.ndarray, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation: ...


class SteeringHandAnalyzer(Protocol):
    def analyze(
        self, frame: np.ndarray, pose_data: dict[str, Any], confidence_threshold: float
    ) -> DetectionObservation: ...


class RoadSceneAnalyzer(Protocol):
    def analyze(
        self, frame: np.ndarray, objects: list[DetectionObservation], confidence_threshold: float
    ) -> list[DetectionObservation]: ...


class DrivingEventAnalyzer(Protocol):
    def analyze(
        self,
        prev_frame: np.ndarray | None,
        curr_frame: np.ndarray,
        objects: list[DetectionObservation],
        timestamp_sec: float,
        confidence_threshold: float,
    ) -> list[DetectionObservation]: ...
