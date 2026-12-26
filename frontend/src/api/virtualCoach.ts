import { apiRequest } from "./client";
import type {
  CoachChatResponse,
  LessonDifficulty,
  MistakeEventPayload,
  SimulatorSession,
  StudentVirtualProgress,
  VirtualLesson,
} from "../types/virtualCoach";

export const virtualCoachApi = {
  listLessons: () => apiRequest<VirtualLesson[]>("/virtual-coach/lessons"),
  startSession: (lesson_id: number, mode: "3d" | "fallback_2d" = "3d") =>
    apiRequest<SimulatorSession>("/virtual-coach/sessions", {
      method: "POST",
      body: JSON.stringify({ lesson_id, mode }),
    }),
  completeSession: (
    sessionId: number,
    payload: {
      duration_seconds: number;
      completed_actions: string[];
      mistakes: MistakeEventPayload[];
      metrics: Record<string, number | boolean | string>;
    }
  ) =>
    apiRequest<SimulatorSession>(`/virtual-coach/sessions/${sessionId}/complete`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  mySessions: () => apiRequest<SimulatorSession[]>("/virtual-coach/sessions/me"),
  allSessions: (studentId?: number) =>
    apiRequest<SimulatorSession[]>(
      `/virtual-coach/sessions${studentId ? `?student_id=${studentId}` : ""}`
    ),
  reviewSession: (
    sessionId: number,
    payload: { instructor_notes?: string; recommended_practice?: string }
  ) =>
    apiRequest<SimulatorSession>(`/virtual-coach/sessions/${sessionId}/review`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  myProgress: () => apiRequest<StudentVirtualProgress>("/virtual-coach/progress/me"),
  chat: (question: string, difficulty: LessonDifficulty) =>
    apiRequest<CoachChatResponse>("/virtual-coach/coach/chat", {
      method: "POST",
      body: JSON.stringify({ question, difficulty }),
    }),
};
