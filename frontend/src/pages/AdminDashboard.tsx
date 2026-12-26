import { Suspense, lazy, useEffect, useState } from "react";
import { Car, Database, ShieldAlert, Users, UserPlus } from "lucide-react";
import { adminApi, dashboardApi } from "../api/client";
import { AdminOverviewCharts } from "../components/AdminOverviewCharts";
import { AppLayout } from "../components/AppLayout";
import { StatCard } from "../components/StatCard";
import { AdminDashboardData, BackupEntry, User, UserRole } from "../types/auth";

const BookingsPanel = lazy(() => import("./BookingsPanel").then((m) => ({ default: m.BookingsPanel })));
const CoursesAdminPanel = lazy(() => import("./CoursesAdminPanel").then((m) => ({ default: m.CoursesAdminPanel })));
const ExamAnalyticsPanel = lazy(() => import("./ExamAnalyticsPanel").then((m) => ({ default: m.ExamAnalyticsPanel })));
const FinancePanel = lazy(() => import("./FinancePanel").then((m) => ({ default: m.FinancePanel })));
const IntelligencePanel = lazy(() => import("./IntelligencePanel").then((m) => ({ default: m.IntelligencePanel })));
const InstructorsPanel = lazy(() => import("./InstructorsPanel").then((m) => ({ default: m.InstructorsPanel })));
const LearningAdminPanel = lazy(() => import("./LearningAdminPanel").then((m) => ({ default: m.LearningAdminPanel })));
const NotificationsAdminPanel = lazy(() => import("./NotificationsAdminPanel").then((m) => ({ default: m.NotificationsAdminPanel })));
const ProgressPanel = lazy(() => import("./ProgressPanel").then((m) => ({ default: m.ProgressPanel })));
const RTOPanel = lazy(() => import("./RTOPanel").then((m) => ({ default: m.RTOPanel })));
const StudentsPanel = lazy(() => import("./StudentsPanel").then((m) => ({ default: m.StudentsPanel })));
const VehiclesPanel = lazy(() => import("./VehiclesPanel").then((m) => ({ default: m.VehiclesPanel })));

