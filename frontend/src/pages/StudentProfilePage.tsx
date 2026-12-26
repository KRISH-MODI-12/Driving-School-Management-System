import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Download,
  FileUp,
  QrCode,
  ShieldCheck,
  Wallet,
  XCircle,
} from "lucide-react";
import { coursesApi, studentsApi } from "../api/students";
import { useAuth } from "../auth/AuthContext";
import { AppLayout } from "../components/AppLayout";
import { StatCard } from "../components/StatCard";
import type { Course, StudentProfile, StudentStatus } from "../types/student";

export function StudentProfilePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const studentId = Number(id);

  const [tab, setTab] = useState("profile");
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [courses, setCourses] = useState<Course[]>([]);
  const [qrSvg, setQrSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  const [editForm, setEditForm] = useState({
    full_name: "",
    phone: "",
    address: "",
    emergency_contact_name: "",
    emergency_contact_phone: "",
    status: "active" as StudentStatus,
  });

  // Enroll form
  const [enrollCourseId, setEnrollCourseId] = useState("");
  const [extraLessons, setExtraLessons] = useState(0);

  // Document upload form
  const [docType, setDocType] = useState("learner_licence");
  const [expiryDate, setExpiryDate] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);

  async function loadProfile() {
    setError(null);
    try {
      const [prof, courseList, svg] = await Promise.all([
        studentsApi.getProfile(studentId),
        coursesApi.list(),
        studentsApi.fetchQrSvg(studentId),
      ]);
      setProfile(prof);
      setCourses(courseList);
      setQrSvg(svg);
      setEditForm({
        full_name: prof.student.full_name,
        phone: prof.student.phone,
        address: prof.student.address || "",
        emergency_contact_name: prof.student.emergency_contact_name,
        emergency_contact_phone: prof.student.emergency_contact_phone,
        status: prof.student.status,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load student profile.");
    }
  }

  useEffect(() => {
    if (!Number.isNaN(studentId)) {
      void loadProfile();
    }
  }, [studentId]);

  async function handleSaveEdit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await studentsApi.update(studentId, editForm);
      setEditing(false);
      await loadProfile();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update student.");
    }
  }

  async function handleEnroll(e: React.FormEvent) {
    e.preventDefault();
    if (!enrollCourseId) return;
    setError(null);
    try {
      await studentsApi.enroll(studentId, {
        course_id: Number(enrollCourseId),
        extra_lessons: extraLessons,
      });
      setEnrollCourseId("");
      setExtraLessons(0);
      await loadProfile();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to enroll student.");
    }
  }

  async function handleUploadDoc(e: React.FormEvent) {
    e.preventDefault();
    if (!docFile) return;
    setError(null);
    try {
      await studentsApi.uploadDocument(studentId, {
        doc_type: docType,
        expiry_date: expiryDate || undefined,
        file: docFile,
      });
      setDocFile(null);
      setExpiryDate("");
      await loadProfile();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document upload failed.");
    }
  }

  async function handleVerifyDoc(docId: number, status: "verified" | "rejected") {
    setError(null);
    try {
      await studentsApi.verifyDocument(studentId, docId, { status });
      await loadProfile();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update document status.");
    }
  }

  return (
    <AppLayout
      title={profile ? profile.student.full_name : "Student Profile"}
      subtitle={profile ? `${profile.student.student_code} · ${profile.student.email}` : "Loading..."}
      activeTab={tab}
      onSelectTab={setTab}
      navItems={[
        { id: "profile", label: "Profile & QR ID" },
        { id: "courses", label: "Courses & Progress" },
        { id: "documents", label: "Documents" },
      ]}
    >
      <div className="mb-4">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {!profile ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Loading student profile...
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Attendance / Progress"
              value={`${profile.attendance_summary.lessons_completed} / ${profile.attendance_summary.total_lessons_allocated}`}
              hint={`${profile.attendance_summary.completion_percent}% lessons completed`}
              icon={<BookOpen className="h-5 w-5" />}
            />
            <StatCard
              label="Total Course Fees"
              value={`₹${profile.payment_summary.total_fee_inr.toLocaleString("en-IN")}`}
              hint={`Paid ₹${profile.payment_summary.total_paid_inr.toLocaleString("en-IN")}`}
              icon={<Wallet className="h-5 w-5" />}
            />
            <StatCard
              label="Outstanding Balance"
              value={`₹${profile.payment_summary.outstanding_inr.toLocaleString("en-IN")}`}
              hint={`Status: ${profile.student.status}`}
              icon={<ShieldCheck className="h-5 w-5" />}
            />
          </div>

          {tab === "profile" && (
            <div className="grid gap-6 lg:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 lg:col-span-2">
                <div className="mb-4 flex items-center justify-between">
                  <h2 className="text-base font-semibold">Personal & Emergency Details</h2>
                  {isAdmin && (
                    <button
                      type="button"
                      onClick={() => setEditing((e) => !e)}
                      className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      {editing ? "Cancel" : "Edit Profile"}
                    </button>
                  )}
                </div>

                {editing ? (
                  <form onSubmit={(e) => void handleSaveEdit(e)} className="grid gap-3 sm:grid-cols-2">
                    <input
                      type="text"
                      required
                      value={editForm.full_name}
                      onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      type="tel"
                      required
                      value={editForm.phone}
                      onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      type="text"
                      placeholder="Address"
                      value={editForm.address}
                      onChange={(e) => setEditForm({ ...editForm, address: e.target.value })}
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950 sm:col-span-2"
                    />
                    <input
                      type="text"
                      required
                      value={editForm.emergency_contact_name}
                      onChange={(e) =>
                        setEditForm({ ...editForm, emergency_contact_name: e.target.value })
                      }
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      type="tel"
                      required
                      value={editForm.emergency_contact_phone}
                      onChange={(e) =>
                        setEditForm({ ...editForm, emergency_contact_phone: e.target.value })
                      }
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <select
                      value={editForm.status}
                      onChange={(e) =>
                        setEditForm({ ...editForm, status: e.target.value as StudentStatus })
                      }
                      className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                    >
                      <option value="active">Active</option>
                      <option value="completed">Completed</option>
                      <option value="inactive">Inactive</option>
                    </select>
                    <button
                      type="submit"
                      className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                    >
                      Save Changes
                    </button>
                  </form>
                ) : (
                  <dl className="grid gap-3 text-sm sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-slate-500">Phone</dt>
                      <dd className="font-medium">{profile.student.phone}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Date of Birth</dt>
                      <dd className="font-medium">{profile.student.date_of_birth || "—"}</dd>
                    </div>
                    <div className="sm:col-span-2">
                      <dt className="text-xs text-slate-500">Address</dt>
                      <dd className="font-medium">{profile.student.address || "—"}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Emergency Contact</dt>
                      <dd className="font-medium">
                        {profile.student.emergency_contact_name} (
                        {profile.student.emergency_contact_relation || "Contact"})
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Emergency Phone</dt>
                      <dd className="font-medium">{profile.student.emergency_contact_phone}</dd>
                    </div>
                  </dl>
                )}
              </div>

              {/* Privacy-preserving QR Student ID */}
              <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-5 text-center dark:border-slate-800 dark:bg-slate-900">
                <div className="mb-2 flex items-center gap-1.5 text-sm font-semibold">
                  <QrCode className="h-4 w-4 text-brand-600" />
                  QR Student ID
                </div>
                {qrSvg ? (
                  <div
                    className="my-2 rounded-lg bg-white p-2"
                    dangerouslySetInnerHTML={{ __html: qrSvg }}
                  />
                ) : (
                  <p className="text-xs text-slate-500">Generating QR...</p>
                )}
                <p className="mt-1 font-mono text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {profile.student.student_code}
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Encodes an opaque verification token only (no private PII).
                </p>
              </div>
            </div>
          )}

          {tab === "courses" && (
            <div className="space-y-4">
              {isAdmin && (
                <form
                  onSubmit={(e) => void handleEnroll(e)}
                  className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <select
                    required
                    value={enrollCourseId}
                    onChange={(e) => setEnrollCourseId(e.target.value)}
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="">Select course to enroll...</option>
                    {courses.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} — ₹{c.base_fee_inr.toLocaleString("en-IN")} ({c.lessons_count}{" "}
                        lessons)
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    value={extraLessons}
                    onChange={(e) => setExtraLessons(Number(e.target.value))}
                    placeholder="Extra lessons"
                    className="w-36 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    Enroll Student
                  </button>
                </form>
              )}

              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="px-4 py-3">Course</th>
                      <th className="px-4 py-3">Progress</th>
                      <th className="px-4 py-3">Fee</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {profile.enrollments.length === 0 ? (
                      <tr>
                        <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                          No course enrolments yet.
                        </td>
                      </tr>
                    ) : (
                      profile.enrollments.map((enr) => (
                        <tr key={enr.id}>
                          <td className="px-4 py-3 font-medium">{enr.course_name}</td>
                          <td className="px-4 py-3">
                            {enr.lessons_completed} / {enr.total_lessons_allocated} lessons
                          </td>
                          <td className="px-4 py-3">
                            ₹{enr.fee_snapshot_inr.toLocaleString("en-IN")}
                          </td>
                          <td className="px-4 py-3 capitalize">{enr.status}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === "documents" && (
            <div className="space-y-4">
              {(isAdmin || user?.role === "student") && (
                <form
                  onSubmit={(e) => void handleUploadDoc(e)}
                  className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-4"
                >
                  <select
                    value={docType}
                    onChange={(e) => setDocType(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="learner_licence">Learner Licence</option>
                    <option value="aadhaar">Aadhaar / ID Proof</option>
                    <option value="address_proof">Address Proof</option>
                    <option value="passport_photo">Passport Photo</option>
                    <option value="medical_form">Medical Form</option>
                  </select>
                  <input
                    type="date"
                    value={expiryDate}
                    onChange={(e) => setExpiryDate(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="file"
                    required
                    accept=".pdf,image/jpeg,image/png,image/webp"
                    onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                    className="text-sm"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    <FileUp className="h-4 w-4" />
                    Upload
                  </button>
                </form>
              )}

              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="px-4 py-3">Document</th>
                      <th className="px-4 py-3">Expiry</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {profile.documents.length === 0 ? (
                      <tr>
                        <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                          No documents uploaded yet.
                        </td>
                      </tr>
                    ) : (
                      profile.documents.map((doc) => (
                        <tr key={doc.id}>
                          <td className="px-4 py-3">
                            <div className="font-medium capitalize">
                              {doc.doc_type.replace(/_/g, " ")}
                            </div>
                            <div className="text-xs text-slate-500">{doc.original_filename}</div>
                          </td>
                          <td className="px-4 py-3 text-xs">{doc.expiry_date || "—"}</td>
                          <td className="px-4 py-3 capitalize">{doc.status}</td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  void studentsApi.downloadDocument(
                                    studentId,
                                    doc.id,
                                    doc.original_filename
                                  )
                                }
                                className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                              >
                                <Download className="h-3.5 w-3.5" />
                                Download
                              </button>
                              {isAdmin && doc.status === "pending" && (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => void handleVerifyDoc(doc.id, "verified")}
                                    className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-xs text-white"
                                  >
                                    <CheckCircle2 className="h-3.5 w-3.5" />
                                    Verify
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => void handleVerifyDoc(doc.id, "rejected")}
                                    className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-1 text-xs text-white"
                                  >
                                    <XCircle className="h-3.5 w-3.5" />
                                    Reject
                                  </button>
                                </>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </AppLayout>
  );
}
