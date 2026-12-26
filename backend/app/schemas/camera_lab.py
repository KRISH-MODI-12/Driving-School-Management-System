"""Pydantic schemas for Admin Camera & AI Detection Lab."""

from typing import Literal

from pydantic import BaseModel


class OpenCVDiagnosticResult(BaseModel):
    available: bool = True
    width: int
    height: int
    mean_brightness: float
    sharpness_score: float
    quality_label: str
    motion_detected: bool | None = None
    motion_score: float | None = None
    processing_time_ms: float
    error: str | None = None


class YoloDetectionBox(BaseModel):
    label: str
    confidence: float
    bbox: list[float]  # [x1, y1, x2, y2]


class YoloDiagnosticResult(BaseModel):
    available: bool
    model_loaded: bool
    model_name: str
    execution_mode: str  # "gpu" | "cpu" | "unavailable"
    supported_classes: list[str]
    detections: list[YoloDetectionBox]
    inference_time_ms: float
    error: str | None = None


class MediaPipeDiagnosticResult(BaseModel):
    available: bool
    pose_initialized: bool
    visible_landmarks_count: int
    total_landmarks: int
    avg_visibility: float | None = None
    processing_time_ms: float
    error: str | None = None


class CameraLabTestResponse(BaseModel):
    detector_mode: Literal["opencv", "yolo", "mediapipe", "combined"]
    consent_verified: bool
    frame_stored: bool = False
    opencv: OpenCVDiagnosticResult | None = None
    yolo: YoloDiagnosticResult | None = None
    mediapipe: MediaPipeDiagnosticResult | None = None
    privacy_notice: str = (
        "Diagnostic frames are processed in memory only and are never saved or used for face recognition."
    )


class CameraLabCapabilitiesOut(BaseModel):
    opencv_available: bool
    yolo_available: bool
    mediapipe_available: bool
    gpu_configured: bool
    max_frame_mb: int
    supported_formats: list[str]