export function AdminDashboard() {
  const [tab, setTab] = useState("overview");
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [backups, setBackups] = useState<BackupEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Create user form state
  const [newEmail, setNewEmail] = useState("");
  const [newName, setNewName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("instructor");

  async function loadAll() {
    setError(null);
    try {
      const dash = await dashboardApi.admin();
      setData(dash);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin data.");
    }
  }

  async function loadUsersAndBackups() {
    try {
      const [userList, backupList] = await Promise.all([
        adminApi.listUsers(),
        adminApi.listBackups(),
      ]);
      setUsers(userList);
      setBackups(backupList);
    } catch {
      // loaded on demand when opening users/backups tab
    }
  }

  useEffect(() => {
    void loadAll();
    void loadUsersAndBackups();
  }, []);

  async function handleCreateUser(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await adminApi.createUser({
        email: newEmail,
        full_name: newName,
        password: newPassword,
        role: newRole,
      });
      setNewEmail("");
      setNewName("");
      setNewPassword("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create user.");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleActive(user: User) {
    setError(null);
    try {
      await adminApi.updateUser(user.id, { is_active: !user.is_active });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update user.");
    }
  }

  async function handleCreateBackup() {
    setBusy(true);
    setError(null);
    try {
      await adminApi.createBackup();
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backup failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppLayout
      title="Admin Control Center"
      subtitle="DriveX Operations — Students, Enquiries, RBAC, Audit Logs & Backups"
      activeTab={tab}
      onSelectTab={setTab}
      navItems={[
        { id: "overview", label: "Overview" },
        { id: "students", label: "Students & Enquiries" },
        { id: "instructors", label: "Instructors" },
        { id: "courses-admin", label: "Courses & Announcements" },
        { id: "vehicles", label: "Fleet & Vehicles" },
        { id: "bookings", label: "Bookings & Calendar" },
        { id: "finance", label: "Finance & Invoices" },
        { id: "progress", label: "Driving Progress" },
        { id: "learning-admin", label: "Learning & Question Bank" },
        { id: "intelligence", label: "Vehicle Intelligence" },
        { id: "rto", label: "Licence & RTO" },
        { id: "exams", label: "Examination Analytics" },
        { id: "notifications", label: "Notifications & Reminders" },
        { id: "users", label: "Users & RBAC", badge: String(users.length) },
        { id: "backups", label: "Backups & Recovery", badge: String(backups.length) },
      ]}
    >
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      <div className={tab === "overview" ? "space-y-6" : "hidden"}>
        {!data ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {[1, 2, 3, 4].map((i) => (
                <div
                  key={i}
                  className="h-28 animate-pulse rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
                />
              ))}
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Registered Users"
                value={data.metrics.total_users}
                hint={`${data.metrics.active_enrollments ?? 0} active enrollments · ${data.metrics.expired_enrollments ?? 0} expired`}
                icon={<Users className="h-5 w-5" />}
              />
              <StatCard
                label="Total Revenue"
                value={`₹${(data.metrics.total_revenue_inr ?? 0).toLocaleString("en-IN")}`}
                hint={`Pending: ₹${(data.metrics.pending_payments_inr ?? 0).toLocaleString("en-IN")}`}
                icon={<UserPlus className="h-5 w-5" />}
              />
              <StatCard
                label="Active Courses"
                value={data.metrics.active_courses ?? data.courses.length}
                hint={`Inactive: ${data.metrics.inactive_courses ?? 0} · ${data.metrics.registered_instructors} instructors`}
                icon={<Car className="h-5 w-5" />}
              />
              <StatCard
                label="Recent Audit Events"
                value={data.recent_audit_events.length}
                hint="Live security trail"
                icon={<ShieldAlert className="h-5 w-5" />}
              />
            </div>
          )}

          <AdminOverviewCharts />

          {data && (
            <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">Standard Course Catalog</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="py-2">Course</th>
                      <th className="py-2">Fee</th>
                      <th className="py-2">Lessons</th>
                      <th className="py-2">Duration</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {data.courses.map((c) => (
                      <tr key={c.code}>
                        <td className="py-2.5 font-medium">{c.name}</td>
                        <td className="py-2.5">₹{c.fee_inr.toLocaleString("en-IN")}</td>
                        <td className="py-2.5">{c.lessons}</td>
                        <td className="py-2.5">{c.duration_minutes} min</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-sm font-semibold">Recent Security Audit Trail</h2>
              {data.recent_audit_events.length === 0 ? (
                <p className="text-sm text-slate-500">No audit events recorded yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
                  {data.recent_audit_events.map((ev) => (
                    <li key={ev.id} className="flex items-center justify-between py-2">
                      <span className="font-mono text-xs text-slate-700 dark:text-slate-300">
                        {ev.action}
                      </span>
                      <span className="text-xs text-slate-500">
                        {new Date(ev.created_at).toLocaleString()}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
          )}
      </div>

      {tab !== "overview" && (
        <Suspense
          fallback={
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              Loading module...
            </div>
          }
        >
          {tab === "students" ? (
        <StudentsPanel />
      ) : tab === "instructors" ? (
        <InstructorsPanel />
      ) : tab === "courses-admin" ? (
        <CoursesAdminPanel />
      ) : tab === "vehicles" ? (
        <VehiclesPanel />
      ) : tab === "bookings" ? (
        <BookingsPanel />
      ) : tab === "finance" ? (
        <FinancePanel />
      ) : tab === "progress" ? (
        <ProgressPanel />
      ) : tab === "learning-admin" ? (
        <LearningAdminPanel isAdmin={true} />
      ) : tab === "intelligence" ? (
        <IntelligencePanel isAdmin />
      ) : tab === "rto" ? (
        <RTOPanel />
      ) : tab === "exams" ? (
        <ExamAnalyticsPanel />
      ) : tab === "notifications" ? (
        <NotificationsAdminPanel />
      ) : tab === "users" ? (
        <div className="space-y-6">
          <form
            onSubmit={(e) => void handleCreateUser(e)}
            className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-5"
          >
            <input
              type="text"
              required
              placeholder="Full name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="email"
              required
              placeholder="Email"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (8+ chars)"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <select
              value={newRole}
              onChange={(e) => setNewRole(e.target.value as UserRole)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="student">Student</option>
              <option value="instructor">Instructor</option>
              <option value="admin">Admin</option>
            </select>
            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              Add User
            </button>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 font-medium">{u.full_name}</td>
                    <td className="px-4 py-3 text-slate-500">{u.email}</td>
                    <td className="px-4 py-3 capitalize">{u.role}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          u.is_active
                            ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                            : "bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                        }`}
                      >
                        {u.is_active ? "Active" : "Disabled"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => void handleToggleActive(u)}
                        className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        {u.is_active ? "Disable" : "Enable"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold">SQLite Database Backups</h2>
              <p className="text-xs text-slate-500">
                Online WAL-safe snapshots with automatic retention pruning.
              </p>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleCreateBackup()}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              <Database className="h-4 w-4" />
              Create Backup Now
            </button>
          </div>

          {backups.length === 0 ? (
            <p className="text-sm text-slate-500">No backups created yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
              {backups.map((b) => (
                <li key={b.filename} className="flex items-center justify-between py-2.5">
                  <span className="font-mono text-xs">{b.filename}</span>
                  <span className="text-xs text-slate-500">
                    {(b.size_bytes / 1024).toFixed(1)} KB
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
        </Suspense>
      )}
    </AppLayout>
  );
}
