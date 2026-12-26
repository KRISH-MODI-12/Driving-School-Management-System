import { useCallback, useEffect, useState } from "react";
import { Award, BookOpen, CheckCircle2, Clock, LineChart, RotateCcw, XCircle } from "lucide-react";
import {
  learningApi,
  type AttemptDetail,
  type AttemptStart,
  type DifficultyLevel,
  type LearningTopic,
  type StudentLearningProgress,
} from "../api/learning";

export function LearningPanel() {
  const [subTab, setSubTab] = useState<"curriculum" | "test" | "progress">("curriculum");
  const [topics, setTopics] = useState<LearningTopic[]>([]);
  const [selectedTopic, setSelectedTopic] = useState<LearningTopic | null>(null);
  const [progress, setProgress] = useState<StudentLearningProgress | null>(null);
  const [attempts, setAttempts] = useState<AttemptDetail[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Test launcher & active attempt state
  const [testTopicId, setTestTopicId] = useState<number | "all">("all");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("beginner");
  const [questionCount, setQuestionCount] = useState<5 | 10 | 20 | 30>(5);
  const [timedMode, setTimedMode] = useState(false);

  const [activeAttempt, setActiveAttempt] = useState<AttemptStart | null>(null);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [reviewDetail, setReviewDetail] = useState<AttemptDetail | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [tList, prog, hist] = await Promise.all([
        learningApi.topics(),
        learningApi.myProgress(),
        learningApi.myAttempts(),
      ]);
      setTopics(tList);
      if (tList.length > 0 && !selectedTopic) {
        setSelectedTopic(tList[0]);
      }
      setProgress(prog);
      setAttempts(hist);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load learning module.");
    }
  }, [selectedTopic]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSubmitAttempt = useCallback(async () => {
    if (!activeAttempt || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const payload = activeAttempt.questions.map((q) => ({
        question_id: q.question_id,
        selected_option_index: answers[q.question_id] ?? null,
      }));
      const detail = await learningApi.submitAttempt(activeAttempt.attempt_id, payload);
      setActiveAttempt(null);
      setSecondsLeft(null);
      setReviewDetail(detail);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit test.");
    } finally {
      setSubmitting(false);
    }
  }, [activeAttempt, answers, loadAll, submitting]);

  // Countdown timer with automatic submission on expiry
  useEffect(() => {
    if (!activeAttempt || !activeAttempt.timed_mode || secondsLeft === null) return;
    if (secondsLeft <= 0) {
      void handleSubmitAttempt();
      return;
    }
    const timer = window.setTimeout(() => {
      setSecondsLeft((s) => (s !== null ? s - 1 : null));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [activeAttempt, handleSubmitAttempt, secondsLeft]);

  const handleStartTest = async () => {
    setError(null);
    setReviewDetail(null);
    try {
      const started = await learningApi.startAttempt({
        topic_id: testTopicId === "all" ? null : testTopicId,
        difficulty,
        question_count: questionCount,
        timed_mode: timedMode,
      });
      setActiveAttempt(started);
      setAnswers({});
      setSecondsLeft(started.timed_mode ? started.time_limit_seconds : null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start practice test.");
    }
  };

  const openAttemptReview = async (attemptId: number) => {
    setError(null);
    try {
      const detail = await learningApi.getAttempt(attemptId);
      setReviewDetail(detail);
      setSubTab("test");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load attempt review.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs text-blue-900 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-200">
        <span>
          <strong>Educational Practice Portal:</strong> Curated Indian road-rule curriculum and
          practice tests — <strong>not an official RTO examination</strong>.
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setSubTab("curriculum")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium ${
              subTab === "curriculum"
                ? "bg-blue-600 text-white"
                : "bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200"
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" />
            Curriculum ({topics.length})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("test")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium ${
              subTab === "test"
                ? "bg-blue-600 text-white"
                : "bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200"
            }`}
          >
            <Award className="h-3.5 w-3.5" />
            Practice Tests
          </button>
          <button
            type="button"
            onClick={() => setSubTab("progress")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium ${
              subTab === "progress"
                ? "bg-blue-600 text-white"
                : "bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200"
            }`}
          >
            <LineChart className="h-3.5 w-3.5" />
            Progress Graphs
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {/* TAB 1: CURATED CURRICULUM */}
      {subTab === "curriculum" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="mb-2 text-sm font-semibold">Indian Driving Curriculum</h3>
            {topics.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setSelectedTopic(t)}
                className={`w-full rounded-lg border px-3 py-2 text-left text-xs transition ${
                  selectedTopic?.id === t.id
                    ? "border-blue-600 bg-blue-50 text-blue-900 dark:bg-blue-950/50 dark:text-blue-200"
                    : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
                }`}
              >
                <div className="font-semibold">{t.title}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">
                  {t.approved_question_count} approved questions
                </div>
              </button>
            ))}
          </div>

          <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
            {selectedTopic ? (
              <div className="space-y-4">
                <div>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {selectedTopic.category.replace("_", " ")}
                  </span>
                  <h2 className="mt-2 text-lg font-semibold">{selectedTopic.title}</h2>
                  <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
                    {selectedTopic.description}
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-4 text-sm leading-relaxed dark:bg-slate-800/60">
                  {selectedTopic.curated_summary}
                </div>
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Key Verified Rules
                  </h4>
                  <ul className="mt-2 space-y-2 text-sm">
                    {selectedTopic.key_rules.map((r, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                        <span>{r}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-4 text-xs text-slate-500 dark:border-slate-800">
                  <span>Source: {selectedTopic.source_reference}</span>
                  <button
                    type="button"
                    onClick={() => {
                      setTestTopicId(selectedTopic.id);
                      setSubTab("test");
                    }}
                    className="rounded-lg bg-blue-600 px-3 py-1.5 font-medium text-white hover:bg-blue-700"
                  >
                    Practice This Topic
                  </button>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">Select a topic to view study material.</p>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: PRACTICE TEST ENGINE & REVIEW */}
      {subTab === "test" && (
        <div className="space-y-6">
          {!activeAttempt && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="text-base font-semibold">Start a Practice Test</h3>
              <p className="mt-1 text-xs text-slate-500">
                Questions are randomized from approved banks. Scores are calculated and saved by the
                server.
              </p>
              <div className="mt-4 grid gap-4 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium">Topic</label>
                  <select
                    value={testTopicId}
                    onChange={(e) =>
                      setTestTopicId(e.target.value === "all" ? "all" : Number(e.target.value))
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="all">All Topics (Mixed)</option>
                    {topics.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">Difficulty</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium">Questions</label>
                  <select
                    value={questionCount}
                    onChange={(e) => setQuestionCount(Number(e.target.value) as 5 | 10 | 20 | 30)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value={5}>5 Questions</option>
                    <option value={10}>10 Questions</option>
                    <option value={20}>20 Questions</option>
                    <option value={30}>30 Questions</option>
                  </select>
                </div>
                <div className="flex items-end">
                  <label className="flex items-center gap-2 text-xs font-medium">
                    <input
                      type="checkbox"
                      checked={timedMode}
                      onChange={(e) => setTimedMode(e.target.checked)}
                    />
                    Timed Mode (auto-submits)
                  </label>
                </div>
              </div>
              <button
                type="button"
                onClick={handleStartTest}
                className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Start Practice Test
              </button>
            </div>
          )}

          {activeAttempt && (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                <div>
                  <h3 className="text-base font-semibold">
                    Active Test ({activeAttempt.question_count} Questions ·{" "}
                    {activeAttempt.difficulty})
                  </h3>
                  <p className="text-xs text-slate-500">{activeAttempt.educational_disclaimer}</p>
                </div>
                {secondsLeft !== null && (
                  <div className="inline-flex items-center gap-1.5 rounded-lg bg-amber-100 px-3 py-1.5 text-xs font-semibold text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                    <Clock className="h-3.5 w-3.5" />
                    {Math.floor(secondsLeft / 60)}:
                    {String(secondsLeft % 60).padStart(2, "0")}
                  </div>
                )}
              </div>

              {activeAttempt.questions.map((q, idx) => (
                <div
                  key={q.question_id}
                  className="space-y-2 rounded-lg border border-slate-200 p-4 dark:border-slate-800"
                >
                  <div className="text-xs text-slate-500">
                    Q{idx + 1} · {q.topic_title} ({q.difficulty})
                  </div>
                  <p className="text-sm font-medium">{q.question_text}</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {q.options.map((opt, oi) => (
                      <label
                        key={oi}
                        className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs ${
                          answers[q.question_id] === oi
                            ? "border-blue-600 bg-blue-50 dark:bg-blue-950/50"
                            : "border-slate-200 dark:border-slate-800"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`q_${q.question_id}`}
                          checked={answers[q.question_id] === oi}
                          onChange={() =>
                            setAnswers((prev) => ({ ...prev, [q.question_id]: oi }))
                          }
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}

              <button
                type="button"
                onClick={() => void handleSubmitAttempt()}
                disabled={submitting}
                className="rounded-lg bg-emerald-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {submitting ? "Grading on Server..." : "Submit Test"}
              </button>
            </div>
          )}

          {reviewDetail && !activeAttempt && (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-semibold">
                    Attempt #{reviewDetail.attempt_id} Review — {reviewDetail.score_correct}/
                    {reviewDetail.total_questions} ({reviewDetail.accuracy_pct}%)
                  </h3>
                  <p className="text-xs text-slate-500">
                    Status: {reviewDetail.status} · {reviewDetail.educational_disclaimer}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleStartTest}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Retake With Different Questions
                </button>
              </div>
              {reviewDetail.answers.map((ans, idx) => (
                <div
                  key={ans.question_id}
                  className="space-y-1.5 rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800"
                >
                  <div className="flex items-center gap-1.5 font-semibold">
                    {ans.is_correct ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    ) : (
                      <XCircle className="h-4 w-4 text-red-600" />
                    )}
                    <span>
                      Q{idx + 1}. {ans.question_text}
                    </span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">
                    Your answer:{" "}
                    <strong>
                      {ans.selected_option_index !== null
                        ? ans.options[ans.selected_option_index]
                        : "Unanswered"}
                    </strong>{" "}
                    · Correct: <strong>{ans.options[ans.correct_option_index]}</strong>
                  </p>
                  <p className="text-slate-500">
                    Explanation: {ans.explanation} ({ans.source_reference})
                  </p>
                </div>
              ))}
            </div>
          )}

          {attempts.length > 0 && !activeAttempt && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-3 text-sm font-semibold">Recent Completed Attempts</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                      <th className="py-2">Topic</th>
                      <th>Difficulty</th>
                      <th>Score</th>
                      <th>Accuracy</th>
                      <th>Status</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {attempts.map((a) => (
                      <tr key={a.attempt_id} className="border-b border-slate-100 dark:border-slate-800/60">
                        <td className="py-2 font-medium">{a.topic_title}</td>
                        <td className="capitalize">{a.difficulty}</td>
                        <td>
                          {a.score_correct}/{a.total_questions}
                        </td>
                        <td>{a.accuracy_pct}%</td>
                        <td className="capitalize">{a.status}</td>
                        <td>
                          <button
                            type="button"
                            onClick={() => void openAttemptReview(a.attempt_id)}
                            className="text-blue-600 hover:underline"
                          >
                            Review
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: PROGRESS GRAPHS (REAL STORED ATTEMPTS) */}
      {subTab === "progress" && progress && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Overall Accuracy</div>
              <div className="mt-1 text-2xl font-bold">{progress.overall_accuracy_pct}%</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Completed Tests</div>
              <div className="mt-1 text-2xl font-bold">{progress.completed_tests}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Weak Topics (&lt; 70%)</div>
              <div className="mt-1 text-2xl font-bold text-amber-600">
                {progress.weak_topics.length}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Recommended Focus</div>
              <div className="mt-1 text-xs font-semibold text-blue-600">
                {progress.recommended_topics.join(", ") || "Keep practicing"}
              </div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Score Trend Across Attempts (SVG Line Chart) */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-3 text-sm font-semibold">Improvement Over Time (Attempts)</h3>
              {progress.score_trend.length === 0 ? (
                <p className="text-xs text-slate-500">Complete a practice test to view your score trend.</p>
              ) : (
                <svg viewBox="0 0 420 160" className="h-44 w-full">
                  <line x1="30" y1="20" x2="30" y2="135" stroke="#94a3b8" strokeWidth="1" />
                  <line x1="30" y1="135" x2="405" y2="135" stroke="#94a3b8" strokeWidth="1" />
                  {progress.score_trend.length > 1 && (
                    <polyline
                      fill="none"
                      stroke="#2563eb"
                      strokeWidth="2.5"
                      points={progress.score_trend
                        .map((pt, i) => {
                          const x =
                            35 +
                            (i * 360) / Math.max(1, progress.score_trend.length - 1);
                          const y = 135 - (pt.accuracy_pct / 100) * 110;
                          return `${x},${y}`;
                        })
                        .join(" ")}
                    />
                  )}
                  {progress.score_trend.map((pt, i) => {
                    const x =
                      progress.score_trend.length === 1
                        ? 210
                        : 35 + (i * 360) / (progress.score_trend.length - 1);
                    const y = 135 - (pt.accuracy_pct / 100) * 110;
                    return (
                      <g key={pt.attempt_id}>
                        <circle cx={x} cy={y} r="4.5" fill="#2563eb" />
                        <text x={x} y={y - 8} textAnchor="middle" fontSize="9" fill="#475569">
                          {pt.accuracy_pct}%
                        </text>
                      </g>
                    );
                  })}
                </svg>
              )}
            </div>

            {/* Topic-Wise Performance Bar Chart */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-3 text-sm font-semibold">Topic-Wise Performance</h3>
              {progress.topic_performance.length === 0 ? (
                <p className="text-xs text-slate-500">No topic data recorded yet.</p>
              ) : (
                <div className="space-y-3">
                  {progress.topic_performance.map((tp) => (
                    <div key={tp.topic_id} className="space-y-1 text-xs">
                      <div className="flex justify-between">
                        <span className="font-medium">{tp.topic_title}</span>
                        <span>
                          {tp.correct_answers}/{tp.questions_answered} ({tp.accuracy_pct}%)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                        <div
                          className={`h-full rounded-full ${
                            tp.accuracy_pct < 70 ? "bg-amber-500" : "bg-emerald-500"
                          }`}
                          style={{ width: `${tp.accuracy_pct}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
