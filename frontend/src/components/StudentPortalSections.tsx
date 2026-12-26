import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Award,
  Bell,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  Clock,
  FileBadge2,
  GraduationCap,
  QrCode,
  TrendingUp,
  UserCheck,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { studentsApi } from "../api/students";
import { GSTInvoiceModal } from "./GSTInvoiceModal";
import { StatCard } from "./StatCard";
import type { StudentDashboardData, StudentPortalFullData } from "../types/auth";
import type { StudentDocument } from "../types/student";

export function StudentOverviewSection({
  portal,
  legacy,
}: {
  portal: StudentPortalFullData | null;
  legacy: StudentDashboardData;
}) {
  const cards = portal?.summary_cards;
  const course = portal?.course_info;
  const trend = portal?.learning_analytics?.weekly_progress_trend ?? legacy.learning_progress_trend ?? [];
  const skills = portal?.skill_assessments ?? [];
  const att = portal?.attendance;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Enrolled Course"
          value={cards?.enrolled_course ?? legacy.metrics.enrolled_course}
          icon={<GraduationCap className="h-5 w-5" />}
        />
        <StatCard
          label="Overall Progress"
          value={`${cards?.overall_learning_progress_percent ?? 0}%`}
          icon={<TrendingUp className="h-5 w-5" />}
        />
        <StatCard
          label="Completed / Remaining"
          value={
            cards
              ? `${cards.completed_lessons} / ${cards.remaining_lessons}`
              : `${legacy.metrics.lessons_completed}`
          }
          hint="Lessons completed vs remaining"
          icon={<BookOpen className="h-5 w-5" />}
        />
        <StatCard
          label="Practical Driving Hours"
          value={`${cards?.total_practical_hours ?? legacy.metrics.practical_driving_hours ?? 0} hrs`}
          icon={<Clock className="h-5 w-5" />}
        />
        <StatCard
          label="Attendance"
          value={`${cards?.attendance_percent ?? 100}%`}
          hint={att ? `${att.present_days} present · ${att.absent_days} missed` : undefined}
          icon={<CheckCircle2 className="h-5 w-5" />}
        />
        <StatCard
          label="Upcoming Lesson"
          value={
            cards?.upcoming_lesson
              ? new Date(cards.upcoming_lesson.start_time).toLocaleDateString()
              : "None Scheduled"
          }
          hint={
            cards?.upcoming_lesson
              ? `${cards.upcoming_lesson.course_name} · ${cards.upcoming_lesson.instructor_name}`
              : undefined
          }
          icon={<CalendarClock className="h-5 w-5" />}
        />
        <StatCard
          label="Licence Status"
          value={cards?.licence_status ?? legacy.metrics.rto_status}
          icon={<FileBadge2 className="h-5 w-5" />}
        />
        <StatCard
          label="Assigned Instructor"
          value={course?.assigned_instructor?.name ?? legacy.assigned_instructor?.name ?? "Unassigned"}
          hint={course?.assigned_vehicle?.registration_number ?? undefined}
          icon={<UserCheck className="h-5 w-5" />}
        />
      </div>

      {portal?.profile && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-brand-500/30 bg-brand-50/40 p-4 dark:bg-slate-900">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold">
                {portal.profile.full_name} ({portal.profile.student_code})
              </h2>
              {portal.profile.is_demo && (
                <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                  DEMO
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500">
              QR Student ID pass, uploaded documents, and complete enrollment profile.
            </p>
          </div>
          <Link
            to={`/students/${portal.profile.id}`}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <QrCode className="h-4 w-4" />
            Open QR &amp; Full Profile
          </Link>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-1 text-sm font-semibold">Learning Progress Graph</h2>
          <p className="mb-3 text-xs text-slate-500">
            Skill mastery progression from instructor assessments (0–100%)
          </p>
          {trend.length === 0 ? (
            <div className="flex h-[220px] items-center justify-center rounded-lg border border-dashed border-slate-200 text-xs text-slate-500 dark:border-slate-800">
              No skill assessment history recorded yet.
            </div>
          ) : (
            <div className="h-[220px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trend} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v) => [`${v}%`, "Skill Score"]} />
                  <Line type="monotone" dataKey="score_percent" stroke="#2563eb" strokeWidth={2.5} dot={{ r: 3.5, fill: "#2563eb" }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-1 text-sm font-semibold">Recent Skill Assessments &amp; Attendance</h2>
          <p className="mb-3 text-xs text-slate-500">
            Latest instructor evaluations and lesson attendance
          </p>
          <div className="space-y-4">
            {skills.length === 0 ? (
              <p className="text-xs text-slate-500">No skill assessments recorded yet.</p>
            ) : (
              <div className="grid gap-2 sm:grid-cols-2">
                {skills.slice(0, 6).map((sk) => (
                  <div
                    key={sk.skill_name}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-1.5 text-xs dark:border-slate-800"
                  >
                    <span className="truncate pr-2">{sk.skill_name}</span>
                    <span className="shrink-0 font-semibold capitalize text-brand-600">
                      {sk.current_rating.replace("_", " ")}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {att && att.previous_history.length > 0 && (
              <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                {att.previous_history.slice(0, 4).map((h) => (
                  <li key={h.booking_code} className="flex items-center justify-between py-1.5">
                    <span>
                      {h.course_name} · {new Date(h.date).toLocaleDateString()} ({h.duration_minutes}m)
                    </span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {h.status.replace("_", " ")}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export function StudentProfileSection({
  portal,
  onUpdated,
}: {
  portal: StudentPortalFullData;
  onUpdated: () => Promise<void>;
}) {
  const p = portal.profile;
  const c = portal.course_info;
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [docs, setDocs] = useState<StudentDocument[]>([]);
  const [docType, setDocType] = useState("id_proof");
  const [docExpiry, setDocExpiry] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [uploadingDoc, setUploadingDoc] = useState(false);

  useEffect(() => {
    if (p?.id) {
      studentsApi.listMyDocuments().then(setDocs).catch(() => {});
    }
  }, [p?.id]);

  async function handleDocUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!p || !docFile) return;
    setUploadingDoc(true);
    setErr(null);
    setMsg(null);
    try {
      await studentsApi.uploadDocument(p.id, {
        doc_type: docType,
        file: docFile,
        expiry_date: docExpiry || undefined,
      });
      setDocFile(null);
      setDocExpiry("");
      setMsg("Document uploaded for Admin verification.");
      setDocs(await studentsApi.listMyDocuments());
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Document upload failed.");
    } finally {
      setUploadingDoc(false);
    }
  }
  const [form, setForm] = useState({
    phone: p?.phone ?? "",
    date_of_birth: p?.date_of_birth ?? "",
    address: p?.address ?? "",
    emergency_contact_name: p?.emergency_contact_name ?? "",
    emergency_contact_phone: p?.emergency_contact_phone ?? "",
    emergency_contact_relation: p?.emergency_contact_relation ?? "",
  });

  if (!p) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
        No student profile is linked to this account yet.
      </div>
    );
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setErr(null);
    setMsg(null);
    try {
      await studentsApi.updateMe({
        phone: form.phone || undefined,
        date_of_birth: form.date_of_birth || undefined,
        address: form.address || undefined,
        emergency_contact_name: form.emergency_contact_name || undefined,
        emergency_contact_phone: form.emergency_contact_phone || undefined,
        emergency_contact_relation: form.emergency_contact_relation || undefined,
      });
      setEditing(false);
      setMsg("Profile updated successfully.");
      await onUpdated();
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Failed to update profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      {msg && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-700">{msg}</div>}
      {err && <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">{err}</div>}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-600 text-base font-bold text-white">
                {p.full_name.slice(0, 2).toUpperCase()}
              </div>
              <div>
                <h2 className="text-sm font-semibold">{p.full_name}</h2>
                <p className="font-mono text-xs text-brand-600">
                  {p.student_code} {p.is_demo && "· DEMO"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setEditing((v) => !v)}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700"
            >
              {editing ? "Cancel" : "Edit Contact Info"}
            </button>
          </div>

          {!editing ? (
            <dl className="grid gap-3 text-xs sm:grid-cols-2">
              <div><dt className="text-slate-500">Email</dt><dd className="font-medium">{p.email}</dd></div>
              <div><dt className="text-slate-500">Phone</dt><dd className="font-medium">{p.phone}</dd></div>
              <div><dt className="text-slate-500">Date of Birth</dt><dd className="font-medium">{p.date_of_birth ?? "—"}</dd></div>
              <div><dt className="text-slate-500">Account Status</dt><dd className="font-medium capitalize">{p.status}</dd></div>
              <div><dt className="text-slate-500">Enrollment Date</dt><dd className="font-medium">{p.enrollment_date}</dd></div>
              <div><dt className="text-slate-500">Emergency Contact</dt><dd className="font-medium">{p.emergency_contact_name} ({p.emergency_contact_phone})</dd></div>
              <div className="sm:col-span-2"><dt className="text-slate-500">Address</dt><dd className="font-medium">{p.address ?? "—"}</dd></div>
            </dl>
          ) : (
            <form onSubmit={(e) => void handleSave(e)} className="grid gap-3 text-xs sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-slate-500">Phone</label>
                <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div>
                <label className="mb-1 block text-slate-500">Date of Birth</label>
                <input type="date" value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-slate-500">Address</label>
                <input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div>
                <label className="mb-1 block text-slate-500">Emergency Contact Name</label>
                <input value={form.emergency_contact_name} onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div>
                <label className="mb-1 block text-slate-500">Emergency Contact Phone</label>
                <input value={form.emergency_contact_phone} onChange={(e) => setForm({ ...form, emergency_contact_phone: e.target.value })} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
              </div>
              <div className="sm:col-span-2 flex justify-end">
                <button type="submit" disabled={saving} className="rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
                  {saving ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-4 text-sm font-semibold">Course &amp; Training Assignment</h2>
          {!c ? (
            <p className="text-xs text-slate-500">No active course enrollment yet.</p>
          ) : (
            <dl className="grid gap-3 text-xs sm:grid-cols-2">
              <div><dt className="text-slate-500">Enrolled Course</dt><dd className="font-semibold text-brand-600">{c.enrolled_course}</dd></div>
              <div><dt className="text-slate-500">Course Duration</dt><dd className="font-medium">{c.course_duration_days ?? "—"} days ({c.lessons_allocated} lessons)</dd></div>
              <div><dt className="text-slate-500">Course Fee</dt><dd className="font-medium">₹{c.course_fee_inr.toLocaleString("en-IN")}</dd></div>
              <div><dt className="text-slate-500">Payment Status</dt><dd className="font-medium">{c.payment_status}</dd></div>
              <div><dt className="text-slate-500">Assigned Instructor</dt><dd className="font-medium">{c.assigned_instructor ? `${c.assigned_instructor.name} (${c.assigned_instructor.code})` : "Unassigned"}</dd></div>
              <div><dt className="text-slate-500">Assigned Vehicle</dt><dd className="font-medium">{c.assigned_vehicle ? `${c.assigned_vehicle.brand} ${c.assigned_vehicle.model} (${c.assigned_vehicle.registration_number})` : "Pending"}</dd></div>
              <div><dt className="text-slate-500">Start Date</dt><dd className="font-medium">{c.start_date ?? "—"}</dd></div>
              <div><dt className="text-slate-500">Expected Completion</dt><dd className="font-medium">{c.expected_completion_date ?? "—"}</dd></div>
            </dl>
          )}
        </div>
      </div>

      {/* My Documents Upload & Verification Status */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-1 text-sm font-semibold">My Documents (ID, Address, LL &amp; DL)</h2>
        <p className="mb-4 text-xs text-slate-500">
          Upload PDF, JPEG, PNG, or WEBP (max 5 MB). Rejected documents can be re-uploaded.
        </p>
        <form onSubmit={(e) => void handleDocUpload(e)} className="mb-4 flex flex-wrap items-end gap-3 text-xs">
          <div>
            <label className="mb-1 block text-slate-500">Document Type</label>
            <select value={docType} onChange={(e) => setDocType(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-950">
              <option value="id_proof">ID Proof</option>
              <option value="address_proof">Address Proof</option>
              <option value="learner_licence">Learner&apos;s Licence</option>
              <option value="driving_licence">Driving Licence</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-slate-500">Expiry Date (optional)</label>
            <input type="date" value={docExpiry} onChange={(e) => setDocExpiry(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-950" />
          </div>
          <div className="flex-1 min-w-[200px]">
            <label className="mb-1 block text-slate-500">File</label>
            <input type="file" required accept=".pdf,image/jpeg,image/png,image/webp" onChange={(e) => setDocFile(e.target.files?.[0] ?? null)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 dark:border-slate-700" />
          </div>
          <button type="submit" disabled={uploadingDoc || !docFile} className="rounded-lg bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700 disabled:opacity-50">
            {uploadingDoc ? "Uploading..." : "Upload Document"}
          </button>
        </form>

        {docs.length === 0 ? (
          <p className="text-xs text-slate-500">No documents uploaded yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="py-2">Type</th>
                <th className="py-2">Filename</th>
                <th className="py-2">Expiry</th>
                <th className="py-2">Status</th>
                <th className="py-2">Remarks</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {docs.map((d) => (
                <tr key={d.id}>
                  <td className="py-2 font-medium capitalize">{d.doc_type.replace("_", " ")}</td>
                  <td className="py-2">{d.original_filename}</td>
                  <td className="py-2">{d.expiry_date ?? "—"}</td>
                  <td className="py-2">
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${
                      d.status === "verified" ? "bg-emerald-100 text-emerald-700" : d.status === "rejected" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-800"
                    }`}>
                      {d.status === "verified" ? "Approved" : d.status}
                    </span>
                  </td>
                  <td className="py-2 text-slate-500">{d.rejection_reason ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export function StudentLearningProgressSection({ portal }: { portal: StudentPortalFullData }) {
  const la = portal.learning_analytics;
  if (!la) {
    return <p className="text-sm text-slate-500">No learning analytics available yet.</p>;
  }

  const bars = [
    { label: "Overall Course Completion", pct: la.overall_completion_percent, color: "bg-brand-600" },
    { label: "Practical Driving Progress", pct: la.practical_progress_percent, color: "bg-sky-500" },
    { label: "Skill Assessment Performance", pct: la.skill_assessment_avg_percent, color: "bg-emerald-500" },
    { label: "Theory Learning Progress", pct: la.theory_progress_percent, color: "bg-amber-500" },
  ];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-2">
        {bars.map((b) => (
          <div key={b.label} className="space-y-1.5">
            <div className="flex justify-between text-xs font-medium">
              <span>{b.label}</span>
              <span>{b.pct}%</span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
              <div className={`h-full rounded-full ${b.color}`} style={{ width: `${Math.min(100, b.pct)}%` }} />
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-1 text-sm font-semibold">Progress Trend</h3>
          <p className="mb-3 text-xs text-slate-500">Assessment score progression over time</p>
          {la.weekly_progress_trend.length === 0 ? (
            <p className="text-xs text-slate-500">No trend data recorded yet.</p>
          ) : (
            <div className="h-[240px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={la.weekly_progress_trend} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                  <Tooltip formatter={(v) => [`${v}%`, "Score"]} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Line type="monotone" dataKey="score_percent" name="Mastery (%)" stroke="#2563eb" strokeWidth={2.5} dot={{ r: 3.5 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-1 text-sm font-semibold">Completed vs Remaining Lessons</h3>
          <p className="mb-3 text-xs text-slate-500">Lesson allocation breakdown</p>
          <div className="h-[240px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={la.lesson_comparison} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip />
                <Bar dataKey="count" name="Lessons" radius={[6, 6, 0, 0]} maxBarSize={56}>
                  {la.lesson_comparison.map((entry) => (
                    <Cell key={entry.label} fill={entry.label === "Completed" ? "#10b981" : "#94a3b8"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}

export function StudentPracticalRecordsSection({ portal }: { portal: StudentPortalFullData }) {
  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold">Weekly Practical Driving Hours</h3>
            <p className="text-xs text-slate-500">
              Total recorded: {portal.summary_cards?.total_practical_hours ?? 0} hrs
            </p>
          </div>
        </div>
        {portal.weekly_practical_hours.length === 0 ? (
          <p className="text-xs text-slate-500">No completed practical driving hours yet.</p>
        ) : (
          <div className="h-[220px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={portal.weekly_practical_hours} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip formatter={(v) => [`${v} hrs`, "Practical Hours"]} />
                <Bar dataKey="hours" name="Hours" fill="#0ea5e9" radius={[6, 6, 0, 0]} maxBarSize={42} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Instructor</th>
              <th className="px-4 py-3">Vehicle</th>
              <th className="px-4 py-3">Duration</th>
              <th className="px-4 py-3">Skills</th>
              <th className="px-4 py-3">Remarks</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {portal.practical_records.length === 0 ? (
              <tr><td colSpan={7} className="px-4 py-6 text-center text-slate-500">No practical lessons recorded yet.</td></tr>
            ) : (
              portal.practical_records.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-2.5">{new Date(r.lesson_date).toLocaleString()}</td>
                  <td className="px-4 py-2.5 font-medium">{r.instructor_name}</td>
                  <td className="px-4 py-2.5">{r.vehicle_used}</td>
                  <td className="px-4 py-2.5">{r.duration_minutes} min</td>
                  <td className="px-4 py-2.5">{r.skills_practised}</td>
                  <td className="px-4 py-2.5 text-slate-500">{r.remarks}</td>
                  <td className="px-4 py-2.5 capitalize">{r.status.replace("_", " ")}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function StudentSkillsSection({ portal }: { portal: StudentPortalFullData }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="border-b border-slate-200 px-5 py-4 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <Award className="h-4 w-4 text-brand-600" />
          <h3 className="text-sm font-semibold">Skill Assessment &amp; Performance</h3>
        </div>
        <p className="mt-0.5 text-xs text-slate-500">
          Instructor-recorded driving skill evaluations and improvement guidance
        </p>
      </div>
      <table className="w-full text-left text-xs">
        <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
          <tr>
            <th className="px-4 py-3">Skill</th>
            <th className="px-4 py-3">Current Score</th>
            <th className="px-4 py-3">Previous vs Current</th>
            <th className="px-4 py-3">Assessed Date</th>
            <th className="px-4 py-3">Instructor Feedback</th>
            <th className="px-4 py-3">Suggestion</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {portal.skill_assessments.length === 0 ? (
            <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No skill assessments recorded yet.</td></tr>
          ) : (
            portal.skill_assessments.map((sk) => (
              <tr key={sk.skill_name}>
                <td className="px-4 py-2.5 font-medium">{sk.skill_name}</td>
                <td className="px-4 py-2.5 font-semibold text-brand-600">
                  {sk.current_score_percent}% ({sk.current_rating.replace("_", " ")})
                </td>
                <td className="px-4 py-2.5">
                  {sk.previous_rating
                    ? `${sk.previous_rating.replace("_", " ")} → ${sk.current_rating.replace("_", " ")}`
                    : "Initial assessment"}
                </td>
                <td className="px-4 py-2.5">{new Date(sk.assessed_at).toLocaleDateString()}</td>
                <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{sk.feedback}</td>
                <td className="px-4 py-2.5 text-slate-500">{sk.recommendation}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

export function StudentAttendanceSection({ portal }: { portal: StudentPortalFullData }) {
  const att = portal.attendance;
  if (!att) return null;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatCard label="Attendance %" value={`${att.attendance_percent}%`} />
        <StatCard label="Present Lessons" value={att.present_days} />
        <StatCard label="Absent / Missed" value={att.absent_days} />
        <StatCard label="Late Arrivals" value={att.late_arrivals} />
        <StatCard label="Rescheduled" value={att.rescheduled_count} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Upcoming Lesson Schedule</h3>
          {att.upcoming_schedule.length === 0 ? (
            <p className="text-xs text-slate-500">No upcoming lessons scheduled.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
              {att.upcoming_schedule.map((u) => (
                <li key={u.booking_code} className="flex items-center justify-between py-2">
                  <div>
                    <div className="font-medium">{u.course_name} · {u.instructor_name}</div>
                    <div className="text-slate-500">{new Date(u.date).toLocaleString()} · {u.vehicle_reg}</div>
                  </div>
                  <span className="rounded-full bg-brand-50 px-2 py-0.5 font-medium capitalize text-brand-700">
                    {u.status.replace("_", " ")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Previous Attendance History</h3>
          {att.previous_history.length === 0 ? (
            <p className="text-xs text-slate-500">No previous lesson attendance history.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
              {att.previous_history.map((h) => (
                <li key={h.booking_code} className="flex items-center justify-between py-2">
                  <span>{h.course_name} · {new Date(h.date).toLocaleDateString()} ({h.duration_minutes}m)</span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {h.status.replace("_", " ")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

export function StudentLicenceSection({ portal }: { portal: StudentPortalFullData }) {
  const lic = portal.licence_progress;
  if (!lic) return null;
  return (
    <div className="space-y-6">
      {lic.is_demo && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
          <strong>INTERNAL DEMO RECORD:</strong> Licence applications and RTO test entries shown below are simulated demonstration records, not official government RTO submissions.
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Learner&apos;s Licence (LL)</h3>
          {!lic.learner_licence ? (
            <p className="text-xs text-slate-500">No Learner&apos;s Licence application on file.</p>
          ) : (
            <dl className="grid gap-2 text-xs sm:grid-cols-2">
              <div><dt className="text-slate-500">Application Ref</dt><dd className="font-mono font-semibold">{lic.learner_licence.application_ref}</dd></div>
              <div><dt className="text-slate-500">Status</dt><dd className="font-semibold capitalize text-brand-600">{lic.learner_licence.status.replace("_", " ")}</dd></div>
              <div><dt className="text-slate-500">RTO Office</dt><dd>{lic.learner_licence.rto_office ?? "—"}</dd></div>
              <div><dt className="text-slate-500">Vehicle Category</dt><dd className="uppercase">{lic.learner_licence.vehicle_categories.join(", ")}</dd></div>
              <div><dt className="text-slate-500">LL Number</dt><dd className="font-mono">{lic.learner_licence.ll_number ?? "Pending"}</dd></div>
              <div><dt className="text-slate-500">Submission Date</dt><dd>{lic.learner_licence.submission_date ?? "—"}</dd></div>
              <div><dt className="text-slate-500">Issue / Expiry</dt><dd>{lic.learner_licence.issue_date ?? "—"} / {lic.learner_licence.expiry_date ?? "—"}</dd></div>
            </dl>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Permanent Driving Licence (DL)</h3>
          {!lic.driving_licence ? (
            <p className="text-xs text-slate-500">No Driving Licence application started yet.</p>
          ) : (
            <dl className="grid gap-2 text-xs sm:grid-cols-2">
              <div><dt className="text-slate-500">Application Ref</dt><dd className="font-mono font-semibold">{lic.driving_licence.application_ref}</dd></div>
              <div><dt className="text-slate-500">Status</dt><dd className="font-semibold capitalize text-brand-600">{lic.driving_licence.status.replace("_", " ")}</dd></div>
              <div><dt className="text-slate-500">DL Number</dt><dd className="font-mono">{lic.driving_licence.dl_number ?? "Pending"}</dd></div>
              <div><dt className="text-slate-500">Submission Date</dt><dd>{lic.driving_licence.submission_date ?? "—"}</dd></div>
              <div><dt className="text-slate-500">Issue / Expiry</dt><dd>{lic.driving_licence.issue_date ?? "—"} / {lic.driving_licence.expiry_date ?? "—"}</dd></div>
            </dl>
          )}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="mb-3 text-sm font-semibold">RTO Driving Test &amp; Retest Schedule</h3>
        {lic.rto_tests.length === 0 ? (
          <p className="text-xs text-slate-500">No RTO driving tests scheduled yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 uppercase text-slate-500">
              <tr>
                <th className="py-2">Booking Ref</th>
                <th className="py-2">Test Date</th>
                <th className="py-2">RTO Office</th>
                <th className="py-2">Attempt</th>
                <th className="py-2">Outcome</th>
                <th className="py-2">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {lic.rto_tests.map((t) => (
                <tr key={t.booking_ref}>
                  <td className="py-2 font-mono font-semibold">{t.booking_ref}</td>
                  <td className="py-2">{t.test_date}</td>
                  <td className="py-2">{t.rto_office ?? "—"}</td>
                  <td className="py-2">#{t.attempt_number}</td>
                  <td className="py-2 capitalize font-semibold">{t.outcome}</td>
                  <td className="py-2 text-slate-500">{t.notes ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export function StudentPaymentsSection({ portal }: { portal: StudentPortalFullData }) {
  const [gstInvoiceId, setGstInvoiceId] = useState<number | null>(null);
  const pay = portal.payments_summary;
  if (!pay) return null;
  return (
    <div className="space-y-6">
      {gstInvoiceId !== null && (
        <GSTInvoiceModal invoiceId={gstInvoiceId} onClose={() => setGstInvoiceId(null)} />
      )}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Total Course Fee" value={`₹${pay.total_fee_inr.toLocaleString("en-IN")}`} />
        <StatCard label="Amount Paid" value={`₹${pay.amount_paid_inr.toLocaleString("en-IN")}`} />
        <StatCard label="Remaining Balance" value={`₹${pay.remaining_balance_inr.toLocaleString("en-IN")}`} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">My Invoices</h3>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 uppercase text-slate-500">
              <tr>
                <th className="py-2">Invoice #</th>
                <th className="py-2">Date</th>
                <th className="py-2">Total</th>
                <th className="py-2">Balance</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pay.invoices.length === 0 ? (
                <tr><td colSpan={5} className="py-4 text-center text-slate-500">No invoices issued yet.</td></tr>
              ) : (
                pay.invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="py-2 font-mono font-semibold text-brand-600">{inv.invoice_number}</td>
                    <td className="py-2">{inv.invoice_date}</td>
                    <td className="py-2">₹{inv.total_amount.toLocaleString("en-IN")}</td>
                    <td className="py-2">₹{inv.balance_due.toLocaleString("en-IN")}</td>
                    <td className="py-2 capitalize">
                      {inv.status.replace("_", " ")}
                      <button
                        type="button"
                        onClick={() => setGstInvoiceId(inv.id)}
                        className="ml-2 rounded border border-slate-300 px-1.5 py-0.5 text-[10px] hover:bg-slate-50"
                      >
                        GST / Print
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-3 text-sm font-semibold">Payment History</h3>
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 uppercase text-slate-500">
              <tr>
                <th className="py-2">Receipt #</th>
                <th className="py-2">Date</th>
                <th className="py-2">Method</th>
                <th className="py-2">Amount</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pay.payments.length === 0 ? (
                <tr><td colSpan={5} className="py-4 text-center text-slate-500">No payments recorded yet.</td></tr>
              ) : (
                pay.payments.map((pm) => (
                  <tr key={pm.id}>
                    <td className="py-2 font-mono font-semibold">{pm.receipt_number}</td>
                    <td className="py-2">{pm.payment_date}</td>
                    <td className="py-2 uppercase">{pm.payment_method}</td>
                    <td className="py-2 text-emerald-600 font-semibold">₹{pm.amount.toLocaleString("en-IN")}</td>
                    <td className="py-2 capitalize">{pm.status}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function StudentNotificationsSection({ portal }: { portal: StudentPortalFullData }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-4 flex items-center gap-2">
        <Bell className="h-4 w-4 text-brand-600" />
        <h3 className="text-sm font-semibold">Notifications &amp; Course Announcements</h3>
      </div>
      {portal.notifications.length === 0 ? (
        <p className="text-xs text-slate-500">No new notifications or announcements.</p>
      ) : (
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {portal.notifications.map((n) => (
            <li key={n.id} className="py-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold">{n.title}</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  {n.kind}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{n.message}</p>
              <p className="mt-1 text-[11px] text-slate-400">
                {new Date(n.created_at).toLocaleString()}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
