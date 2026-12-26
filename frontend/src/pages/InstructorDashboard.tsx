import { Suspense, lazy, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, CheckCircle2, ClipboardCheck, LogIn, LogOut, Users } from "lucide-react";
import { dashboardApi } from "../api/client";
import { instructorsApi } from "../api/instructors";
import { AppLayout } from "../components/AppLayout";
import { InstructorOverviewCharts } from "../components/InstructorOverviewCharts";
import { StatCard } from "../components/StatCard";
import type { LiveInstructorDashboardData } from "../types/instructor";

const AIPerformancePanel = lazy(() => import("./AIPerformancePanel").then((m) => ({ default: m.AIPerformancePanel })));
const BookingsPanel = lazy(() => import("./BookingsPanel").then((m) => ({ default: m.BookingsPanel })));
const DrivingAnalysisPanel = lazy(() => import("./DrivingAnalysisPanel").then((m) => ({ default: m.DrivingAnalysisPanel })));
const ExamAnalyticsPanel = lazy(() => import("./ExamAnalyticsPanel").then((m) => ({ default: m.ExamAnalyticsPanel })));
const InstructorVirtualReviewPanel = lazy(() => import("./InstructorVirtualReviewPanel").then((m) => ({ default: m.InstructorVirtualReviewPanel })));
const IntelligencePanel = lazy(() => import("./IntelligencePanel").then((m) => ({ default: m.IntelligencePanel })));
const LearningAdminPanel = lazy(() => import("./LearningAdminPanel").then((m) => ({ default: m.LearningAdminPanel })));
const ProgressPanel = lazy(() => import("./ProgressPanel").then((m) => ({ default: m.ProgressPanel })));
const StudentsPanel = lazy(() => import("./StudentsPanel").then((m) => ({ default: m.StudentsPanel })));
const VehiclesPanel = lazy(() => import("./VehiclesPanel").then((m) => ({ default: m.VehiclesPanel })));

