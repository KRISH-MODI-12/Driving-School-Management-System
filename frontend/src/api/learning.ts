import { apiRequest } from "./client";

export type DifficultyLevel = "beginner" | "intermediate" | "advanced";

export interface LearningTopic {
  id: number;
  slug: string;
  title: string;
  category: string;
  description: string;
  curated_summary: string;
  key_rules: string[];
  source_reference: string;
  order_index: number;
  is_active: boolean;
  approved_question_count: number;
}

export interface AttemptQuestionStudent {
  question_id: number;
  topic_id: number;
  topic_title: string;
  difficulty: string;
  question_text: string;
  options: string[];
}

export interface AttemptStart {
  attempt_id: number;
  topic_id: number | null;
  difficulty: string;
  question_count: number;
  timed_mode: boolean;
  time_limit_seconds: number | null;
  started_at: string;
  status: string;
  educational_disclaimer: string;
  questions: AttemptQuestionStudent[];
}

export interface AttemptAnswerReview {
  question_id: number;
  topic_title: string;
  question_text: string;
  options: string[];
  selected_option_index: number | null;
  correct_option_index: number;
  is_correct: boolean;
  explanation: string;
  source_reference: string;
}

export interface AttemptDetail {
  attempt_id: number;
  topic_id: number | null;
  topic_title: string;
  difficulty: string;
  question_count: number;
  timed_mode: boolean;
  time_limit_seconds: number | null;
  started_at: string;
  submitted_at: string | null;
  duration_seconds: number | null;
  status: string;
  score_correct: number;
  total_questions: number;
  accuracy_pct: number;
  educational_disclaimer: string;
  answers: AttemptAnswerReview[];
}

export interface TopicPerformancePoint {
  topic_id: number;
  topic_title: string;
  attempts_count: number;
  questions_answered: number;
  correct_answers: number;
  accuracy_pct: number;
}

export interface AttemptTrendPoint {
  attempt_id: number;
  submitted_at: string;
  topic_title: string;
  difficulty: string;
  score_correct: number;
  total_questions: number;
  accuracy_pct: number;
}

export interface StudentLearningProgress {
  completed_tests: number;
  overall_accuracy_pct: number;
  total_questions_answered: number;
  total_correct: number;
  weak_topics: TopicPerformancePoint[];
  topic_performance: TopicPerformancePoint[];
  score_trend: AttemptTrendPoint[];
  recommended_topics: string[];
  educational_disclaimer: string;
}

export interface AssessmentQuestionAdmin {
  id: number;
  topic_id: number;
  topic_title: string;
  difficulty: string;
  language: string;
  question_text: string;
  options: string[];
  correct_option_index: number;
  explanation: string;
  source_reference: string;
  generation_source: string;
  approval_status: string;
  created_at: string;
}

export interface AssessmentSettings {
  ai_generation_enabled: boolean;
  default_timed_seconds_per_question: number;
  max_ai_generations_per_hour: number;
  configured_ai_provider: string;
  configured_ai_model: string;
}

export interface StudentPerformanceSummary {
  student_id: number;
  student_code: string;
  student_name: string;
  completed_tests: number;
  overall_accuracy_pct: number;
  weak_topics: string[];
  recommended_topics: string[];
  last_attempt_at: string | null;
}

export const learningApi = {
  topics: (includeInactive = false) =>
    apiRequest<LearningTopic[]>(`/learning/topics?include_inactive=${includeInactive}`),
  startAttempt: (payload: {
    topic_id: number | null;
    difficulty: DifficultyLevel;
    question_count: 5 | 10 | 20 | 30;
    timed_mode: boolean;
  }) =>
    apiRequest<AttemptStart>("/learning/attempts/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  submitAttempt: (
    attemptId: number,
    answers: { question_id: number; selected_option_index: number | null }[]
  ) =>
    apiRequest<AttemptDetail>(`/learning/attempts/${attemptId}/submit`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),
  myAttempts: () => apiRequest<AttemptDetail[]>("/learning/attempts"),
  getAttempt: (attemptId: number) => apiRequest<AttemptDetail>(`/learning/attempts/${attemptId}`),
  myProgress: () => apiRequest<StudentLearningProgress>("/learning/progress"),
  instructorPerformance: () =>
    apiRequest<StudentPerformanceSummary[]>("/learning/instructor/students-performance"),

  // Admin
  generateQuestions: (payload: {
    topic_id: number;
    difficulty: DifficultyLevel;
    question_count: number;
    language: string;
    include_explanation: boolean;
  }) =>
    apiRequest<{
      created_count: number;
      question_ids: number[];
      generation_source: string;
      approval_status: string;
      warning: string | null;
    }>("/learning/admin/questions/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAdminQuestions: (statusFilter = "") =>
    apiRequest<AssessmentQuestionAdmin[]>(
      `/learning/admin/questions${statusFilter ? `?approval_status=${statusFilter}` : ""}`
    ),
  reviewQuestion: (
    questionId: number,
    payload: {
      approval_status?: "pending" | "approved" | "rejected";
      question_text?: string;
      explanation?: string;
    }
  ) =>
    apiRequest<AssessmentQuestionAdmin>(`/learning/admin/questions/${questionId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getSettings: () => apiRequest<AssessmentSettings>("/learning/admin/settings"),
  updateSettings: (payload: Partial<AssessmentSettings>) =>
    apiRequest<AssessmentSettings>("/learning/admin/settings", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminPerformance: () => apiRequest<StudentPerformanceSummary[]>("/learning/admin/performance"),
};
