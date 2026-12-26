import React, { Suspense, lazy, useEffect, useState } from "react";
import { Bot, Play, Send, Sparkles, Trophy, Video } from "lucide-react";
import { virtualCoachApi } from "../api/virtualCoach";
import type { SimulatorViewMode } from "../components/DrivingSimulator3D";
import { StatCard } from "../components/StatCard";
import type {
  CoachChatResponse,
  LessonDifficulty,
  MistakeEventPayload,
  SimulatorSession,
  StudentVirtualProgress,
  VirtualLesson,
} from "../types/virtualCoach";

const LazyDrivingSimulator3D = lazy(() =>
  import("../components/DrivingSimulator3D").then((m) => ({ default: m.DrivingSimulator3D }))
);

export function VirtualCoachPanel() {
  const [lessons, setLessons] = useState<VirtualLesson[]>([]);
  const [progress, setProgress] = useState<StudentVirtualProgress | null>(null);
  const [sessions, setSessions] = useState<SimulatorSession[]>([]);
  const [activeLesson, setActiveLesson] = useState<VirtualLesson | null>(null);
  const [activeSession, setActiveSession] = useState<SimulatorSession | null>(null);
  const [simMode, setSimMode] = useState<SimulatorViewMode>("practice");
  const [submitting, setSubmitting] = useState(false);

  // AI Coach Chat
  const [question, setQuestion] = useState("");
  const [difficulty, setDifficulty] = useState<LessonDifficulty>("beginner");
  const [chatReply, setChatReply] = useState<CoachChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadAll() {
    setError(null);
    try {
      const [l, p, s] = await Promise.all([
        virtualCoachApi.listLessons(),
        virtualCoachApi.myProgress().catch(() => null),
        virtualCoachApi.mySessions().catch(() => []),
      ]);
      setLessons(l);
      setProgress(p);
      setSessions(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Virtual Coach.");
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleStartLesson(lesson: VirtualLesson, mode: SimulatorViewMode = "practice") {
    setError(null);
    setSimMode(mode);
    if (mode === "demo" || mode === "guide") {
      setActiveLesson(lesson);
      setActiveSession(null);
      return;
    }
    try {
      const sess = await virtualCoachApi.startSession(lesson.id, "3d");
      setActiveLesson(lesson);
      setActiveSession(sess);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start simulator session.");
    }
  }

  async function handleCompleteLesson(payload: {
    duration_seconds: number;
    completed_actions: string[];
    mistakes: MistakeEventPayload[];
    metrics: Record<string, number | boolean | string>;
  }) {
    if (!activeSession) return;
    setSubmitting(true);
    setError(null);
    try {
      await virtualCoachApi.completeSession(activeSession.id, payload);
      setActiveLesson(null);
      setActiveSession(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete simulator session.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleAskCoach(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setError(null);
    try {
      const reply = await virtualCoachApi.chat(question, difficulty);
      setChatReply(reply);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI Coach unavailable.");
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {progress && (
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard
            label="Virtual Progress"
            value={`${progress.progress_percent}%`}
            hint={`${progress.completed_lessons} of ${progress.total_lessons} lessons completed`}
            icon={<Trophy className="h-5 w-5" />}
          />
          <StatCard
            label="Recommended Next"
            value={
              lessons.find((l) => l.lesson_code === progress.recommended_lesson_code)?.title ||
              "All Completed!"
            }
            hint="Based on recorded virtual progress"
            icon={<Sparkles className="h-5 w-5" />}
          />
          <StatCard
            label="Simulator Sessions"
            value={sessions.length}
            hint="Educational practice only — not a licence test"
            icon={<Bot className="h-5 w-5" />}
          />
        </div>
      )}

      {/* Active 3D Simulator / Demonstration / Lesson Guide */}
      {activeLesson && (
        <div className="space-y-3 rounded-xl border border-brand-500/40 bg-white p-5 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold">
                {activeLesson.title} ({activeLesson.difficulty})
              </h2>
              <p className="text-xs text-slate-500">{activeLesson.description}</p>
            </div>
            <button
              type="button"
              onClick={() => {
                setActiveLesson(null);
                setActiveSession(null);
              }}
              className="rounded border border-slate-300 px-3 py-1 text-xs dark:border-slate-700"
            >
              Exit Simulator
            </button>
          </div>
          <Suspense
            fallback={
              <div className="rounded-xl bg-slate-900 p-12 text-center text-sm text-slate-300">
                Loading 3D Driving Environment...
              </div>
            }
          >
            <LazyDrivingSimulator3D
              lesson={activeLesson}
              initialMode={simMode}
              onRequestStartPractice={() => {
                if (!activeSession) void handleStartLesson(activeLesson, "practice");
              }}
              onComplete={(p) => void handleCompleteLesson(p)}
              onExit={() => {
                setActiveLesson(null);
                setActiveSession(null);
              }}
              submitting={submitting}
            />
          </Suspense>
        </div>
      )}

      {/* AI Driving Coach Q&A */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
          <Bot className="h-4 w-4 text-brand-600" />
          Ask the AI Driving Coach
        </h2>
        <form onSubmit={(e) => void handleAskCoach(e)} className="flex flex-wrap gap-2">
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value as LessonDifficulty)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
          </select>
          <input
            type="text"
            required
            placeholder="Ask a driving question (e.g. How do I perform a hill start?)"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <Send className="h-4 w-4" />
            Ask Coach
          </button>
        </form>

        {chatReply && (
          <div className="mt-4 space-y-2 rounded-lg bg-slate-50 p-4 text-sm dark:bg-slate-800/70">
            <p>{chatReply.answer}</p>
            {chatReply.steps.length > 0 && (
              <ol className="list-inside list-decimal space-y-1 text-xs text-slate-600 dark:text-slate-300">
                {chatReply.steps.map((st, idx) => (
                  <li key={idx}>{st.instruction}</li>
                ))}
              </ol>
            )}
            <p className="text-[11px] text-slate-500">{chatReply.disclaimer}</p>
          </div>
        )}
      </div>

      {/* 8-Lesson Library */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 text-sm font-semibold">Virtual Driving Lessons</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {lessons.map((l) => {
            const progItem = progress?.lessons.find((p) => p.lesson_id === l.id);
            return (
              <div
                key={l.id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 p-4 dark:border-slate-800"
              >
                <div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="capitalize text-slate-500">{l.difficulty}</span>
                    {progItem?.is_completed && (
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                        Best: {progItem.best_score}
                      </span>
                    )}
                  </div>
                  <h3 className="mt-1 font-semibold">{l.title}</h3>
                  <p className="mt-1 text-xs text-slate-500">{l.description}</p>
                </div>
                <div className="mt-4 flex flex-col gap-2">
                  <button
                    type="button"
                    onClick={() => void handleStartLesson(l, "demo")}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-200"
                  >
                    <Video className="h-3.5 w-3.5" />
                    Watch Demonstration
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleStartLesson(l, "practice")}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
                  >
                    <Play className="h-3.5 w-3.5" />
                    {progItem && progItem.attempts_count > 0 ? "Practice Again" : "Start Practice"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Recent Sessions & AI Feedback */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 text-sm font-semibold">Recent Simulator Sessions & AI Feedback</h2>
        {sessions.length === 0 ? (
          <p className="text-xs text-slate-500">No simulator sessions completed yet.</p>
        ) : (
          <div className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
            {sessions.slice(0, 8).map((s) => (
              <div key={s.id} className="space-y-1 py-3">
                <div className="flex justify-between font-semibold">
                  <span>{s.lesson_title}</span>
                  <span>
                    {s.performance ? `Score: ${s.performance.score}/100` : s.status} ·{" "}
                    {s.duration_seconds}s
                  </span>
                </div>
                {s.ai_feedbacks[0] && (
                  <p className="text-slate-600 dark:text-slate-300">{s.ai_feedbacks[0].summary}</p>
                )}
                {s.instructor_notes && (
                  <p className="text-brand-600">Instructor Note: {s.instructor_notes}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