const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function InstructorDashboard() {
  const [tab, setTab] = useState("overview");
  const [selectedAiStudentId, setSelectedAiStudentId] = useState<number | null>(null);
  const [data, setData] = useState<LiveInstructorDashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [phone, setPhone] = useState("");
  const [specialization, setSpecialization] = useState("");

  async function loadDashboard() {
    setError(null);
    try {
      const res = await dashboardApi.instructor();
      setData(res);
      if (res.instructor) {
        setPhone(res.instructor.phone);
        setSpecialization(res.instructor.specialization || "");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  async function handleCheckIn() {
    if (!data?.instructor) return;
    setError(null);
    try {
      await instructorsApi.checkIn(data.instructor.id);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check-in failed.");
    }
  }

  async function handleCheckOut() {
    if (!data?.instructor) return;
    setError(null);
    try {
      await instructorsApi.checkOut(data.instructor.id);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check-out failed.");
    }
  }

  async function handleSaveSelf(e: React.FormEvent) {
    e.preventDefault();
    if (!data?.instructor) return;
    setError(null);
    try {
      await instructorsApi.updateSelf(data.instructor.id, {
        phone,
        specialization: specialization || undefined,
      });
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update profile.");
    }
  }

  return (
    <AppLayout
      title="Instructor Workspace"
      subtitle="Today's lessons, attendance, weekly schedule & assigned students"
      activeTab={tab}
      onSelectTab={setTab}
      navItems={[
        { id: "overview", label: "Overview" },
        { id: "bookings", label: "Schedule & Lessons" },
        { id: "progress", label: "Driving Progress" },
        { id: "ai-reports", label: "AI & Progress Reports" },
        { id: "virtual", label: "3D Simulator Review" },
        { id: "learning-results", label: "Student Test Results" },
        { id: "cv", label: "CV Driving Analysis" },
        { id: "vehicles", label: "Vehicle Breakdowns" },
        { id: "exams", label: "Examination Analytics" },
        { id: "intelligence", label: "Vehicle Intelligence" },
        { id: "students", label: "Students & Enquiries" },
        { id: "profile", label: "My Profile" },
      ]}
    >
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      <div className={tab === "overview" ? "space-y-6" : "hidden"}>
        {!data ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            Loading instructor workspace...
          </div>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Assigned Students"
                value={data.metrics.assigned_students}
                icon={<Users className="h-5 w-5" />}
              />
              <StatCard
                label="Today's Lessons"
                value={data.metrics.assigned_sessions_today}
                icon={<Calendar className="h-5 w-5" />}
              />
              <StatCard
                label="Pending Lesson Reports"
                value={data.metrics.pending_lesson_reports}
                icon={<ClipboardCheck className="h-5 w-5" />}
              />
              <StatCard
                label="Today's Attendance"
                value={data.metrics.today_attendance}
                icon={<CheckCircle2 className="h-5 w-5" />}
              />
            </div>

            {data.instructor && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div>
                  <h2 className="text-sm font-semibold">Daily Attendance</h2>
                  <p className="text-xs text-slate-500">
                    Status: {data.metrics.today_attendance}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleCheckIn()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <LogIn className="h-4 w-4" />
                    Check In
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleCheckOut()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    <LogOut className="h-4 w-4" />
                    Check Out
                  </button>
                </div>
              </div>
            )}

            <InstructorOverviewCharts />

            <div className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="mb-3 text-sm font-semibold">Assigned Students</h2>
                {data.assigned_students.length === 0 ? (
                  <p className="text-xs text-slate-500">No students assigned yet.</p>
                ) : (
                  <ul className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
                    {data.assigned_students.map((st) => (
                      <li key={st.assignment_id} className="flex items-center justify-between py-2.5">
                        <div>
                          <span className="font-medium">{st.student_name}</span>
                          <span className="ml-2 font-mono text-xs text-slate-500">
                            {st.student_code}
                          </span>
                        </div>
                        <Link
                          to={`/students/${st.student_id}`}
                          className="text-xs font-medium text-brand-600 hover:underline"
                        >
                          View Profile
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="mb-3 text-sm font-semibold">Weekly Schedule</h2>
                {data.weekly_schedule.length === 0 ? (
                  <p className="text-xs text-slate-500">No weekly schedule configured.</p>
                ) : (
                  <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                    {data.weekly_schedule.map((s) => (
                      <li key={s.day_of_week} className="flex justify-between py-2">
                        <span className="font-medium">{DAY_NAMES[s.day_of_week]}</span>
                        <span>
                          {s.is_working_day
                            ? `${s.start_time} – ${s.end_time} (Break ${s.break_start}–${s.break_end})`
                            : "Weekly Holiday"}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </>
        )}
      </div>

      {tab !== "overview" && data && (
        <Suspense
          fallback={
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              Loading module...
            </div>
          }
        >
          {tab === "bookings" ? (
        <BookingsPanel />
      ) : tab === "progress" ? (
        <ProgressPanel />
      ) : tab === "ai-reports" ? (
        <div className="space-y-4">
          {data.assigned_students.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              No assigned students available for AI performance reporting yet.
            </div>
          ) : (
            <>
              <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                <span className="font-semibold">Select Assigned Student:</span>
                <select
                  value={selectedAiStudentId ?? data.assigned_students[0].student_id}
                  onChange={(e) => setSelectedAiStudentId(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 dark:border-slate-700 dark:bg-slate-800"
                >
                  {data.assigned_students.map((s) => (
                    <option key={s.student_id} value={s.student_id}>
                      {s.student_name} ({s.student_code})
                    </option>
                  ))}
                </select>
              </div>
              <AIPerformancePanel
                studentId={selectedAiStudentId ?? data.assigned_students[0].student_id}
              />
            </>
          )}
        </div>
      ) : tab === "virtual" ? (
        <InstructorVirtualReviewPanel />
      ) : tab === "learning-results" ? (
        <LearningAdminPanel isAdmin={false} />
      ) : tab === "cv" ? (
        <DrivingAnalysisPanel />
      ) : tab === "vehicles" ? (
        <VehiclesPanel />
      ) : tab === "exams" ? (
        <ExamAnalyticsPanel />
      ) : tab === "intelligence" ? (
        <IntelligencePanel isAdmin={false} />
      ) : tab === "students" ? (
        <StudentsPanel />
      ) : tab === "profile" ? (
        !data.instructor ? (
          <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            Your user account is not yet linked to an instructor record. Ask an administrator to
            register your instructor profile with your email.
          </div>
        ) : (
          <form
            onSubmit={(e) => void handleSaveSelf(e)}
            className="max-w-xl space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
          >
            <h2 className="text-base font-semibold">
              {data.instructor.full_name} ({data.instructor.instructor_code})
            </h2>
            <p className="text-xs text-slate-500">
              Licence: {data.instructor.licence_number} (Expires: {data.instructor.licence_expiry}) ·
              Categories: {data.instructor.qualified_vehicles.join(", ").toUpperCase()}
            </p>
            <div>
              <label className="mb-1 block text-xs font-medium">Phone</label>
              <input
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Specialization</label>
              <input
                type="text"
                value={specialization}
                onChange={(e) => setSpecialization(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Update Contact Info
            </button>
          </form>
        )
      ) : null}
        </Suspense>
      )}
    </AppLayout>
  );
}
