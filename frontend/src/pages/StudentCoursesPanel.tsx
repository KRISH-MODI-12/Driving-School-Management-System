import { useCallback, useEffect, useState } from "react";
import { ArrowUpCircle, Camera, CheckCircle2, RefreshCw, ShoppingBag } from "lucide-react";
import { ecosystemApi, type ManagedCourse, type StudentEnrollment } from "../api/ecosystem";
import { apiRequest } from "../api/client";
import { CameraLabPanel } from "./CameraLabPanel";

export function StudentCoursesPanel() {
  const [courses, setCourses] = useState<ManagedCourse[]>([]);
  const [enrollments, setEnrollments] = useState<StudentEnrollment[]>([]);
  const [showLab, setShowLab] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [cList, eList] = await Promise.all([
        apiRequest<ManagedCourse[]>("/courses"),
        ecosystemApi.myEnrollments(),
      ]);
      setCourses(cList);
      setEnrollments(eList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load courses.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const activeEnrollment = enrollments.find((e) => e.status === "active" && !e.is_expired);

  const handleEnroll = async (courseId: number) => {
    setError(null);
    setNotice(null);
    try {
      const enr = await ecosystemApi.enrollCourse(courseId);
      setNotice(`Enrolled in ${enr.course_name}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Enrollment failed.");
    }
  };

  const handleRenew = async (enrollmentId: number) => {
    setError(null);
    setNotice(null);
    try {
      const enr = await ecosystemApi.renewEnrollment(enrollmentId);
      setNotice(`Renewed ${enr.course_name}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Renewal failed.");
    }
  };

  const handleUpgrade = async (enrollmentId: number, targetCourseId: number) => {
    setError(null);
    setNotice(null);
    try {
      const enr = await ecosystemApi.upgradeEnrollment(enrollmentId, targetCourseId);
      setNotice(`Upgraded to ${enr.course_name}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upgrade failed.");
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {/* Enrolled Course & Integrated AI Driving Analysis Lab */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">My Enrolled Course & AI Driving Lab</h2>
            {activeEnrollment ? (
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                Active: <strong>{activeEnrollment.course_name}</strong> · Progress:{" "}
                {activeEnrollment.lessons_completed}/{activeEnrollment.total_lessons_allocated}{" "}
                lessons · Expires:{" "}
                {activeEnrollment.expires_at
                  ? new Date(activeEnrollment.expires_at).toLocaleDateString()
                  : "Flexible"}
              </p>
            ) : (
              <p className="mt-1 text-xs text-amber-600">
                No active enrollment. Enroll in a course below to unlock the AI Driving Analysis Lab.
              </p>
            )}
          </div>
          {activeEnrollment && (
            <button
              type="button"
              onClick={() => setShowLab((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Camera className="h-3.5 w-3.5" />
              {showLab ? "Hide AI Driving Lab" : "Open AI Driving Analysis Lab"}
            </button>
          )}
        </div>

        {showLab && activeEnrollment && (
          <div className="mt-5 border-t border-slate-200 pt-5 dark:border-slate-800">
            <CameraLabPanel isStudent={true} />
          </div>
        )}
      </div>

      {/* Browse & Purchase Courses */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <ShoppingBag className="h-4 w-4 text-blue-600" />
          Browse Driving Courses
        </h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {courses.map((c) => (
            <div
              key={c.id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 p-4 dark:border-slate-800"
            >
              <div>
                <div className="text-sm font-semibold">{c.name}</div>
                <div className="mt-1 text-xl font-bold text-blue-600">
                  ₹{c.base_fee_inr.toLocaleString("en-IN")}
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {c.lessons_count} lessons · {c.lesson_duration_minutes} min each
                  {c.includes_rto ? " · Includes RTO assistance" : ""}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void handleEnroll(c.id)}
                className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 dark:bg-blue-600 dark:hover:bg-blue-700"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Enroll Now
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Enrollment & Expiry History (Renew / Upgrade) */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold">Enrollment & Expiry History</h2>
        {enrollments.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500">No course enrollments yet.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <th className="py-2">Course</th>
                  <th>Status</th>
                  <th>Lessons</th>
                  <th>Fee / Paid</th>
                  <th>Expiry</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {enrollments.map((e) => {
                  const upgradeTarget = courses.find(
                    (c) => c.id !== e.course_id && c.base_fee_inr > e.fee_snapshot_inr
                  );
                  return (
                    <tr key={e.id} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 font-medium">{e.course_name}</td>
                      <td className="capitalize">{e.status}</td>
                      <td>
                        {e.lessons_completed}/{e.total_lessons_allocated}
                      </td>
                      <td>
                        ₹{e.fee_snapshot_inr.toLocaleString("en-IN")} / ₹
                        {e.amount_paid_inr.toLocaleString("en-IN")}
                      </td>
                      <td>
                        {e.expires_at ? new Date(e.expires_at).toLocaleDateString() : "—"}
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          onClick={() => void handleRenew(e.id)}
                          className="mr-2 inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-50 dark:border-slate-700"
                        >
                          <RefreshCw className="h-3 w-3" />
                          Renew
                        </button>
                        {upgradeTarget && (
                          <button
                            type="button"
                            onClick={() => void handleUpgrade(e.id, upgradeTarget.id)}
                            className="inline-flex items-center gap-1 rounded bg-blue-600 px-2 py-1 text-white hover:bg-blue-700"
                          >
                            <ArrowUpCircle className="h-3 w-3" />
                            Upgrade to {upgradeTarget.name}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
