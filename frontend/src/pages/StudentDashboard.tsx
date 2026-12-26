import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, CalendarClock, FileBadge2, GraduationCap, QrCode } from "lucide-react";
import { dashboardApi } from "../api/client";
import { drivingAnalysisApi } from "../api/drivingAnalysis";
import { financeApi, progressApi } from "../api/finance";
import { rtoApi } from "../api/rto";
import { AppLayout } from "../components/AppLayout";
import { StatCard } from "../components/StatCard";
import type { StudentDashboardData } from "../types/auth";
import type { AnalysisResult } from "../types/drivingAnalysis";
import type { Invoice, StudentProgressSummary } from "../types/finance";
import type { DLApplication, LLApplication, RTOTest } from "../types/rto";
import { AIPerformancePanel } from "./AIPerformancePanel";
import { BookingsPanel } from "./BookingsPanel";
import { LearningPanel } from "./LearningPanel";
import { StudentCoursesPanel } from "./StudentCoursesPanel";
import { VirtualCoachPanel } from "./VirtualCoachPanel";

export function StudentDashboard() {
  const [tab, setTab] = useState("overview");
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [progress, setProgress] = useState<StudentProgressSummary | null>(null);
  const [llApps, setLlApps] = useState<LLApplication[]>([]);
  const [dlApps, setDlApps] = useState<DLApplication[]>([]);
  const [rtoTests, setRtoTests] = useState<RTOTest[]>([]);
  const [cvResults, setCvResults] = useState<AnalysisResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    dashboardApi
      .student()
      .then(async (res) => {
        setData(res);
        if (res.student_id) {
          const results = await Promise.allSettled([
            financeApi.listInvoices().then(setInvoices),
            progressApi.getStudentProgress(res.student_id).then(setProgress),
            rtoApi.listLL().then(setLlApps),
            rtoApi.listDL().then(setDlApps),
            rtoApi.listTests().then(setRtoTests),
            drivingAnalysisApi.myResults().then(setCvResults),
          ]);
          const rejected = results.find((r): r is PromiseRejectedResult => r.status === "rejected");
          if (rejected) {
            setError(
              rejected.reason instanceof Error
                ? rejected.reason.message
                : "Some dashboard sections failed to load."
            );
          }
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dashboard."));
  }, []);

  return (
    <AppLayout
      title="Student Learning Portal"
      subtitle="Course progress, bookings & driving education"
      activeTab={tab}
      onSelectTab={setTab}
      navItems={[
        { id: "overview", label: "Overview" },
        { id: "courses", label: "Courses & AI Lab" },
        { id: "lessons", label: "My Lessons" },
        { id: "progress", label: "Driving Progress" },
        { id: "ai-analytics", label: "AI Performance" },
        { id: "virtual", label: "Virtual Coach (3D)" },
        { id: "learning", label: "AI Learning & Tests" },
        { id: "cv", label: "Driving Analysis" },
        { id: "finance", label: "Invoices & Payments" },
        { id: "rto", label: "Licence & RTO" },
      ]}
    >
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {!data ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Loading student portal...
        </div>
      ) : tab === "courses" ? (
        <StudentCoursesPanel />
      ) : tab === "lessons" ? (
        <BookingsPanel />
      ) : tab === "ai-analytics" ? (
        <AIPerformancePanel />
      ) : tab === "virtual" ? (
        <VirtualCoachPanel />
      ) : tab === "learning" ? (
        <LearningPanel />
      ) : tab === "cv" ? (
        <div className="space-y-4">
          {cvResults.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              No instructor-reviewed video analysis reports available yet.
            </div>
          ) : (
            cvResults.map((res) => (
              <div
                key={res.id}
                className="space-y-2 rounded-xl border border-slate-200 bg-white p-5 text-xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="font-semibold text-sm">
                  Reviewed Session Analysis #{res.id} ({res.frames_analyzed} frames)
                </div>
                {res.reviews.map((rv) => (
                  <div key={rv.id} className="rounded bg-slate-50 p-3 dark:bg-slate-800">
                    {rv.comments && <p>Instructor: {rv.comments}</p>}
                    {rv.recommended_practice && (
                      <p className="font-medium text-brand-600">
                        Recommended Practice: {rv.recommended_practice}
                      </p>
                    )}
                  </div>
                ))}
                {res.events.length > 0 && (
                  <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                    {res.events.map((ev) => (
                      <li key={ev.id} className="flex justify-between py-1.5">
                        <span>
                          [{ev.timestamp_sec}s] {ev.label}
                        </span>
                        <span className="capitalize">{ev.review_status}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))
          )}
        </div>
      ) : tab === "progress" ? (
        !progress ? (
          <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            No driving progress recorded yet.
          </div>
        ) : (
          <div className="space-y-6">
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">My Driving Skills</h2>
              <div className="grid gap-2 sm:grid-cols-3">
                {progress.standard_skills.map((sk) => (
                  <div
                    key={sk}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <span>{sk}</span>
                    <span className="font-semibold capitalize text-brand-600">
                      {progress.latest_skills[sk]
                        ? progress.latest_skills[sk].rating.replace("_", " ")
                        : "not started"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">My Theory Test Results</h2>
              {progress.theory_tests.length === 0 ? (
                <p className="text-xs text-slate-500">No theory tests recorded yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                  {progress.theory_tests.map((t) => (
                    <li key={t.id} className="flex justify-between py-2">
                      <span>
                        Attempt #{t.attempt_number} ({t.test_date}) — {t.score_percent}%
                      </span>
                      <span className={t.passed ? "font-semibold text-emerald-600" : "text-red-600"}>
                        {t.passed ? "PASSED" : "FAILED"}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )
      ) : tab === "rto" ? (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">My Licence Applications</h2>
            {llApps.length === 0 && dlApps.length === 0 ? (
              <p className="text-xs text-slate-500">No licence applications started yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {llApps.map((ll) => (
                  <div key={ll.id} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                    <strong>LL {ll.application_ref}</strong> — Status:{" "}
                    <span className="capitalize">{ll.status.replace(/_/g, " ")}</span>
                    {ll.ll_number && (
                      <div className="mt-1 text-slate-500">
                        LL No: {ll.ll_number} · Issued: {ll.issue_date} · Earliest DL Test:{" "}
                        {ll.earliest_dl_test_date} · Expires: {ll.expiry_date}
                      </div>
                    )}
                  </div>
                ))}
                {dlApps.map((dl) => (
                  <div key={dl.id} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                    <strong>DL {dl.application_ref}</strong> — Status:{" "}
                    <span className="capitalize">{dl.status.replace(/_/g, " ")}</span>
                    {dl.dl_number && <div className="mt-1 text-slate-500">DL No: {dl.dl_number}</div>}
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">My RTO Test History</h2>
            {rtoTests.length === 0 ? (
              <p className="text-xs text-slate-500">No RTO tests scheduled yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                {rtoTests.map((t) => (
                  <li key={t.id} className="flex justify-between py-2">
                    <span>
                      {t.booking_ref} · Attempt #{t.attempt_number} · {t.test_date} ({t.rto_office_name})
                    </span>
                    <span className="capitalize font-semibold">{t.outcome}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      ) : tab === "finance" ? (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="px-4 py-3">Invoice</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Total</th>
                <th className="px-4 py-3">Paid</th>
                <th className="px-4 py-3">Balance</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {invoices.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                    No invoices available.
                  </td>
                </tr>
              ) : (
                invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                      {inv.invoice_number}
                    </td>
                    <td className="px-4 py-3 text-xs">{inv.invoice_date}</td>
                    <td className="px-4 py-3">₹{inv.total_amount}</td>
                    <td className="px-4 py-3 text-emerald-600">₹{inv.amount_paid}</td>
                    <td className="px-4 py-3 font-semibold">₹{inv.balance_due}</td>
                    <td className="px-4 py-3 capitalize text-xs">{inv.status.replace("_", " ")}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Enrolled Course"
              value={data.metrics.enrolled_course}
              icon={<GraduationCap className="h-5 w-5" />}
            />
            <StatCard
              label="Lessons Completed"
              value={data.metrics.lessons_completed}
              icon={<BookOpen className="h-5 w-5" />}
            />
            <StatCard
              label="Upcoming Bookings"
              value={data.metrics.upcoming_bookings}
              icon={<CalendarClock className="h-5 w-5" />}
            />
            <StatCard
              label="Licence / RTO Status"
              value={data.metrics.rto_status}
              icon={<FileBadge2 className="h-5 w-5" />}
            />
          </div>

          {(data as StudentDashboardData & { student_id?: number | null }).student_id && (
            <div className="flex items-center justify-between rounded-xl border border-brand-500/30 bg-brand-50/40 p-4 dark:bg-slate-900">
              <div>
                <h2 className="text-sm font-semibold">Your Student Profile & QR ID</h2>
                <p className="text-xs text-slate-500">
                  View your enrolled courses, uploaded documents, and QR student pass.
                </p>
              </div>
              <Link
                to={`/students/${(data as StudentDashboardData & { student_id?: number | null }).student_id}`}
                className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                <QrCode className="h-4 w-4" />
                Open My Profile
              </Link>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 text-sm font-semibold">Available Driving Courses</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {data.available_courses.map((c) => (
                <div
                  key={c.code}
                  className="rounded-xl border border-slate-200 p-4 dark:border-slate-800"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold">{c.name}</h3>
                    {c.includes_rto && (
                      <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700 dark:bg-brand-600/20 dark:text-brand-100">
                        + RTO
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-xl font-bold">₹{c.fee_inr.toLocaleString("en-IN")}</p>
                  <p className="mt-1 text-xs text-slate-500">
                    {c.lessons} lesson(s) · {c.duration_minutes} min each
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
}
