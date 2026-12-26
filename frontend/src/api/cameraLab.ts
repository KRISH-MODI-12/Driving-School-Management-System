import { apiRequest } from "./client";

export type CameraDetectorMode = "opencv" | "yolo" | "mediapipe" | "combined";

export interface OpenCVDiagnosticResult {
  available: boolean;
  width: number;
  height: number;
  mean_brightness: number;
  sharpness_score: number;
  quality_label: string;
  motion_detected: boolean | null;
  motion_score: number | null;
  processing_time_ms: number;
  error: string | null;
}

export interface YoloDetectionBox {
  label: string;
  confidence: number;
  bbox: number[];
}

export interface YoloDiagnosticResult {
  available: boolean;
  model_loaded: boolean;
  model_name: string;
  execution_mode: string;
  supported_classes: string[];
  detections: YoloDetectionBox[];
  inference_time_ms: number;
  error: string | null;
}

export interface MediaPipeDiagnosticResult {
  available: boolean;
  pose_initialized: boolean;
  visible_landmarks_count: number;
  total_landmarks: number;
  avg_visibility: number | null;
  processing_time_ms: number;
  error: string | null;
}

export interface CameraLabCapabilities {
  opencv_available: boolean;
  yolo_available: boolean;
  mediapipe_available: boolean;
  gpu_configured: boolean;
  max_frame_mb: number;
  supported_formats: string[];
}

export interface CameraLabTestResponse {
  detector_mode: CameraDetectorMode;
  consent_verified: boolean;
  frame_stored: boolean;
  opencv: OpenCVDiagnosticResult | null;
  yolo: YoloDiagnosticResult | null;
  mediapipe: MediaPipeDiagnosticResult | null;
  privacy_notice: string;
}

export const cameraLabApi = {
  capabilities: () => apiRequest<CameraLabCapabilities>("/camera-lab/capabilities"),
  runTest: (payload: {
    consent_granted: boolean;
    detector_mode: CameraDetectorMode;
    frame: Blob;
    prev_frame?: Blob | null;
  }) => {
    const form = new FormData();
    form.append("consent_granted", String(payload.consent_granted));
    form.append("detector_mode", payload.detector_mode);
    form.append("frame", payload.frame, "frame.jpg");
    if (payload.prev_frame) {
      form.append("prev_frame", payload.prev_frame, "prev_frame.jpg");
    }
    return apiRequest<CameraLabTestResponse>("/camera-lab/test", {
      method: "POST",
      body: form,
    });
  },
  runStudentTest: (payload: {
    consent_granted: boolean;
    detector_mode: CameraDetectorMode;
    frame: Blob;
    prev_frame?: Blob | null;
  }) => {
    const form = new FormData();
    form.append("consent_granted", String(payload.consent_granted));
    form.append("detector_mode", payload.detector_mode);
    form.append("frame", payload.frame, "frame.jpg");
    if (payload.prev_frame) {
      form.append("prev_frame", payload.prev_frame, "prev_frame.jpg");
    }
    return apiRequest<CameraLabTestResponse>("/camera-lab/student-test", {
      method: "POST",
      body: form,
    });
  },
};
