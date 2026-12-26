"""Admin-only Camera & AI Detection Lab diagnostic service (in-memory only, zero storage)."""

from __future__ import annotations

import time
from typing import Literal

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover - optional CV profile
    cv2 = None  # type: ignore
    np = None  # type: ignore

from fastapi import HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.models.user import User
from app.schemas.camera_lab import (
    CameraLabCapabilitiesOut,
    CameraLabTestResponse,
    MediaPipeDiagnosticResult,
    OpenCVDiagnosticResult,
    YoloDetectionBox,
    YoloDiagnosticResult,
)
from app.services.driving_analysis_service import get_cv_pipeline

ALLOWED_FRAME_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FRAME_BYTES = 4 * 1024 * 1024  # 4 MB cap per sampled frame


def _matches_image_magic(mime_type: str, data: bytes) -> bool:
    if mime_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


async def _decode_validated_frame(upload: UploadFile) -> np.ndarray:
    mime = (upload.content_type or "").lower()
    if mime not in ALLOWED_FRAME_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported frame format. Allowed: JPEG, PNG, WEBP.",
        )

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_FRAME_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Sampled frame exceeds 4 MB limit.",
            )
        chunks.append(chunk)

    raw = b"".join(chunks)
    if not raw or not _matches_image_magic(mime, raw):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image signature.",
        )

    arr = np.frombuffer(raw, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None or frame.size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OpenCV could not decode the uploaded frame.",
        )
    return frame


def _run_opencv_diagnostic(
    frame: np.ndarray, prev_frame: np.ndarray | None
) -> OpenCVDiagnosticResult:
    t0 = time.perf_counter()
    h, w = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    if brightness < 45:
        quality = "Too dark"
    elif brightness > 225:
        quality = "Overexposed"
    elif sharpness < 35:
        quality = "Blurry / Low detail"
    else:
        quality = "Good"

    motion_detected: bool | None = None
    motion_score: float | None = None
    if prev_frame is not None:
        prev_resized = cv2.resize(prev_frame, (w, h))
        prev_gray = cv2.cvtColor(prev_resized, cv2.COLOR_BGR2GRAY)
        diff = cv2.absdiff(gray, prev_gray)
        motion_score = round(float(np.mean(diff)), 2)
        motion_detected = motion_score >= 4.0

    ms = round((time.perf_counter() - t0) * 1000, 2)
    return OpenCVDiagnosticResult(
        available=True,
        width=w,
        height=h,
        mean_brightness=round(brightness, 2),
        sharpness_score=round(sharpness, 2),
        quality_label=quality,
        motion_detected=motion_detected,
        motion_score=motion_score,
        processing_time_ms=ms,
    )


def _run_yolo_diagnostic(frame: np.ndarray) -> YoloDiagnosticResult:
    t0 = time.perf_counter()
    pipeline = get_cv_pipeline()
    detector = pipeline.object_detector
    supported_classes = ["car", "motorcycle", "bus", "truck", "traffic light", "person", "stop sign"]

    try:
        loaded = detector._ensure_loaded()
    except Exception as exc:
        return YoloDiagnosticResult(
            available=False,
            model_loaded=False,
            model_name=detector.name,
            execution_mode="unavailable",
            supported_classes=supported_classes,
            detections=[],
            inference_time_ms=round((time.perf_counter() - t0) * 1000, 2),
            error=f"YOLO initialization error: {type(exc).__name__}",
        )

    if not loaded or detector._model is None:
        return YoloDiagnosticResult(
            available=False,
            model_loaded=False,
            model_name=detector.name,
            execution_mode="unavailable",
            supported_classes=supported_classes,
            detections=[],
            inference_time_ms=round((time.perf_counter() - t0) * 1000, 2),
            error="YOLO weights (yolov8n.pt) are unavailable on this host.",
        )

    exec_mode = "gpu" if detector.use_gpu else "cpu"
    device = 0 if detector.use_gpu else "cpu"
    try:
        results = detector._model.predict(source=frame, conf=0.35, device=device, verbose=False)
    except Exception:
        exec_mode = "cpu"
        try:
            results = detector._model.predict(source=frame, conf=0.35, device="cpu", verbose=False)
        except Exception as exc:
            return YoloDiagnosticResult(
                available=True,
                model_loaded=True,
                model_name=detector.name,
                execution_mode="cpu",
                supported_classes=supported_classes,
                detections=[],
                inference_time_ms=round((time.perf_counter() - t0) * 1000, 2),
                error=f"YOLO inference failed: {type(exc).__name__}",
            )

    boxes: list[YoloDetectionBox] = []
    for res in results:
        names = res.names or {}
        for box in res.boxes:
            cls_id = int(box.cls[0])
            label = str(names.get(cls_id, "object"))
            conf = round(float(box.conf[0]), 3)
            xyxy = [round(float(v), 1) for v in box.xyxy[0].tolist()]
            boxes.append(YoloDetectionBox(label=label, confidence=conf, bbox=xyxy))

    return YoloDiagnosticResult(
        available=True,
        model_loaded=True,
        model_name=detector.name,
        execution_mode=exec_mode,
        supported_classes=supported_classes,
        detections=boxes[:25],
        inference_time_ms=round((time.perf_counter() - t0) * 1000, 2),
    )


