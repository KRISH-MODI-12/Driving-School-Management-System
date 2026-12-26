import { useMemo, useState } from "react";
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
import { AlertTriangle, Award, CheckCircle2, ClipboardList, ShieldCheck } from "lucide-react";
import { StatCard } from "./StatCard";
import type { AnalysisResult } from "../types/drivingAnalysis";

interface SimSummary {
  is_simulated_demo?: boolean;
  source_label?: string;
  analysis_date?: string;
  student_code?: string;
  student_name?: string;
  session_info?: string;
  performance_tier?: string;
  overall_score?: number;
  metrics?: {
    steering_control?: number;
    lane_discipline?: number;
    speed_management?: number;
    braking_control?: number;
    turning_technique?: number;
  };
  safety_observations?: string[];
  improvement_recommendations?: string[];
  review_status?: string;
}

function tierBadgeClass(tier?: string): string {
  if (tier === "Excellent") return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300";
  if (tier === "Good") return "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300";
  if (tier === "Average") return "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300";
  return "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300";
}

export function StudentDrivingAnalysisView({ results }: { results: AnalysisResult[] }) {
  const [selectedId, setSelectedId] = useState<number | null>(results[0]?.id ?? null);

  const active = useMemo(
    () => results.find((r) => r.id === selectedId) ?? results[0] ?? null,
    [results, selectedId]
  );

  const trendData = useMemo(() => {
    return [...results]
      .reverse()
      .map((r, i) => {
        const s = (r.summary_json || {}) as SimSummary;
        return {
          session: s.analysis_date || `Session ${i + 1}`,
          score: typeof s.overall_score === "number" ? s.overall_score : 75,
        };
      });
  }, [results]);

  if (results.length === 0 || !active) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
        No instructor-reviewed driving analysis reports available yet.
      </div>
    );
  }

  const s = (active.summary_json || {}) as SimSummary;
  const isSim = Boolean(s.is_simulated_demo);
  const m = s.metrics || {};
  const breakdownData = [
    { metric: "Steering", score: m.steering_control ?? 0 },
    { metric: "Lane", score: m.lane_discipline ?? 0 },
    { metric: "Speed", score: m.speed_management ?? 0 },
    { metric: "Braking", score: m.braking_control ?? 0 },
    { metric: "Turning", score: m.turning_technique ?? 0 },
  ];

  const latestOverall = typeof s.overall_score === "number" ? s.overall_score : null;
  const tier = s.performance_tier || (latestOverall !== null ? (latestOverall >= 90 ? "Excellent" : latestOverall >= 80 ? "Good" : latestOverall >= 65 ? "Average" : "Needs Improvement") : "Reviewed");

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base font-semibold">Driving Analysis &amp; Performance Reports</h2>
            {isSim ? (
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                SIMULATED DEMO DATA
              </span>
            ) : (
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                CV VIDEO ANALYSIS
              </span>
            )}
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            {s.student_name || active.student_name || "Student"} {s.student_code ? `(${s.student_code})` : ""} ·{" "}
            {s.session_info || `Session Analysis #${active.id}`}
          </p>
        </div>
        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${tierBadgeClass(tier)}`}>
          {tier}
        </span>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Overall Driving Score"
          value={latestOverall !== null ? `${latestOverall} / 100` : `${active.frames_analyzed} frames`}
          hint={s.analysis_date || active.created_at.slice(0, 10)}
          icon={<Award className="h-4 w-4 text-brand-600" />}
        />
        <StatCard
          label="Review Status"
          value={s.review_status || (active.reviews.length > 0 ? "Reviewed" : "Pending")}
          hint={`${active.reviews.length} instructor review(s)`}
          icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />}
        />
        <StatCard
          label="Seatbelt & Posture"
          value={active.seatbelt_status}
          hint={`Posture: ${active.posture_status.replace(/_/g, " ")}`}
          icon={<ShieldCheck className="h-4 w-4 text-sky-600" />}
        />
        <StatCard
          label="Reports Recorded"
          value={results.length}
          hint="Select a session below"
          icon={<ClipboardList className="h-4 w-4 text-indigo-600" />}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Skill Performance Breakdown</h3>
          <div className="h-[220px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={breakdownData} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="score" name="Score" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Overall Score Progression</h3>
          <div className="h-[220px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="session" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="score" name="Overall Score" stroke="#10b981" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Observations, Recommendations & Instructor Feedback */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="text-sm font-semibold">Safety Observations</h3>
          <ul className="space-y-2 text-xs text-slate-700 dark:text-slate-300">
            {(s.safety_observations || [`Head orientation: ${active.dominant_head_orientation}`, `Hands: ${active.hand_position_status}`]).map((obs, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
                <span>{obs}</span>
              </li>
            ))}
          </ul>

          <h3 className="pt-2 text-sm font-semibold">Improvement Recommendations</h3>
          <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
            {(s.improvement_recommendations || ["Continue practicing smooth braking and mirror checks."]).map((rec, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="text-sm font-semibold">Instructor Feedback</h3>
          {active.reviews.length === 0 ? (
            <p className="text-xs text-slate-500">No instructor comments added yet.</p>
          ) : (
            <div className="space-y-2">
              {active.reviews.map((rv) => (
                <div key={rv.id} className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800">
                  {rv.comments && <p className="text-slate-800 dark:text-slate-200">{rv.comments}</p>}
                  {rv.recommended_practice && (
                    <p className="mt-1.5 font-medium text-brand-600">
                      Recommended Practice: {rv.recommended_practice}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}

          <h3 className="pt-2 text-sm font-semibold">Historical Analysis Reports</h3>
          <div className="space-y-2">
            {results.map((r) => {
              const rs = (r.summary_json || {}) as SimSummary;
              const isSelected = r.id === active.id;
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => setSelectedId(r.id)}
                  className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-xs transition ${
                    isSelected
                      ? "border-brand-500 bg-brand-50/50 dark:bg-brand-950/30"
                      : "border-slate-200 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                  }`}
                >
                  <div>
                    <div className="font-medium">
                      {rs.analysis_date || r.created_at.slice(0, 10)} · {rs.session_info || `Session #${r.id}`}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {rs.is_simulated_demo ? "SIMULATED DEMO DATA" : "CV Video Analysis"}
                    </div>
                  </div>
                  <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${tierBadgeClass(rs.performance_tier)}`}>
                    {typeof rs.overall_score === "number" ? `${rs.overall_score}/100` : `#${r.id}`}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
