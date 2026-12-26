import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, CheckCircle2, TrendingUp } from "lucide-react";
import { ecosystemApi, type AIReportData } from "../api/ecosystem";

function severityBadge(sev?: string): string {
  if (sev === "high") return "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300";
  if (sev === "low") return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";
  return "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300";
}

export function AIPerformancePanel({ studentId }: { studentId?: number }) {
  const [report, setReport] = useState<AIReportData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setError(null);
    setReport(null); // clear stale data immediately when switching students
    const req = studentId
      ? ecosystemApi.studentAiReport(studentId)
      : ecosystemApi.myAiReport();
    req
      .then((data) => {
        if (active) setReport(data);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Could not load AI performance report.");
        }
      });
    return () => {
      active = false;
    };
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

  const comparisonChartData = [
    { name: "AI Simulator", score: report.ai_vs_instructor.ai_simulator_avg ?? 0 },
    { name: "Theory Tests", score: report.ai_vs_instructor.theory_test_avg ?? 0 },
    { name: "Instructor Practical", score: report.ai_vs_instructor.instructor_practical_avg ?? 0 },
  ];

  return (
    <div className="space-y-6">
      {/* Student Header + Demo Label */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3.5 dark:border-slate-800 dark:bg-slate-900">
        <div className="text-sm font-semibold">
          {report.student_name} {report.student_code ? `(${report.student_code})` : ""}
        </div>
        <div className="flex items-center gap-2">
          {report.is_simulated_demo && (
            <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
              SIMULATED DEMO DATA
            </span>
          )}
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              report.needs_additional_training
                ? "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300"
                : "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
            }`}
          >
            {report.needs_additional_training ? "Needs Additional Practice" : "On Track"}
          </span>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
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
            {report.trend_status.replace(/_/g, " ")} ({report.trend_delta >= 0 ? "+" : ""}
            {report.trend_delta})
          </div>
        </div>
      </div>

      {/* Weekly Progress Trend & AI vs Instructor Evaluation */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Weekly Progress Trend</h3>
          {report.weekly_progress.length === 0 ? (
            <p className="text-xs text-slate-500">No weekly simulator/test records yet.</p>
          ) : (
            <div className="h-[230px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={report.weekly_progress} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line type="monotone" dataKey="avg_score" name="Driving Score" stroke="#2563eb" strokeWidth={2.5} dot={{ r: 3.5 }} />
                  <Line type="monotone" dataKey="accuracy_pct" name="Accuracy %" stroke="#10b981" strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="safety_score" name="Safety Score" stroke="#f59e0b" strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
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

          <div className="mt-3 h-[140px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="score" name="Score" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Instructor Feedback, Repeated Mistakes & Recommendations */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Latest Instructor Feedback</h3>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-500">Instructor</span>
              <span className="font-medium">{report.ai_vs_instructor.latest_instructor_name || "Assigned Instructor"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Assessment Date</span>
              <span className="font-medium">{report.ai_vs_instructor.latest_assessment_date || "—"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Practical Score</span>
              <span className="font-medium">{report.ai_vs_instructor.instructor_practical_avg ?? "—"}</span>
            </div>
            {report.ai_vs_instructor.latest_instructor_remarks && (
              <div className="rounded-lg bg-slate-50 p-3 text-slate-700 dark:bg-slate-800/70 dark:text-slate-200">
                {report.ai_vs_instructor.latest_instructor_remarks}
              </div>
            )}
            {report.ai_vs_instructor.areas_requiring_improvement &&
              report.ai_vs_instructor.areas_requiring_improvement.length > 0 && (
                <div>
                  <div className="mb-1 text-[11px] font-semibold text-slate-500">Areas Requiring Improvement</div>
                  <div className="flex flex-wrap gap-1.5">
                    {report.ai_vs_instructor.areas_requiring_improvement.map((area) => (
                      <span
                        key={area}
                        className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                      >
                        {area}
                      </span>
                    ))}
                  </div>
                </div>
              )}
          </div>
          <p className="mt-3 text-[11px] text-slate-400">{report.data_grounding_note}</p>
        </div>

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
                  <div className="flex items-center gap-2">
                    {m.severity && (
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${severityBadge(m.severity)}`}>
                        {m.severity}
                      </span>
                    )}
                    <span className="font-semibold text-amber-600">{m.count}×</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            Personalized Recommendations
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
