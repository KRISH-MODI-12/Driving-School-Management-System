import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { dashboardApi } from "../api/client";
import { drivingAnalysisApi } from "../api/drivingAnalysis";
import { AppLayout } from "../components/AppLayout";
import {
  StudentAttendanceSection,
  StudentLearningProgressSection,
  StudentLicenceSection,
  StudentNotificationsSection,
  StudentOverviewSection,
  StudentPaymentsSection,
  StudentPracticalRecordsSection,
  StudentProfileSection,
  StudentSkillsSection,
} from "../components/StudentPortalSections";
import type { StudentDashboardData, StudentPortalFullData } from "../types/auth";
import type { AnalysisResult } from "../types/drivingAnalysis";

const AIPerformancePanel = lazy(() => import("./AIPerformancePanel").then((m) => ({ default: m.AIPerformancePanel })));
const StudentDrivingAnalysisView = lazy(() => import("../components/StudentDrivingAnalysisView").then((m) => ({ default: m.StudentDrivingAnalysisView })));
const BookingsPanel = lazy(() => import("./BookingsPanel").then((m) => ({ default: m.BookingsPanel })));
const LearningPanel = lazy(() => import("./LearningPanel").then((m) => ({ default: m.LearningPanel })));
const StudentCoursesPanel = lazy(() => import("./StudentCoursesPanel").then((m) => ({ default: m.StudentCoursesPanel })));
const VirtualCoachPanel = lazy(() => import("./VirtualCoachPanel").then((m) => ({ default: m.VirtualCoachPanel })));

export function StudentDashboard() {
  const [tab, setTab] = useState("overview");
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [portal, setPortal] = useState<StudentPortalFullData | null>(null);
  const [cvResults, setCvResults] = useState<AnalysisResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [dash, full] = await Promise.all([
        dashboardApi.student(),
        dashboardApi.studentPortal(),
      ]);
      setData(dash);
      setPortal(full);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (tab === "cv" && data?.student_id && cvResults.length === 0) {
      drivingAnalysisApi
        .myResults()
        .then(setCvResults)
        .catch(() => {
          // CV results optional
        });
    }
  }, [tab, data?.student_id, cvResults.length]);

  return (
    <AppLayout
      title="Student Learning Portal"
      subtitle="Complete learning journey, practical records, assessments & licence progress"
      activeTab={tab}
      onSelectTab={setTab}
      navItems={[
        { id: "overview", label: "Overview" },
        { id: "profile", label: "My Profile" },
        { id: "courses", label: "My Course & AI Lab" },
        { id: "learning-progress", label: "Learning Progress" },
        { id: "lessons", label: "Driving Lessons" },
        { id: "skills", label: "Skill Assessments" },
        { id: "attendance", label: "Attendance" },
        { id: "rto", label: "Licence Management" },
        { id: "finance", label: "Payments & Invoices" },
        {
          id: "notifications",
          label: "Notifications",
          badge: portal?.notifications.length ? String(portal.notifications.length) : undefined,
        },
        { id: "ai-analytics", label: "AI Performance" },
        { id: "virtual", label: "Virtual Coach (3D)" },
        { id: "learning", label: "AI Learning & Tests" },
        { id: "cv", label: "Driving Analysis" },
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
      ) : (
        <Suspense
          fallback={
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              Loading module...
            </div>
          }
        >
          {tab === "profile" && portal ? (
        <StudentProfileSection portal={portal} onUpdated={loadAll} />
      ) : tab === "courses" ? (
        <StudentCoursesPanel />
      ) : tab === "learning-progress" && portal ? (
        <StudentLearningProgressSection portal={portal} />
      ) : tab === "lessons" ? (
        <div className="space-y-6">
          {portal && <StudentPracticalRecordsSection portal={portal} />}
          <BookingsPanel />
        </div>
      ) : tab === "skills" && portal ? (
        <StudentSkillsSection portal={portal} />
      ) : tab === "attendance" && portal ? (
        <StudentAttendanceSection portal={portal} />
      ) : tab === "rto" && portal ? (
        <StudentLicenceSection portal={portal} />
      ) : tab === "finance" && portal ? (
        <StudentPaymentsSection portal={portal} />
      ) : tab === "notifications" && portal ? (
        <StudentNotificationsSection portal={portal} />
      ) : tab === "ai-analytics" ? (
        <AIPerformancePanel />
      ) : tab === "virtual" ? (
        <VirtualCoachPanel />
      ) : tab === "learning" ? (
        <LearningPanel />
      ) : tab === "cv" ? (
        <StudentDrivingAnalysisView results={cvResults} />
      ) : (
        <StudentOverviewSection portal={portal} legacy={data} />
      )}
        </Suspense>
      )}
    </AppLayout>
  );
}
