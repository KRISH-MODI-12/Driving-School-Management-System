export type AnalysisJobStatus = "queued" | "processing" | "completed" | "failed";
export type ReviewDecision = "pending" | "accepted" | "rejected" | "uncertain";

export interface VideoJob {
  id: number;
  video_id: number;
  student_id: number | null;
  student_name: string | null;
  original_filename: string | null;
  status: AnalysisJobStatus;
  progress_percent: number;
  sample_fps: number;
  process_width: number;
  confidence_threshold: number;
  processing_time_ms: number | null;
  error_message: string | null;
  result_id: number | null;
  created_at: string;
  completed_at: string | null;
}

export interface DetectionEvent {
  id: number;
  result_id: number;
  timestamp_sec: number;
  module_name: string;
  event_type: string;
  observation_kind: string;
  label: string;
  confidence: number;
  review_status: ReviewDecision;
  instructor_comment: string | null;
  reviewed_at: string | null;
}

export interface InstructorAnalysisReview {
  id: number;
  result_id: number;
  comments: string | null;
  recommended_practice: string | null;
  created_at: string;
}

export interface AnalysisResult {
  id: number;
  job_id: number;
  student_id: number;
  student_name: string | null;
  frames_analyzed: number;
  seatbelt_status: string;
  dominant_head_orientation: string;
  hand_position_status: string;
  posture_status: string;
  summary_json: Record<string, unknown>;
  events: DetectionEvent[];
  reviews: InstructorAnalysisReview[];
  created_at: string;
}

export interface CVAdminDashboard {
  total_videos: number;
  queued_jobs: number;
  processing_jobs: number;
  completed_analyses: number;
  failed_analyses: number;
  pending_event_reviews: number;
  avg_processing_time_ms: number;
  common_accepted_observations: { label: string; count: number }[];
}
