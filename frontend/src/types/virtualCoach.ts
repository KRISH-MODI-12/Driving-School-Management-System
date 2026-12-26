export type LessonDifficulty = "beginner" | "intermediate";
export type SessionStatus = "in_progress" | "completed" | "abandoned";

export interface VirtualLesson {
  id: number;
  lesson_code: string;
  order_index: number;
  title: string;
  scenario: string;
  difficulty: LessonDifficulty;
  description: string;
  learning_objectives: string[];
  steps: { instruction: string; expected_action: string }[];
  completion_conditions: Record<string, unknown>;
}

export interface SimulatorMistake {
  id: number;
  mistake_type: string;
  severity: string;
  description: string;
  penalty_points: number;
  occurred_at_sec: number;
}

export interface SimulatorPerformance {
  id: number;
  score: number;
  completed_objectives: boolean;
  successful_actions: string[];
  metrics_json: Record<string, unknown>;
  improvement_suggestions: string[];
}

export interface AIFeedback {
  id: number;
  provider_name: string;
  summary: string;
  strengths: string[];
  areas_to_improve: string[];
  recommended_lesson_code: string | null;
  created_at: string;
}

export interface SimulatorSession {
  id: number;
  student_id: number;
  student_name: string | null;
  lesson_id: number;
  lesson_code: string | null;
  lesson_title: string | null;
  status: SessionStatus;
  mode: string;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number;
  instructor_notes: string | null;
  recommended_practice: string | null;
  performance: SimulatorPerformance | null;
  mistakes: SimulatorMistake[];
  ai_feedbacks: AIFeedback[];
}

export interface LessonProgressItem {
  lesson_id: number;
  lesson_code: string;
  lesson_title: string;
  is_completed: boolean;
  best_score: number;
  attempts_count: number;
  last_session_id: number | null;
}

export interface StudentVirtualProgress {
  total_lessons: number;
  completed_lessons: number;
  progress_percent: number;
  recommended_lesson_code: string | null;
  lessons: LessonProgressItem[];
}

export interface CoachChatResponse {
  answer: string;
  recommended_lesson_code: string | null;
  difficulty: LessonDifficulty;
  steps: { instruction: string; expected_action: string }[];
  disclaimer: string;
}

export interface MistakeEventPayload {
  mistake_type:
    | "collision"
    | "signal_violation"
    | "boundary_cross"
    | "rollback"
    | "engine_stall"
    | "harsh_braking"
    | "lane_deviation"
    | "gear_mismatch"
    | "unsafe_overtaking";
  description: string;
  occurred_at_sec: number;
}
