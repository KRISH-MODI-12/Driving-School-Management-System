import React, { useEffect, useState } from "react";
import { CheckCircle2, Eye, Film, HelpCircle, Trash2, Upload, XCircle } from "lucide-react";
import { drivingAnalysisApi } from "../api/drivingAnalysis";
import { studentsApi } from "../api/students";
import { useAuth } from "../auth/AuthContext";
import { StatCard } from "../components/StatCard";
import type {
  AnalysisResult,
  CVAdminDashboard,
  ReviewDecision,
  VideoJob,
} from "../types/drivingAnalysis";
import type { Student } from "../types/student";

export function DrivingAnalysisPanel() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isInstructor = user?.role === "instructor";

  const [dash, setDash] = useState<CVAdminDashboard | null>(null);
  const [jobs, setJobs] = useState<VideoJob[]>([]);
  const [selectedResult, setSelectedResult] = useState<AnalysisResult | null>(null);
  const [students, setStudents] = useState<Student[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [uploadForm, setUploadForm] = useState({
    student_id: "",
    consent_granted: false,
    consent_purpose: "Educational driving lesson review and instructor coaching",
    sample_fps: 1.0,
    file: null as File | null,
  });

  const [overallComment, setOverallComment] = useState("");
  const [recommendedPractice, setRecommendedPractice] = useState("");

  async function loadAll(showSpinner = false) {
    if (showSpinner) setLoading(true);
    setError(null);
    try {
      const [jobList, dashData] = await Promise.all([
        drivingAnalysisApi.listJobs(),
        isAdmin ? drivingAnalysisApi.dashboard() : Promise.resolve(null),
      ]);
      setJobs(jobList);
      setDash(dashData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load driving analysis.");
    } finally {
      if (showSpinner) setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll(true);
    if (isAdmin || isInstructor) {
      studentsApi
        .list({ page: 1, page_size: 100 })
        .then((res) => setStudents(res.items))
        .catch((err) =>
          setError(err instanceof Error ? err.message : "Failed to load student list.")
        );
    }
  }, [isAdmin, isInstructor]);

  useEffect(() => {
    const hasActive = jobs.some((j) => j.status === "queued" || j.status === "processing");
    if (!hasActive) return;
    const timer = window.setInterval(() => {
      void loadAll(false);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [jobs]);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadForm.file || !uploadForm.student_id) return;
    setSubmitting(true);
    setError(null);
    try {
      await drivingAnalysisApi.uploadVideo({
        student_id: Number(uploadForm.student_id),
        consent_granted: uploadForm.consent_granted,
        consent_purpose: uploadForm.consent_purpose,
        sample_fps: uploadForm.sample_fps,
        file: uploadForm.file,
      });
      setUploadForm({ ...uploadForm, file: null, consent_granted: false });
      await loadAll(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Video upload failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleOpenResult(resultId: number) {
    setError(null);
    try {
      setSelectedResult(await drivingAnalysisApi.getResult(resultId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load analysis result.");
    }
  }

  async function handleReviewEvent(eventId: number, decision: ReviewDecision) {
    if (!selectedResult) return;
    setError(null);
    try {
      await drivingAnalysisApi.reviewEvent(eventId, decision);
      await handleOpenResult(selectedResult.id);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save review.");
    }
  }

  async function handleSaveOverallReview(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedResult) return;
    setError(null);
    try {
      await drivingAnalysisApi.addOverallReview(selectedResult.id, {
        comments: overallComment || undefined,
        recommended_practice: recommendedPractice || undefined,
      });
      setOverallComment("");
      setRecommendedPractice("");
      await handleOpenResult(selectedResult.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save overall review.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
        <strong>Educational Assistance Only:</strong> Computer vision outputs are approximate
        observations requiring human instructor review. They never auto-fail students or alter
        official driving skill ratings.
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {dash && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Completed Analyses"
            value={dash.completed_analyses}
            hint={`${dash.queued_jobs + dash.processing_jobs} queued/processing · ${dash.failed_analyses} failed`}
            icon={<Film className="h-5 w-5" />}
          />
          <StatCard
            label="Pending Event Reviews"
            value={dash.pending_event_reviews}
            hint="Awaiting human instructor review"
            icon={<Eye className="h-5 w-5" />}
          />
          <StatCard
            label="Avg Processing Time"
            value={`${dash.avg_processing_time_ms} ms`}
            hint="Sampled frame pipeline"
          />
          <StatCard
            label="Stored Videos"
            value={dash.total_videos}
            hint="Protected non-public storage"
          />
        </div>
      )}

      {/* Upload Form */}
      {(isAdmin || isInstructor) && (
        <form
          onSubmit={(e) => void handleUpload(e)}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <h3 className="text-sm font-semibold">Upload Recorded Driving Video for CV Analysis</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Recorded-video analysis only (live webcam / RTSP streaming is not enabled). Supported
            formats: MP4, WebM, MOV, AVI (max 100 MB, up to 10 min). Explicit student consent is
            required before queueing.
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <select
              required
              value={uploadForm.student_id}
              onChange={(e) => setUploadForm({ ...uploadForm, student_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Student *</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.student_code})
                </option>
              ))}
            </select>
            <input
              type="file"
              required
              accept="video/mp4,video/webm,video/quicktime,video/x-msvideo"
              onChange={(e) =>
                setUploadForm({ ...uploadForm, file: e.target.files?.[0] || null })
              }
              className="text-xs"
            />
            <select
              value={uploadForm.sample_fps}
              onChange={(e) =>
                setUploadForm({ ...uploadForm, sample_fps: Number(e.target.value) })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value={0.5}>0.5 FPS (Lightest)</option>
              <option value={1}>1.0 FPS (Default)</option>
              <option value={2}>2.0 FPS</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
            <input
              type="checkbox"
              required
              checked={uploadForm.consent_granted}
              onChange={(e) =>
                setUploadForm({ ...uploadForm, consent_granted: e.target.checked })
              }
            />
            I confirm explicit student consent has been obtained for educational driving video
            analysis (no face recognition).
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            {submitting ? "Uploading..." : "Upload & Queue Analysis"}
          </button>
        </form>
      )}

      {/* Jobs Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Job</th>
              <th className="px-4 py-3">Student & Video</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Processing</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {loading && jobs.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-xs text-slate-500">
                  Loading CV analysis jobs...
                </td>
              </tr>
            ) : jobs.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No driving videos analyzed yet.
                </td>
              </tr>
            ) : (
              jobs.map((j) => (
                <tr key={j.id}>
                  <td className="px-4 py-3 font-mono text-xs">#{j.id}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{j.student_name}</div>
                    <div className="text-xs text-slate-500">{j.original_filename}</div>
                  </td>
                  <td className="px-4 py-3 capitalize text-xs font-semibold">
                    {j.status} ({j.progress_percent}%)
                  </td>
                  <td className="px-4 py-3 text-xs">
                    {j.processing_time_ms ? `${j.processing_time_ms} ms` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      {j.result_id && (
                        <button
                          type="button"
                          onClick={() => void handleOpenResult(j.result_id!)}
                          className="rounded bg-brand-600 px-2.5 py-1 text-xs text-white"
                        >
                          Review Results
                        </button>
                      )}
                      {isAdmin && (
                        <button
                          type="button"
                          disabled={submitting}
                          onClick={() =>
                            void drivingAnalysisApi
                              .deleteVideo(j.video_id)
                              .then(() => loadAll(false))
                              .catch((err) =>
                                setError(
                                  err instanceof Error ? err.message : "Failed to delete video."
                                )
                              )
                          }
                          className="rounded border border-red-200 px-2 py-1 text-xs text-red-600 disabled:opacity-50 dark:border-red-900"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Selected Result & Instructor Review */}
      {selectedResult && (
        <div className="space-y-4 rounded-xl border border-brand-500/30 bg-white p-5 dark:bg-slate-900">
          <div className="flex justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
            <div>
              <h3 className="text-base font-semibold">
                Analysis Result #{selectedResult.id} — {selectedResult.student_name}
              </h3>
              <p className="text-xs text-slate-500">
                Frames Analyzed: {selectedResult.frames_analyzed} · Seatbelt:{" "}
                {selectedResult.seatbelt_status} · Head:{" "}
                {selectedResult.dominant_head_orientation} · Hands:{" "}
                {selectedResult.hand_position_status}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedResult(null)}
              className="text-xs text-slate-500"
            >
              Close
            </button>
          </div>

          {(selectedResult.seatbelt_status === "insufficient_visibility" ||
            selectedResult.seatbelt_status === "uncertain" ||
            selectedResult.hand_position_status === "insufficient_visibility" ||
            selectedResult.dominant_head_orientation === "uncertain") && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
              Detector / visibility notice: Some detectors (e.g., YOLO weights or pose landmarks)
              were unavailable, fell back to CPU, or lacked clear camera visibility. Affected
              observations are marked <span className="font-semibold">uncertain</span> or{" "}
              <span className="font-semibold">insufficient_visibility</span> and require human
              instructor review.
            </div>
          )}

          <div className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
            {selectedResult.events.map((ev) => {
              const isUncertain =
                ev.label.includes("uncertain") ||
                ev.label.includes("insufficient_visibility") ||
                ev.review_status === "uncertain";
              return (
                <div key={ev.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-mono text-slate-500">[{ev.timestamp_sec}s]</span>
                    <strong className="uppercase">{ev.module_name}</strong>: {ev.label} (
                    {(ev.confidence * 100).toFixed(0)}% · {ev.observation_kind})
                    {isUncertain && (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                        Uncertain / Needs Review
                      </span>
                    )}
                  </div>
                <div className="flex items-center gap-1.5">
                  <span className="capitalize font-semibold">{ev.review_status}</span>
                  {(isAdmin || isInstructor) && (
                    <>
                      <button
                        type="button"
                        onClick={() => void handleReviewEvent(ev.id, "accepted")}
                        className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-white"
                      >
                        <CheckCircle2 className="h-3 w-3" /> Accept
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleReviewEvent(ev.id, "rejected")}
                        className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-1 text-white"
                      >
                        <XCircle className="h-3 w-3" /> Reject
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleReviewEvent(ev.id, "uncertain")}
                        className="inline-flex items-center gap-1 rounded bg-amber-600 px-2 py-1 text-white"
                      >
                        <HelpCircle className="h-3 w-3" /> Uncertain
                      </button>
                    </>
                  )}
                </div>
              </div>
              );
            })}
          </div>

          {(isAdmin || isInstructor) && (
            <form onSubmit={(e) => void handleSaveOverallReview(e)} className="grid gap-3 sm:grid-cols-3">
              <input
                type="text"
                placeholder="Overall instructor comments"
                value={overallComment}
                onChange={(e) => setOverallComment(e.target.value)}
                className="rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="text"
                placeholder="Recommended driving practice"
                value={recommendedPractice}
                onChange={(e) => setRecommendedPractice(e.target.value)}
                className="rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                className="rounded bg-brand-600 px-4 py-2 text-sm font-semibold text-white"
              >
                Save Instructor Review
              </button>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
