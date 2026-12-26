import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, TrendingUp } from "lucide-react";
import { ecosystemApi, type AIReportData } from "../api/ecosystem";

export function AIPerformancePanel({ studentId }: { studentId?: number }) {
  const [report, setReport] = useState<AIReportData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(null);
    const req = studentId
      ? ecosystemApi.studentAiReport(studentId)
      : ecosystemApi.myAiReport();
    req.then(setReport).catch((err) => {
      setError(err instanceof Error ? err.message : "Could not load AI performance report.");
    });
  }, [studentId]);

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
        {error}
      </div>
    );
  }

  if (!report) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
        Loading AI Performance Analytics...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Overall Driving Score</div>
          <div className="mt-1 text-2xl font-bold">{report.overall_driving_score}/100</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Driving Accuracy</div>
          <div className="mt-1 text-2xl font-bold">
            {report.driving_accuracy_pct !== null ? `${report.driving_accuracy_pct}%` : "—"}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Safety Performance</div>
          <div className="mt-1 text-2xl font-bold">
            {report.safety_score !== null ? `${report.safety_score}/100` : "—"}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Performance Trend</div>
          <div className="mt-1 flex items-center gap-1.5 text-sm font-semibold capitalize">
            <TrendingUp className="h-4 w-4 text-blue-600" />
            {report.trend_status.replace("_", " ")} ({report.trend_delta >= 0 ? "+" : ""}
            {report.trend_delta})
          </div>
        </div>
      </div>

      {/* Weekly & Monthly Progress Graphs */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Weekly Progress Trend</h3>
          {report.weekly_progress.length === 0 ? (
            <p className="text-xs text-slate-500">No weekly simulator/test records yet.</p>
          ) : (
            <div className="space-y-2.5">
              {report.weekly_progress.map((w) => (
                <div key={w.period} className="space-y-1 text-xs">
                  <div className="flex justify-between">
                    <span className="font-medium">{w.period}</span>
                    <span>
                      {w.avg_score}% ({w.samples} sessions)
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className="h-full rounded-full bg-blue-600"
                      style={{ width: `${Math.min(100, w.avg_score)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">AI vs. Instructor Evaluation</h3>
          <div className="grid grid-cols-3 gap-3 text-xs">
            <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/70">
              <div className="text-slate-500">AI Simulator</div>
              <div className="mt-1 text-lg font-bold">
                {report.ai_vs_instructor.ai_simulator_avg ?? "—"}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/70">
              <div className="text-slate-500">Theory Tests</div>
              <div className="mt-1 text-lg font-bold">
                {report.ai_vs_instructor.theory_test_avg !== null
                  ? `${report.ai_vs_instructor.theory_test_avg}%`
                  : "—"}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/70">
              <div className="text-slate-500">Instructor Practical</div>
              <div className="mt-1 text-lg font-bold">
                {report.ai_vs_instructor.instructor_practical_avg ?? "—"}
              </div>
            </div>
          </div>
          {report.ai_vs_instructor.latest_instructor_remarks && (
            <p className="mt-3 text-xs text-slate-600 dark:text-slate-300">
              Latest Instructor Remarks:{" "}
              <strong>{report.ai_vs_instructor.latest_instructor_remarks}</strong>
            </p>
          )}
          <p className="mt-2 text-[11px] text-slate-400">{report.data_grounding_note}</p>
        </div>
      </div>

      {/* Repeated Mistakes & Personalized Recommendations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
            <AlertTriangle className="h-4 w-4 text-amber-500" />
            Repeated Mistakes
          </h3>
          {report.repeated_mistakes.length === 0 ? (
            <p className="text-xs text-slate-500">No repeated driving mistakes recorded.</p>
          ) : (
            <ul className="space-y-2 text-xs">
              {report.repeated_mistakes.map((m) => (
                <li
                  key={m.mistake_type}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-800"
                >
                  <span className="capitalize">{m.mistake_type.replace(/_/g, " ")}</span>
                  <span className="font-semibold text-amber-600">{m.count}×</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            Personalized AI Recommendations
          </h3>
          <ul className="space-y-2 text-xs">
            {report.recommendations.map((rec, i) => (
              <li key={i} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/70">
                {rec}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
