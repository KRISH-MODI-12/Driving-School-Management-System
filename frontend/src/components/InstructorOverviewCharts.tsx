import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BarChart3, Calendar, RefreshCw } from "lucide-react";
import { dashboardApi } from "../api/client";
import { AnalyticsRange, InstructorAnalyticsData } from "../types/auth";

const RANGE_OPTIONS: { value: AnalyticsRange; label: string }[] = [
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
  { value: "6m", label: "6 months" },
  { value: "1y", label: "1 year" },
];

const STAGE_COLORS: Record<string, string> = {
  "Not Started": "#94a3b8",
  Beginner: "#38bdf8",
  Intermediate: "#2563eb",
  Advanced: "#f59e0b",
  Completed: "#10b981",
};

const LESSON_STATUS_COLORS: Record<string, string> = {
  Scheduled: "#2563eb",
  Completed: "#10b981",
  Missed: "#ef4444",
  Rescheduled: "#f59e0b",
};

function ChartEmptyState({ message }: { message: string }) {
  return (
    <div className="flex h-[250px] flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 text-center dark:border-slate-800">
      <BarChart3 className="mb-2 h-6 w-6 text-slate-400" />
      <p className="px-4 text-sm text-slate-500 dark:text-slate-400">{message}</p>
    </div>
  );
}

export function InstructorOverviewCharts() {
  const [range, setRange] = useState<AnalyticsRange>("6m");
  const [analytics, setAnalytics] = useState<InstructorAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async (selectedRange: AnalyticsRange) => {
    setLoading(true);
    setError(null);
    try {
      const res = await dashboardApi.instructorAnalytics(selectedRange);
      setAnalytics(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load instructor analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics(range);
  }, [range, loadAnalytics]);

  const hasProgress = analytics?.student_progress.some((s) => s.count > 0) ?? false;
  const hasHours = analytics?.weekly_driving_hours.some((h) => h.hours > 0) ?? false;
  const hasImprovement =
    analytics?.performance_improvement.some((p) => p.avg_score !== null) ?? false;
  const hasLessonStatuses =
    analytics?.lesson_status_distribution.some((s) => s.count > 0) ?? false;

  return (
    <section aria-label="Instructor Analytics" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Assigned Students &amp; Training Analytics
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Scoped strictly to your assigned learners, practical hours, skill assessments, and lesson outcomes
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div
            role="group"
            aria-label="Instructor analytics date range"
            className="inline-flex items-center rounded-lg border border-slate-200 bg-white p-1 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <Calendar className="mx-2 hidden h-3.5 w-3.5 text-slate-400 sm:block" />
            {RANGE_OPTIONS.map((opt) => {
              const active = range === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setRange(opt.value)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "bg-brand-600 text-white shadow-sm"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            onClick={() => void loadAnalytics(range)}
            disabled={loading}
            title="Refresh analytics"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 shadow-sm hover:bg-slate-50 disabled:opacity-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => void loadAnalytics(range)}
            className="rounded-md border border-red-300 bg-white px-3 py-1 text-xs font-semibold text-red-700 hover:bg-red-50 dark:border-red-800 dark:bg-red-900/40 dark:text-red-200"
          >
            Retry
          </button>
        </div>
      )}

      {loading && !analytics ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {[1, 2, 3, 4].map((idx) => (
            <div
              key={idx}
              className="h-[330px] animate-pulse rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="h-4 w-44 rounded bg-slate-200 dark:bg-slate-800" />
              <div className="mt-2 h-3 w-56 rounded bg-slate-100 dark:bg-slate-800/70" />
              <div className="mt-6 h-[220px] rounded-lg bg-slate-100 dark:bg-slate-800/50" />
            </div>
          ))}
        </div>
      ) : analytics ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* 1. My Students' Learning Progress */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  My Students&apos; Learning Progress
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Assigned students by skill &amp; lesson mastery stage
                </p>
              </div>
              <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-700 dark:bg-brand-600/20 dark:text-brand-100">
                {analytics.assigned_students_count} assigned
              </span>
            </div>

            {!hasProgress ? (
              <ChartEmptyState message="No assigned students found for progress tracking." />
            ) : (
              <div className="h-[250px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics.student_progress}
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="stage"
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(value) => [`${value} students`, "Assigned"]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="count" name="Students" radius={[6, 6, 0, 0]} maxBarSize={42}>
                      {analytics.student_progress.map((entry) => (
                        <Cell
                          key={entry.stage}
                          fill={STAGE_COLORS[entry.stage] ?? "#2563eb"}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* 2. Weekly Practical Driving Hours */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Weekly Practical Driving Hours
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Completed behind-the-wheel hours in selected window
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {analytics.weekly_driving_hours
                  .reduce((sum, h) => sum + h.hours, 0)
                  .toFixed(1)}{" "}
                hrs
              </span>
            </div>

            {!hasHours ? (
              <ChartEmptyState message="No completed practical driving hours in this period." />
            ) : (
              <div className="h-[250px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics.weekly_driving_hours}
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(value) => [`${value} hrs`, "Practical Hours"]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar
                      dataKey="hours"
                      name="Driving Hours"
                      fill="#0ea5e9"
                      radius={[6, 6, 0, 0]}
                      maxBarSize={38}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* 3. Student Performance Improvement */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Student Performance Improvement
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Average instructor skill assessment score (0–100%)
                </p>
              </div>
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                {analytics.performance_improvement.reduce(
                  (sum, p) => sum + p.assessments_count,
                  0
                )}{" "}
                assessments
              </span>
            </div>

            {!hasImprovement ? (
              <ChartEmptyState message="No skill assessments recorded for assigned students in this period." />
            ) : (
              <div className="h-[250px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={analytics.performance_improvement}
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      domain={[0, 100]}
                      tickFormatter={(v) => `${v}%`}
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(value, _name, props) => [
                        `${value}% (${props?.payload?.assessments_count ?? 0} ratings)`,
                        "Avg Skill Score",
                      ]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="avg_score"
                      name="Avg Skill Score (%)"
                      stroke="#10b981"
                      strokeWidth={2.5}
                      connectNulls
                      dot={{ r: 3.5, fill: "#10b981" }}
                      activeDot={{ r: 5 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* 4. Lesson Status Distribution */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Lesson Status Distribution
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Scheduled, Completed, Missed &amp; Rescheduled sessions
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {analytics.lesson_status_distribution.reduce((sum, s) => sum + s.count, 0)} lessons
              </span>
            </div>

            {!hasLessonStatuses ? (
              <ChartEmptyState message="No lesson bookings found for assigned students in this period." />
            ) : (
              <div className="h-[250px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.lesson_status_distribution}
                      dataKey="count"
                      nameKey="status"
                      cx="50%"
                      cy="45%"
                      innerRadius={54}
                      outerRadius={84}
                      paddingAngle={3}
                    >
                      {analytics.lesson_status_distribution.map((entry) => (
                        <Cell
                          key={entry.status}
                          fill={LESSON_STATUS_COLORS[entry.status] ?? "#64748b"}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value, _name, props) => [
                        `${value} (${props?.payload?.percentage ?? 0}%)`,
                        props?.payload?.status ?? "Status",
                      ]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend
                      verticalAlign="bottom"
                      wrapperStyle={{ fontSize: "12px" }}
                      formatter={(value: string) => {
                        const item = analytics.lesson_status_distribution.find(
                          (s) => s.status === value
                        );
                        return item ? `${value} (${item.percentage}%)` : value;
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}