def _run_mediapipe_diagnostic(frame: np.ndarray) -> MediaPipeDiagnosticResult:
    t0 = time.perf_counter()
    pipeline = get_cv_pipeline()
    estimator = pipeline.pose_estimator

    try:
        res = estimator.estimate(frame, 0.4)
    except Exception as exc:
        return MediaPipeDiagnosticResult(
            available=False,
            pose_initialized=False,
            visible_landmarks_count=0,
            total_landmarks=0,
            processing_time_ms=round((time.perf_counter() - t0) * 1000, 2),
            error=f"MediaPipe error: {type(exc).__name__}",
        )

    ms = round((time.perf_counter() - t0) * 1000, 2)
    if not res.get("available"):
        return MediaPipeDiagnosticResult(
            available=False,
            pose_initialized=False,
            visible_landmarks_count=0,
            total_landmarks=0,
            processing_time_ms=ms,
            error="MediaPipe Pose solutions API is unavailable in this environment.",
        )

    lms = res.get("landmarks")
    if not lms:
        return MediaPipeDiagnosticResult(
            available=True,
            pose_initialized=True,
            visible_landmarks_count=0,
            total_landmarks=33,
            avg_visibility=0.0,
            processing_time_ms=ms,
        )

    vis_vals = [float(getattr(lm, "visibility", 0.0)) for lm in lms]
    visible_count = sum(1 for v in vis_vals if v >= 0.45)
    avg_vis = round(sum(vis_vals) / len(vis_vals), 3) if vis_vals else 0.0
    return MediaPipeDiagnosticResult(
        available=True,
        pose_initialized=True,
        visible_landmarks_count=visible_count,
        total_landmarks=len(lms),
        avg_visibility=avg_vis,
        processing_time_ms=ms,
    )


def get_camera_lab_capabilities() -> CameraLabCapabilitiesOut:
    pipeline = get_cv_pipeline()
    settings = get_settings()
    yolo_ok = False
    mp_ok = False
    try:
        yolo_ok = pipeline.object_detector._ensure_loaded()
    except Exception:
        yolo_ok = False
    try:
        mp_ok = pipeline.pose_estimator._ensure_loaded()
    except Exception:
        mp_ok = False

    return CameraLabCapabilitiesOut(
        opencv_available=True,
        yolo_available=yolo_ok,
        mediapipe_available=mp_ok,
        gpu_configured=settings.CV_USE_GPU,
        max_frame_mb=4,
        supported_formats=["image/jpeg", "image/png", "image/webp"],
    )


async def run_camera_lab_test(
    db: Session,
    *,
    consent_granted: bool,
    detector_mode: Literal["opencv", "yolo", "mediapipe", "combined"],
    frame_file: UploadFile,
    prev_frame_file: UploadFile | None,
    actor: User,
    request: Request | None = None,
) -> CameraLabTestResponse:
    if not consent_granted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit operator consent is required before running camera detection tests.",
        )

    frame = await _decode_validated_frame(frame_file)
    prev_frame = await _decode_validated_frame(prev_frame_file) if prev_frame_file else None

    opencv_res = (
        _run_opencv_diagnostic(frame, prev_frame)
        if detector_mode in ("opencv", "combined")
        else None
    )
    yolo_res = _run_yolo_diagnostic(frame) if detector_mode in ("yolo", "combined") else None
    mp_res = _run_mediapipe_diagnostic(frame) if detector_mode in ("mediapipe", "combined") else None

    record_audit(
        db,
        action="camera_lab_test_run",
        resource_type="camera_lab",
        resource_id=detector_mode,
        actor_user_id=actor.id,
        details={"detector_mode": detector_mode, "frame_stored": False},
        request=request,
    )
    db.commit()

    return CameraLabTestResponse(
        detector_mode=detector_mode,
        consent_verified=True,
        frame_stored=False,
        opencv=opencv_res,
        yolo=yolo_res,
        mediapipe=mp_res,
    )
