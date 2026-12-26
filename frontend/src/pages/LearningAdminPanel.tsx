import { useCallback, useEffect, useState } from "react";
import { Check, Sparkles, X } from "lucide-react";
import {
  learningApi,
  type AssessmentQuestionAdmin,
  type AssessmentSettings,
  type DifficultyLevel,
  type LearningTopic,
  type StudentPerformanceSummary,
} from "../api/learning";

export function LearningAdminPanel({ isAdmin }: { isAdmin: boolean }) {
  const [topics, setTopics] = useState<LearningTopic[]>([]);
  const [questions, setQuestions] = useState<AssessmentQuestionAdmin[]>([]);
  const [settings, setSettings] = useState<AssessmentSettings | null>(null);
  const [performance, setPerformance] = useState<StudentPerformanceSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("pending");
  const [genTopicId, setGenTopicId] = useState<number>(0);
  const [genDifficulty, setGenDifficulty] = useState<DifficultyLevel>("beginner");
  const [genCount, setGenCount] = useState<number>(5);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const tList = await learningApi.topics(isAdmin);
      setTopics(tList);
      if (tList.length > 0 && genTopicId === 0) setGenTopicId(tList[0].id);

      if (isAdmin) {
        const [qList, cfg, perf] = await Promise.all([
          learningApi.listAdminQuestions(statusFilter),
          learningApi.getSettings(),
          learningApi.adminPerformance(),
        ]);
        setQuestions(qList);
        setSettings(cfg);
        setPerformance(perf);
      } else {
        const perf = await learningApi.instructorPerformance();
        setPerformance(perf);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load learning administration data.");
    }
  }, [genTopicId, isAdmin, statusFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleGenerate = async () => {
    if (!genTopicId) return;
    setError(null);
    setMessage(null);
    try {
      const res = await learningApi.generateQuestions({
        topic_id: genTopicId,
        difficulty: genDifficulty,
        question_count: genCount,
        language: "en",
        include_explanation: true,
      });
      setMessage(
        `Generated ${res.created_count} pending questions (${res.generation_source}).${
          res.warning ? ` Note: ${res.warning}` : ""
        }`
      );
      setStatusFilter("pending");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed.");
    }
  };

  const handleReview = async (qId: number, status: "approved" | "rejected") => {
    setError(null);
    try {
      await learningApi.reviewQuestion(qId, { approval_status: status });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review update failed.");
    }
  };

  const handleToggleAi = async () => {
    if (!settings) return;
    try {
      const updated = await learningApi.updateSettings({
        ai_generation_enabled: !settings.ai_generation_enabled,
      });
      setSettings(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update settings.");
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
          {message}
        </div>
      )}

      {isAdmin && (
        <>
          {/* AI MCQ Generator & Settings */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <Sparkles className="h-4 w-4 text-blue-600" />
                AI MCQ Question Generator
              </h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <select
                  value={genTopicId}
                  onChange={(e) => setGenTopicId(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                >
                  {topics.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title}
                    </option>
                  ))}
                </select>
                <select
                  value={genDifficulty}
                  onChange={(e) => setGenDifficulty(e.target.value as DifficultyLevel)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={genCount}
                  onChange={(e) => setGenCount(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <button
                type="button"
                onClick={handleGenerate}
                className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Generate Pending Questions
              </button>
            </div>

            {settings && (
              <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 text-xs dark:border-slate-800 dark:bg-slate-900">
                <h2 className="text-base font-semibold">Assessment & Provider Configuration</h2>
                <p>
                  Configured Provider: <strong>{settings.configured_ai_provider}</strong> (
                  {settings.configured_ai_model})
                </p>
                <p>
                  Timed Mode Allowance:{" "}
                  <strong>{settings.default_timed_seconds_per_question} sec/question</strong> · Rate
                  Limit: <strong>{settings.max_ai_generations_per_hour}/hr</strong>
                </p>
                <button
                  type="button"
                  onClick={handleToggleAi}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  AI Generation: {settings.ai_generation_enabled ? "Enabled" : "Disabled"} (Toggle)
                </button>
              </div>
            )}
          </div>

          {/* Question Bank Review Queue */}
          <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold">Question Bank Review</h2>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="pending">Pending Review</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="">All Statuses</option>
              </select>
            </div>
            {questions.length === 0 ? (
              <p className="text-xs text-slate-500">No questions match this filter.</p>
            ) : (
              <div className="space-y-3">
                {questions.slice(0, 20).map((q) => (
                  <div
                    key={q.id}
                    className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">
                        #{q.id} · {q.topic_title} ({q.difficulty} · {q.generation_source})
                      </span>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-slate-100 px-2 py-0.5 capitalize dark:bg-slate-800">
                          {q.approval_status}
                        </span>
                        {q.approval_status !== "approved" && (
                          <button
                            type="button"
                            onClick={() => void handleReview(q.id, "approved")}
                            className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-white hover:bg-emerald-700"
                          >
                            <Check className="h-3 w-3" />
                            Approve
                          </button>
                        )}
                        {q.approval_status !== "rejected" && (
                          <button
                            type="button"
                            onClick={() => void handleReview(q.id, "rejected")}
                            className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-1 text-white hover:bg-red-700"
                          >
                            <X className="h-3 w-3" />
                            Reject
                          </button>
                        )}
                      </div>
                    </div>
                    <p className="mt-1.5 font-medium">{q.question_text}</p>
                    <p className="mt-1 text-slate-500">
                      Correct: {q.options[q.correct_option_index]} · {q.explanation}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}

      {/* Student Test Performance (Admin: all, Instructor: assigned only) */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-3 text-base font-semibold">
          {isAdmin ? "Student Assessment Performance" : "Assigned Students' Test Results"}
        </h2>
        {performance.length === 0 ? (
          <p className="text-xs text-slate-500">No student test records available yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <th className="py-2">Student</th>
                  <th>Completed Tests</th>
                  <th>Overall Accuracy</th>
                  <th>Weak Topics</th>
                  <th>Recommended Practice</th>
                </tr>
              </thead>
              <tbody>
                {performance.map((s) => (
                  <tr key={s.student_id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 font-medium">
                      {s.student_name} ({s.student_code})
                    </td>
                    <td>{s.completed_tests}</td>
                    <td>{s.overall_accuracy_pct}%</td>
                    <td>{s.weak_topics.join(", ") || "None"}</td>
                    <td>{s.recommended_topics.join(", ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
