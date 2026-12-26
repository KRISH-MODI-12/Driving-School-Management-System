import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CheckCircle2, Play, ShieldAlert, Square, VideoOff } from "lucide-react";
import {
  cameraLabApi,
  type CameraDetectorMode,
  type CameraLabCapabilities,
  type CameraLabTestResponse,
} from "../api/cameraLab";

export function CameraLabPanel({ isStudent = false }: { isStudent?: boolean }) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const prevFrameRef = useRef<Blob | null>(null);
  const fpsTimerRef = useRef<number | null>(null);

  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>("");
  const [permissionStatus, setPermissionStatus] = useState<
    "idle" | "requesting" | "granted" | "denied" | "unavailable"
  >("idle");
  const [cameraActive, setCameraActive] = useState(false);
  const [resolution, setResolution] = useState<string>("—");
  const [captureFps, setCaptureFps] = useState<number>(0);

  const [consentGranted, setConsentGranted] = useState(false);
  const [detectorMode, setDetectorMode] = useState<CameraDetectorMode>("combined");
  const [capabilities, setCapabilities] = useState<CameraLabCapabilities | null>(null);
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<CameraLabTestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const stopCamera = useCallback(() => {
    if (fpsTimerRef.current !== null) {
      window.clearInterval(fpsTimerRef.current);
      fpsTimerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    prevFrameRef.current = null;
    setCameraActive(false);
    setCaptureFps(0);
    setResolution("—");
  }, []);

  useEffect(() => {
    cameraLabApi
      .capabilities()
      .then(setCapabilities)
      .catch(() => setCapabilities(null));
  }, []);

  useEffect(() => {
    // Privacy guarantee: always stop camera immediately when leaving the page
    return () => {
      stopCamera();
    };
  }, [stopCamera]);

  const refreshDevices = async () => {
    if (!navigator.mediaDevices?.enumerateDevices) return;
    const all = await navigator.mediaDevices.enumerateDevices();
    const cams = all.filter((d) => d.kind === "videoinput");
    setDevices(cams);
    if (!selectedDeviceId && cams.length > 0) {
      setSelectedDeviceId(cams[0].deviceId);
    }
  };

  const startCamera = async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setPermissionStatus("unavailable");
      setError("Browser getUserMedia API is unavailable. Use a modern browser on localhost or HTTPS.");
      return;
    }
    stopCamera();
    setPermissionStatus("requesting");
    try {
      const constraints: MediaStreamConstraints = {
        video: selectedDeviceId
          ? { deviceId: { exact: selectedDeviceId }, width: { ideal: 640 }, height: { ideal: 480 } }
          : { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      setPermissionStatus("granted");
      setCameraActive(true);
      await refreshDevices();

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      const track = stream.getVideoTracks()[0];
      const settings = track?.getSettings();
      if (settings?.width && settings?.height) {
        setResolution(`${settings.width} × ${settings.height}`);
      }
      setCaptureFps(Math.round(settings?.frameRate || 15));

      let lastFrames = 0;
      fpsTimerRef.current = window.setInterval(() => {
        const v = videoRef.current as (HTMLVideoElement & { webkitDecodedFrameCount?: number }) | null;
        if (v && typeof v.webkitDecodedFrameCount === "number") {
          const delta = v.webkitDecodedFrameCount - lastFrames;
          lastFrames = v.webkitDecodedFrameCount;
          if (delta > 0) setCaptureFps(delta);
        }
        if (v && v.videoWidth && v.videoHeight) {
          setResolution(`${v.videoWidth} × ${v.videoHeight}`);
        }
      }, 1000);
    } catch (err: unknown) {
      const domErr = err as { name?: string; message?: string };
      if (domErr?.name === "NotAllowedError" || domErr?.name === "PermissionDeniedError") {
        setPermissionStatus("denied");
        setError("Camera permission was denied. Allow webcam access in your browser site settings.");
      } else if (domErr?.name === "NotFoundError" || domErr?.name === "DevicesNotFoundError") {
        setPermissionStatus("unavailable");
        setError("No webcam device was detected on this machine.");
      } else {
        setPermissionStatus("unavailable");
        setError(domErr?.message || "Unable to access webcam.");
      }
    }
  };

  const captureSampleBlob = async (): Promise<Blob> => {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) {
      throw new Error("Camera preview is not ready yet.");
    }
    const canvas = canvasRef.current || document.createElement("canvas");
    canvasRef.current = canvas;
    const targetW = Math.min(640, video.videoWidth);
    const targetH = Math.round((video.videoHeight / video.videoWidth) * targetW);
    canvas.width = targetW;
    canvas.height = targetH;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas 2D context unavailable.");
    ctx.drawImage(video, 0, 0, targetW, targetH);
    return new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error("Failed to encode sampled frame."))),
        "image/jpeg",
        0.85
      );
    });
  };

  const handleRunTest = async () => {
    setError(null);
    if (!cameraActive) {
      setError("Start the camera before running a detection test.");
      return;
    }
    if (!consentGranted) {
      setError("Please confirm explicit operator consent before running detection.");
      return;
    }
    setTesting(true);
    try {
      const frameBlob = await captureSampleBlob();
      const fn = isStudent ? cameraLabApi.runStudentTest : cameraLabApi.runTest;
      const res = await fn({
        consent_granted: true,
        detector_mode: detectorMode,
        frame: frameBlob,
        prev_frame: prevFrameRef.current,
      });
      prevFrameRef.current = frameBlob;
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Detection test failed.");
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
        <div className="flex items-start gap-2">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">
              {isStudent
                ? "Student AI Driving Analysis Lab — Privacy & Safety Notice"
                : "Controlled Diagnostic Lab — Privacy & Safety Notice"}
            </p>
            <p className="mt-1">
              {isStudent
                ? "Enrollment-gated educational camera analysis. No automatic recording, no disk storage of frames, no face recognition, and results are advisory only."
                : "Admin-only webcam diagnostics. No automatic recording, no disk storage of frames, no face recognition, and results are never used for student scoring or punishment."}{" "}
              Browser camera access is supported on <code className="font-mono">localhost</code> /{" "}
              <code className="font-mono">127.0.0.1</code> and HTTPS origins.
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left: Webcam Controls & Live Preview */}
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-semibold">
              <Camera className="h-4 w-4 text-blue-600" />
              Laptop Webcam Preview
            </h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                cameraActive
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                  : permissionStatus === "denied"
                    ? "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300"
                    : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              {cameraActive ? "Connected" : `Status: ${permissionStatus}`}
            </span>
          </div>

          <div className="relative aspect-video overflow-hidden rounded-lg bg-slate-950 flex items-center justify-center">
            <video
              ref={videoRef}
              muted
              playsInline
              className={`h-full w-full object-contain ${cameraActive ? "block" : "hidden"}`}
            />
            {!cameraActive && (
              <div className="flex flex-col items-center gap-2 text-slate-400 text-xs">
                <VideoOff className="h-8 w-8" />
                <span>Camera inactive — click Start Camera to preview</span>
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/70">
              <span className="text-slate-500">Resolution:</span>{" "}
              <span className="font-semibold">{resolution}</span>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/70">
              <span className="text-slate-500">Capture FPS:</span>{" "}
              <span className="font-semibold">{cameraActive ? `${captureFps} fps` : "—"}</span>
            </div>
          </div>

          {devices.length > 0 && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Camera Device
              </label>
              <select
                value={selectedDeviceId}
                onChange={(e) => setSelectedDeviceId(e.target.value)}
                disabled={cameraActive}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
              >
                {devices.map((d, i) => (
                  <option key={d.deviceId || i} value={d.deviceId}>
                    {d.label || `Camera ${i + 1}`}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={startCamera}
              disabled={cameraActive}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              Start Camera
            </button>
            <button
              type="button"
              onClick={stopCamera}
              disabled={!cameraActive}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-medium hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <Square className="h-3.5 w-3.5" />
              Stop Camera
            </button>
          </div>
        </div>

        {/* Right: Detection Testing Controls & Results */}
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">AI Detection Diagnostics</h2>

          {capabilities && (
            <div className="grid grid-cols-3 gap-2 text-xs">
              <div className="rounded-lg border border-slate-200 p-2 dark:border-slate-800">
                OpenCV: <strong>{capabilities.opencv_available ? "Ready" : "Missing"}</strong>
              </div>
              <div className="rounded-lg border border-slate-200 p-2 dark:border-slate-800">
                YOLO: <strong>{capabilities.yolo_available ? "Ready" : "Unavailable"}</strong>
              </div>
              <div className="rounded-lg border border-slate-200 p-2 dark:border-slate-800">
                MediaPipe: <strong>{capabilities.mediapipe_available ? "Ready" : "Unavailable"}</strong>
              </div>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Diagnostic Mode
            </label>
            <select
              value={detectorMode}
              onChange={(e) => setDetectorMode(e.target.value as CameraDetectorMode)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="combined">Combined Sequential Test (OpenCV + YOLO + MediaPipe)</option>
              <option value="opencv">OpenCV Frame & Motion Only</option>
              <option value="yolo">YOLO Object Detector Only</option>
              <option value="mediapipe">MediaPipe Pose Only</option>
            </select>
          </div>

          <label className="flex items-start gap-2 rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
            <input
              type="checkbox"
              checked={consentGranted}
              onChange={(e) => setConsentGranted(e.target.checked)}
              className="mt-0.5"
            />
            <span>
              I confirm explicit consent to sample a single frame in-memory for diagnostic testing
              (not recorded or stored).
            </span>
          </label>

          <button
            type="button"
            onClick={handleRunTest}
            disabled={!cameraActive || !consentGranted || testing}
            className="w-full rounded-lg bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {testing ? "Running Backend Detection Test..." : "Run Detection Test"}
          </button>

          {result && (
            <div className="space-y-3 pt-2 text-xs">
              <div className="flex items-center gap-1.5 text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="h-4 w-4" />
                <span>{result.privacy_notice}</span>
              </div>

              {result.opencv && (
                <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold">OpenCV Frame Diagnostics</p>
                  <p className="mt-1 text-slate-600 dark:text-slate-300">
                    Dimensions: {result.opencv.width}×{result.opencv.height} · Brightness:{" "}
                    {result.opencv.mean_brightness} · Sharpness: {result.opencv.sharpness_score} (
                    {result.opencv.quality_label}) · Time: {result.opencv.processing_time_ms} ms
                  </p>
                  <p className="mt-0.5 text-slate-500">
                    Motion:{" "}
                    {result.opencv.motion_detected === null
                      ? "Run a second sample to compare motion"
                      : `${result.opencv.motion_detected ? "Detected" : "Minimal"} (diff=${result.opencv.motion_score})`}
                  </p>
                </div>
              )}

              {result.yolo && (
                <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold">
                    YOLO ({result.yolo.model_name}) —{" "}
                    {result.yolo.available ? `Mode: ${result.yolo.execution_mode.toUpperCase()}` : "Unavailable"}
                  </p>
                  {result.yolo.error ? (
                    <p className="mt-1 text-amber-700 dark:text-amber-300">{result.yolo.error}</p>
                  ) : (
                    <>
                      <p className="mt-1 text-slate-600 dark:text-slate-300">
                        Detections: {result.yolo.detections.length} · Inference:{" "}
                        {result.yolo.inference_time_ms} ms
                      </p>
                      {result.yolo.detections.length > 0 && (
                        <ul className="mt-1 list-disc pl-4 text-slate-500">
                          {result.yolo.detections.slice(0, 6).map((d, idx) => (
                            <li key={idx}>
                              {d.label} ({Math.round(d.confidence * 100)}%) bbox [
                              {d.bbox.join(", ")}]
                            </li>
                          ))}
                        </ul>
                      )}
                    </>
                  )}
                </div>
              )}

              {result.mediapipe && (
                <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold">
                    MediaPipe Pose — {result.mediapipe.available ? "Initialized" : "Unavailable"}
                  </p>
                  {result.mediapipe.error ? (
                    <p className="mt-1 text-amber-700 dark:text-amber-300">
                      {result.mediapipe.error}
                    </p>
                  ) : (
                    <p className="mt-1 text-slate-600 dark:text-slate-300">
                      Visible landmarks: {result.mediapipe.visible_landmarks_count} /{" "}
                      {result.mediapipe.total_landmarks} · Avg visibility:{" "}
                      {result.mediapipe.avg_visibility ?? "—"} · Time:{" "}
                      {result.mediapipe.processing_time_ms} ms
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
