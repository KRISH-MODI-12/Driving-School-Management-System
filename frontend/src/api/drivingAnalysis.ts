import { apiRequest } from "./client";
import type {
  AnalysisResult,
  CVAdminDashboard,
  DetectionEvent,
  InstructorAnalysisReview,
  ReviewDecision,
  VideoJob,
} from "../types/drivingAnalysis";

export const drivingAnalysisApi = {
  dashboard: () => apiRequest<CVAdminDashboard>("/driving-analysis/dashboard"),
  listJobs: () => apiRequest<VideoJob[]>("/driving-analysis/jobs"),
  getResult: (resultId: number) => apiRequest<AnalysisResult>(`/driving-analysis/results/${resultId}`),
  myResults: () => apiRequest<AnalysisResult[]>("/driving-analysis/results/me"),
  uploadVideo: async (payload: {
    student_id: number;
    consent_granted: boolean;
    consent_purpose: string;
    sample_fps: number;
    file: File;
  }): Promise<VideoJob> => {
    const form = new FormData();
    form.append("student_id", String(payload.student_id));
    form.append("consent_granted", String(payload.consent_granted));
    form.append("consent_purpose", payload.consent_purpose);
    form.append("sample_fps", String(payload.sample_fps));
    form.append("file", payload.file);

    return apiRequest<VideoJob>("/driving-analysis/videos", {
      method: "POST",
      body: form,
    });
  },
  getJob: (jobId: number) => apiRequest<VideoJob>(`/driving-analysis/jobs/${jobId}`),
  reviewEvent: (eventId: number, review_status: ReviewDecision, instructor_comment?: string) =>
    apiRequest<DetectionEvent>(`/driving-analysis/events/${eventId}/review`, {
      method: "PATCH",
      body: JSON.stringify({ review_status, instructor_comment }),
    }),
  addOverallReview: (
    resultId: number,
    payload: { comments?: string; recommended_practice?: string }
  ) =>
    apiRequest<InstructorAnalysisReview>(`/driving-analysis/results/${resultId}/reviews`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteVideo: (videoId: number) =>
    apiRequest<void>(`/driving-analysis/videos/${videoId}`, { method: "DELETE" }),
};
