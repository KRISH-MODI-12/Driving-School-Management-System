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
import { AdminAnalyticsData, AnalyticsRange } from "../types/auth";

const RANGE_OPTIONS: { value: AnalyticsRange; label: string }[] = [
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
  { value: "6m", label: "6 months" },
  { value: "1y", label: "1 year" },
];

const COURSE_COLORS = ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899"];

const STAGE_COLORS: Record<string, string> = {
  "Not Started": "#94a3b8",
  Beginner: "#38bdf8",
  Intermediate: "#2563eb",
  Advanced: "#f59e0b",
  Completed: "#10b981",
};

function formatInr(value: number): string {
  return `₹${Math.round(value).toLocaleString("en-IN")}`;
}

function formatAxisInr(value: number): string {
  if (value >= 100000) return `₹${(value / 100000).toFixed(1)}L`;
  if (value >= 1000) return `₹${(value / 1000).toFixed(0)}k`;
  return `₹${value}`;
}

function ChartEmptyState({ message }: { message: string }) {
  return (
    <div className="flex h-[260px] flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 text-center dark:border-slate-800">
      <BarChart3 className="mb-2 h-6 w-6 text-slate-400" />
      <p className="text-sm text-slate-500 dark:text-slate-400">{message}</p>
    </div>
  );
}

export function AdminOverviewCharts() {
  const [range, setRange] = useState<AnalyticsRange>("6m");
  const [analytics, setAnalytics] = useState<AdminAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async (selectedRange: AnalyticsRange) => {
    setLoading(true);
    setError(null);
    try {
      const res = await dashboardApi.adminAnalytics(selectedRange);
      setAnalytics(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics(range);
  }, [range, loadAnalytics]);

  const hasEnrollments =
    analytics?.enrollment_trend.some((point) => point.count > 0) ?? false;
  const hasCourseDistribution = (analytics?.course_distribution.length ?? 0) > 0;
  const hasProgress =
    analytics?.progress_overview.some((stage) => stage.count > 0) ?? false;
  const hasRevenue =
    analytics?.revenue_trend.some((point) => point.revenue_inr > 0) ?? false;
  const hasInstructorPerf =
    (analytics?.instructor_performance?.length ?? 0) > 0 &&
    analytics!.instructor_performance.some(
      (i) => i.completed_lessons > 0 || i.assessments_logged > 0
    );

  const granularityLabel = analytics?.granularity === "day" ? "Daily" : "Monthly";

  return (
    <section aria-label="Overview Analytics" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Performance &amp; Operations Analytics
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Live database metrics across registrations, course enrollments, learning stages, and INR collections
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div
            role="group"
            aria-label="Analytics date range"
            className="inline-flex items-center rounded-lg border border-slate-200 bg-white p-1 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <Calendar className="mx-2 h-3.5 w-3.5 text-slate-400 hidden sm:block" />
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
              className="h-[340px] animate-pulse rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="h-4 w-44 rounded bg-slate-200 dark:bg-slate-800" />
              <div className="mt-2 h-3 w-56 rounded bg-slate-100 dark:bg-slate-800/70" />
              <div className="mt-6 h-[230px] rounded-lg bg-slate-100 dark:bg-slate-800/50" />
            </div>
          ))}
        </div>
      ) : analytics ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* 1. Student Enrollment Trend */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Student Enrollment Trend
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {granularityLabel} new student registrations
                </p>
              </div>
              <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-700 dark:bg-brand-600/20 dark:text-brand-100">
                {analytics.enrollment_trend.reduce((sum, p) => sum + p.count, 0)} total
              </span>
            </div>

            {!hasEnrollments ? (
              <ChartEmptyState message="No student registrations recorded in this period." />
            ) : (
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={analytics.enrollment_trend}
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
                      allowDecimals={false}
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(value) => [`${value} students`, "Registrations"]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="count"
                      name="New Students"
                      stroke="#2563eb"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: "#2563eb" }}
                      activeDot={{ r: 5 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* 2. Course Distribution */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Course Distribution
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Active &amp; completed enrollments by driving course
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {analytics.course_distribution.reduce((sum, c) => sum + c.count, 0)} enrollments
              </span>
            </div>

            {!hasCourseDistribution ? (
              <ChartEmptyState message="No course enrollments recorded in this period." />
            ) : (
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.course_distribution}
                      dataKey="count"
                      nameKey="course_name"
                      cx="50%"
                      cy="45%"
                      innerRadius={56}
                      outerRadius={88}
                      paddingAngle={3}
                    >
                      {analytics.course_distribution.map((entry, idx) => (
                        <Cell
                          key={entry.course_name}
                          fill={COURSE_COLORS[idx % COURSE_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value, _name, props) => [
                        `${value} (${props?.payload?.percentage ?? 0}%)`,
                        props?.payload?.course_name ?? "Course",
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
                        const item = analytics.course_distribution.find(
                          (c) => c.course_name === value
                        );
                        return item ? `${value} (${item.percentage}%)` : value;
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* 3. Student Progress Overview */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Student Progress Overview
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Students grouped by lesson completion stage
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {analytics.progress_overview.reduce((sum, s) => sum + s.count, 0)} students
              </span>
            </div>

            {!hasProgress ? (
              <ChartEmptyState message="No student progress records found in this period." />
            ) : (
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics.progress_overview}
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
                      formatter={(value) => [`${value} students`, "Count"]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="count" name="Students" radius={[6, 6, 0, 0]} maxBarSize={44}>
                      {analytics.progress_overview.map((entry) => (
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

          {/* 4. Monthly Revenue Analytics */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Monthly Revenue Analytics
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {granularityLabel} successful fee collections (INR)
                </p>
              </div>
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                {formatInr(
                  analytics.revenue_trend.reduce((sum, p) => sum + p.revenue_inr, 0)
                )}
              </span>
            </div>

            {!hasRevenue ? (
              <ChartEmptyState message="No successful fee payments recorded in this period." />
            ) : (
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={analytics.revenue_trend}
                    margin={{ top: 8, right: 12, left: 4, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="label"
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tickFormatter={formatAxisInr}
                      tick={{ fontSize: 11, fill: "#64748b" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(value) => [formatInr(Number(value)), "Revenue"]}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="revenue_inr"
                      name="Fee Collection (₹)"
                      stroke="#10b981"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: "#10b981" }}
                      activeDot={{ r: 5 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* 5. Instructor Performance Analytics */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-2">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Instructor Performance Analytics
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Completed lessons &amp; student skill assessments logged per instructor
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {analytics.instructor_performance?.length ?? 0} instructors
              </span>
            </div>

            {!hasInstructorPerf ? (
              <ChartEmptyState message="No instructor lessons or assessments recorded in this period." />
            ) : (
              <div className="h-[270px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics.instructor_performance}
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="instructor_name"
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
                      formatter={(value, name, props) => {
                        if (name === "Assessments Logged") {
                          return [
                            `${value} (Avg skill: ${props?.payload?.avg_skill_score ?? 0}%)`,
                            name,
                          ];
                        }
                        return [value, name];
                      }}
                      contentStyle={{
                        borderRadius: "0.5rem",
                        borderColor: "#cbd5e1",
                        fontSize: "0.75rem",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar
                      dataKey="completed_lessons"
                      name="Completed Lessons"
                      fill="#2563eb"
                      radius={[6, 6, 0, 0]}
                      maxBarSize={36}
                    />
                    <Bar
                      dataKey="assessments_logged"
                      name="Assessments Logged"
                      fill="#10b981"
                      radius={[6, 6, 0, 0]}
                      maxBarSize={36}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}
