import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { StatCard } from "../components/StatCard";

interface ExamAnalyticsPayload {
  theory_pass_percent: number;
  theory_total: number;
  theory_passed: number;
  practical_pass_percent: number;
  practical_total: number;
  practical_passed: number;
  practical_failed: number;
  total_tests_attempted: number;
  retest_count: number;
  course_wise: { course_name: string; passed: number; total: number; pass_percent: number }[];
  monthly_performance: { month: string; passed: number; total: number; pass_percent: number }[];
  instructor_wise: { instructor_name: string; passed: number; total: number; pass_percent: number }[];
  student_history: {
    exam_type: string;
    student_code: string;
    student_name: string;
    test_date: string;
    score: string;
    passed: boolean;
    attempt: number;
    is_demo: boolean;
  }[];
}

export function ExamAnalyticsPanel() {
  const [data, setData] = useState<ExamAnalyticsPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<ExamAnalyticsPayload>("/dashboards/exams/analytics")
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load exam analytics."));
  }, []);

  if (error) {
    return <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>;
  }
  if (!data) {
    return <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">Loading examination analytics...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Theory Pass Rate"
          value={`${data.theory_pass_percent}%`}
          hint={`${data.theory_passed} / ${data.theory_total} passed`}
        />
        <StatCard
          label="Practical Pass Rate"
          value={`${data.practical_pass_percent}%`}
          hint={`${data.practical_passed} passed · ${data.practical_failed} failed`}
        />
        <StatCard
          label="Total Tests Attempted"
          value={data.total_tests_attempted}
        />
        <StatCard
          label="Retests Scheduled"
          value={data.retest_count}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Course-Wise Practical Pass %</h3>
          {data.course_wise.length === 0 ? (
            <p className="text-xs text-slate-500">No completed practical exams yet.</p>
          ) : (
            <div className="h-[240px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.course_wise} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="course_name" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v) => [`${v}%`, "Pass Rate"]} />
                  <Bar dataKey="pass_percent" fill="#2563eb" radius={[6, 6, 0, 0]} maxBarSize={42} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Monthly Examination Pass Trend</h3>
          {data.monthly_performance.length === 0 ? (
            <p className="text-xs text-slate-500">No monthly exam data yet.</p>
          ) : (
            <div className="h-[240px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.monthly_performance} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v) => [`${v}%`, "Pass Rate"]} />
                  <Line type="monotone" dataKey="pass_percent" stroke="#10b981" strokeWidth={2.5} dot={{ r: 3.5 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="mb-3 text-sm font-semibold">Instructor-Wise Student Practical Pass %</h3>
        {data.instructor_wise.length === 0 ? (
          <p className="text-xs text-slate-500">No instructor exam outcomes recorded yet.</p>
        ) : (
          <div className="h-[230px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.instructor_wise} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="instructor_name" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip formatter={(v) => [`${v}%`, "Pass Rate"]} />
                <Bar dataKey="pass_percent" fill="#0ea5e9" radius={[6, 6, 0, 0]} maxBarSize={42} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="mb-3 text-sm font-semibold">Student Examination History</h3>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="py-2">Student</th>
              <th className="py-2">Exam</th>
              <th className="py-2">Date</th>
              <th className="py-2">Score / Outcome</th>
              <th className="py-2">Attempt</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.student_history.map((h, i) => (
              <tr key={i}>
                <td className="py-2">
                  <span className="font-medium">{h.student_name}</span>{" "}
                  <span className="font-mono text-slate-500">({h.student_code})</span>
                  {h.is_demo && (
                    <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                      DEMO
                    </span>
                  )}
                </td>
                <td className="py-2 capitalize">{h.exam_type}</td>
                <td className="py-2">{h.test_date}</td>
                <td className={`py-2 font-semibold ${h.passed ? "text-emerald-600" : "text-red-600"}`}>
                  {h.score}
                </td>
                <td className="py-2">#{h.attempt}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
