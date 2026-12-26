import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Plus, Search, UserCheck, UserPlus, Users } from "lucide-react";
import { instructorsApi } from "../api/instructors";
import { coursesApi, enquiriesApi, studentsApi } from "../api/students";
import { useAuth } from "../auth/AuthContext";
import type { Instructor } from "../types/instructor";
import type {
  Course,
  Enquiry,
  EnquiryStatus,
  Student,
  StudentStatus,
} from "../types/student";

export function StudentsPanel() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [subTab, setSubTab] = useState<"students" | "enquiries" | "documents">("students");
  const [docQueue, setDocQueue] = useState<
    {
      id: number;
      student_id: number;
      student_code: string;
      student_name: string;
      doc_type: string;
      original_filename: string;
      expiry_date: string | null;
      status: "pending" | "verified" | "rejected";
      rejection_reason: string | null;
      created_at: string;
    }[]
  >([]);
  const [docFilter, setDocFilter] = useState<"pending" | "verified" | "rejected" | "">("");
  const [courses, setCourses] = useState<Course[]>([]);
  const [instructors, setInstructors] = useState<Instructor[]>([]);

  // Students list state
  const [students, setStudents] = useState<Student[]>([]);
  const [studentTotal, setStudentTotal] = useState(0);
  const [studentSearch, setStudentSearch] = useState("");
  const [studentStatus, setStudentStatus] = useState<StudentStatus | "">("");
  const [courseFilter, setCourseFilter] = useState<string>("");
  const [instructorFilter, setInstructorFilter] = useState<string>("");
  const [studentPage, setStudentPage] = useState(1);

  // Enquiries list state
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [enquiryTotal, setEnquiryTotal] = useState(0);
  const [enquirySearch, setEnquirySearch] = useState("");
  const [enquiryStatus, setEnquiryStatus] = useState<EnquiryStatus | "">("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showNewStudent, setShowNewStudent] = useState(false);
  const [showNewEnquiry, setShowNewEnquiry] = useState(false);
  const [convertingEnquiry, setConvertingEnquiry] = useState<Enquiry | null>(null);

  // Registration form
  const [regForm, setRegForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    date_of_birth: "",
    address: "",
    emergency_contact_name: "",
    emergency_contact_phone: "",
    emergency_contact_relation: "",
  });

  // Enquiry form
  const [enqForm, setEnqForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    interested_course_id: "",
    follow_up_date: "",
    source: "Walk-in",
    notes: "",
  });

  // Convert form
  const [convertForm, setConvertForm] = useState({
    email: "",
    emergency_contact_name: "",
    emergency_contact_phone: "",
    emergency_contact_relation: "",
    course_id: "",
  });

  async function loadCourses() {
    try {
      setCourses(await coursesApi.list());
      if (isAdmin) {
        const instRes = await instructorsApi.list({ page: 1, page_size: 50 });
        setInstructors(instRes.items);
      }
    } catch {
      // handled in main error state if needed
    }
  }

  async function loadStudents() {
    setLoading(true);
    setError(null);
    try {
      const res = await studentsApi.list({
        search: studentSearch || undefined,
        status: studentStatus,
        course_id: courseFilter ? Number(courseFilter) : undefined,
        instructor_id: instructorFilter ? Number(instructorFilter) : undefined,
        page: studentPage,
        page_size: 10,
      });
      setStudents(res.items);
      setStudentTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load students.");
    } finally {
      setLoading(false);
    }
  }

  async function loadEnquiries() {
    setLoading(true);
    setError(null);
    try {
      const res = await enquiriesApi.list({
        search: enquirySearch || undefined,
        status: enquiryStatus,
        page: 1,
        page_size: 20,
      });
      setEnquiries(res.items);
      setEnquiryTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load enquiries.");
    } finally {
      setLoading(false);
    }
  }

  async function loadDocuments() {
    setLoading(true);
    setError(null);
    try {
      setDocQueue(await studentsApi.listDocumentQueue(docFilter));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCourses();
  }, []);

  useEffect(() => {
    if (subTab === "students") void loadStudents();
    else if (subTab === "enquiries") void loadEnquiries();
    else void loadDocuments();
  }, [subTab, studentSearch, studentStatus, courseFilter, instructorFilter, studentPage, enquirySearch, enquiryStatus, docFilter]);

  async function handleCreateStudent(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await studentsApi.create({
        ...regForm,
        date_of_birth: regForm.date_of_birth || undefined,
        address: regForm.address || undefined,
        emergency_contact_relation: regForm.emergency_contact_relation || undefined,
      });
      setShowNewStudent(false);
      setRegForm({
        full_name: "",
        email: "",
        phone: "",
        date_of_birth: "",
        address: "",
        emergency_contact_name: "",
        emergency_contact_phone: "",
        emergency_contact_relation: "",
      });
      await loadStudents();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register student.");
    }
  }

  async function handleCreateEnquiry(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await enquiriesApi.create({
        full_name: enqForm.full_name,
        email: enqForm.email || undefined,
        phone: enqForm.phone,
        interested_course_id: enqForm.interested_course_id
          ? Number(enqForm.interested_course_id)
          : undefined,
        follow_up_date: enqForm.follow_up_date || undefined,
        source: enqForm.source || undefined,
        notes: enqForm.notes || undefined,
      });
      setShowNewEnquiry(false);
      setEnqForm({
        full_name: "",
        email: "",
        phone: "",
        interested_course_id: "",
        follow_up_date: "",
        source: "Walk-in",
        notes: "",
      });
      await loadEnquiries();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register enquiry.");
    }
  }

  async function handleUpdateEnquiryStatus(id: number, status: EnquiryStatus) {
    setError(null);
    try {
      await enquiriesApi.update(id, { status });
      await loadEnquiries();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update enquiry.");
    }
  }

  async function handleConvertEnquiry(e: React.FormEvent) {
    e.preventDefault();
    if (!convertingEnquiry) return;
    setError(null);
    try {
      await enquiriesApi.convert(convertingEnquiry.id, {
        email: convertForm.email,
        emergency_contact_name: convertForm.emergency_contact_name,
        emergency_contact_phone: convertForm.emergency_contact_phone,
        emergency_contact_relation: convertForm.emergency_contact_relation || undefined,
        course_id: convertForm.course_id ? Number(convertForm.course_id) : undefined,
      });
      setConvertingEnquiry(null);
      await loadEnquiries();
      setSubTab("students");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to convert enquiry.");
    }
  }

  const totalPages = Math.max(1, Math.ceil(studentTotal / 10));

  return (
    <div className="space-y-6">
      {/* Sub-navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setSubTab("students")}
            className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium ${
              subTab === "students"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            <Users className="h-4 w-4" />
            Students ({studentTotal})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("enquiries")}
            className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium ${
              subTab === "enquiries"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            <UserCheck className="h-4 w-4" />
            Enquiries ({enquiryTotal})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("documents")}
            className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium ${
              subTab === "documents"
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            Document Verification
          </button>
        </div>

        <div className="flex gap-2">
          {subTab === "students" && isAdmin && (
            <button
              type="button"
              onClick={() => setShowNewStudent((s) => !s)}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <UserPlus className="h-4 w-4" />
              Register Student
            </button>
          )}
          {subTab === "enquiries" && (
            <button
              type="button"
              onClick={() => setShowNewEnquiry((s) => !s)}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <Plus className="h-4 w-4" />
              New Enquiry
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {/* New Student Form */}
      {subTab === "students" && showNewStudent && isAdmin && (
        <form
          onSubmit={(e) => void handleCreateStudent(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <h3 className="text-base font-semibold">Register New Student</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              type="text"
              required
              placeholder="Full Name *"
              value={regForm.full_name}
              onChange={(e) => setRegForm({ ...regForm, full_name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="email"
              required
              placeholder="Email Address *"
              value={regForm.email}
              onChange={(e) => setRegForm({ ...regForm, email: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="tel"
              required
              placeholder="Phone Number *"
              value={regForm.phone}
              onChange={(e) => setRegForm({ ...regForm, phone: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="date"
              value={regForm.date_of_birth}
              onChange={(e) => setRegForm({ ...regForm, date_of_birth: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              placeholder="Address"
              value={regForm.address}
              onChange={(e) => setRegForm({ ...regForm, address: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950 sm:col-span-2"
            />
            <input
              type="text"
              required
              placeholder="Emergency Contact Name *"
              value={regForm.emergency_contact_name}
              onChange={(e) =>
                setRegForm({ ...regForm, emergency_contact_name: e.target.value })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="tel"
              required
              placeholder="Emergency Contact Phone *"
              value={regForm.emergency_contact_phone}
              onChange={(e) =>
                setRegForm({ ...regForm, emergency_contact_phone: e.target.value })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              placeholder="Relation (e.g. Parent)"
              value={regForm.emergency_contact_relation}
              onChange={(e) =>
                setRegForm({ ...regForm, emergency_contact_relation: e.target.value })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowNewStudent(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Save Student
            </button>
          </div>
        </form>
      )}

      {/* Students Table */}
      {subTab === "students" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search by name, code, email, or phone..."
                value={studentSearch}
                onChange={(e) => {
                  setStudentSearch(e.target.value);
                  setStudentPage(1);
                }}
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
            </div>
            <select
              value={courseFilter}
              onChange={(e) => {
                setCourseFilter(e.target.value);
                setStudentPage(1);
              }}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Courses</option>
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            {isAdmin && (
              <select
                value={instructorFilter}
                onChange={(e) => {
                  setInstructorFilter(e.target.value);
                  setStudentPage(1);
                }}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="">All Instructors</option>
                {instructors.map((ins) => (
                  <option key={ins.id} value={ins.id}>
                    {ins.full_name}
                  </option>
                ))}
              </select>
            )}
            <select
              value={studentStatus}
              onChange={(e) => {
                setStudentStatus(e.target.value as StudentStatus | "");
                setStudentPage(1);
              }}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="completed">Completed</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Student ID</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Course</th>
                  <th className="px-4 py-3">Instructor</th>
                  <th className="px-4 py-3">Progress &amp; Attendance</th>
                  <th className="px-4 py-3">Payment &amp; Licence</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Profile</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {loading ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                      Loading students...
                    </td>
                  </tr>
                ) : students.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                      No students found.
                    </td>
                  </tr>
                ) : (
                  students.map((st) => (
                    <tr key={st.id}>
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600 dark:text-brand-500">
                        <div>{st.student_code}</div>
                        {st.is_demo && (
                          <span className="mt-0.5 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                            DEMO
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium">{st.full_name}</div>
                        <div className="text-xs text-slate-500">{st.email}</div>
                        <div className="text-xs text-slate-500">{st.phone}</div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <div className="font-medium">{st.enrolled_course ?? "Not Enrolled"}</div>
                        {st.enrolled_at && (
                          <div className="text-slate-500">
                            {new Date(st.enrolled_at).toLocaleDateString()}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs">{st.assigned_instructor ?? "Unassigned"}</td>
                      <td className="px-4 py-3 text-xs">
                        <div className="font-semibold text-brand-600">
                          {st.learning_progress_percent ?? 0}%
                        </div>
                        <div className="text-slate-500">Att: {st.attendance_rate ?? "0/0"}</div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <div className="font-medium">{st.payment_status ?? "—"}</div>
                        <div className="text-slate-500">{st.licence_status ?? "Not Started"}</div>
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize dark:bg-slate-800">
                          {st.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Link
                          to={`/students/${st.id}`}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          Open <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>
                Page {studentPage} of {totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={studentPage <= 1}
                  onClick={() => setStudentPage((p) => p - 1)}
                  className="rounded border border-slate-300 px-3 py-1 disabled:opacity-40 dark:border-slate-700"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={studentPage >= totalPages}
                  onClick={() => setStudentPage((p) => p + 1)}
                  className="rounded border border-slate-300 px-3 py-1 disabled:opacity-40 dark:border-slate-700"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Enquiries Tab */}
      {subTab === "enquiries" && (
        <div className="space-y-4">
          {showNewEnquiry && (
            <form
              onSubmit={(e) => void handleCreateEnquiry(e)}
              className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            >
              <h3 className="text-base font-semibold">New Learner Enquiry</h3>
              <div className="grid gap-3 sm:grid-cols-3">
                <input
                  type="text"
                  required
                  placeholder="Full Name *"
                  value={enqForm.full_name}
                  onChange={(e) => setEnqForm({ ...enqForm, full_name: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="tel"
                  required
                  placeholder="Phone Number *"
                  value={enqForm.phone}
                  onChange={(e) => setEnqForm({ ...enqForm, phone: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="email"
                  placeholder="Email (optional)"
                  value={enqForm.email}
                  onChange={(e) => setEnqForm({ ...enqForm, email: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <select
                  value={enqForm.interested_course_id}
                  onChange={(e) =>
                    setEnqForm({ ...enqForm, interested_course_id: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Interested Course...</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} (₹{c.base_fee_inr.toLocaleString("en-IN")})
                    </option>
                  ))}
                </select>
                <input
                  type="date"
                  value={enqForm.follow_up_date}
                  onChange={(e) => setEnqForm({ ...enqForm, follow_up_date: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="text"
                  placeholder="Notes"
                  value={enqForm.notes}
                  onChange={(e) => setEnqForm({ ...enqForm, notes: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowNewEnquiry(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Save Enquiry
                </button>
              </div>
            </form>
          )}

          {convertingEnquiry && isAdmin && (
            <form
              onSubmit={(e) => void handleConvertEnquiry(e)}
              className="space-y-4 rounded-xl border border-brand-500/40 bg-brand-50/40 p-5 dark:bg-slate-900"
            >
              <h3 className="text-base font-semibold">
                Convert Enquiry to Student: {convertingEnquiry.full_name}
              </h3>
              <div className="grid gap-3 sm:grid-cols-4">
                <input
                  type="email"
                  required
                  placeholder="Student Email *"
                  value={convertForm.email}
                  onChange={(e) => setConvertForm({ ...convertForm, email: e.target.value })}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="text"
                  required
                  placeholder="Emergency Contact Name *"
                  value={convertForm.emergency_contact_name}
                  onChange={(e) =>
                    setConvertForm({ ...convertForm, emergency_contact_name: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="tel"
                  required
                  placeholder="Emergency Contact Phone *"
                  value={convertForm.emergency_contact_phone}
                  onChange={(e) =>
                    setConvertForm({ ...convertForm, emergency_contact_phone: e.target.value })
                  }
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <select
                  value={convertForm.course_id}
                  onChange={(e) => setConvertForm({ ...convertForm, course_id: e.target.value })}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Enroll in Course (optional)</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setConvertingEnquiry(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Convert & Register
                </button>
              </div>
            </form>
          )}

          <div className="flex flex-wrap gap-3">
            <input
              type="text"
              placeholder="Search enquiries..."
              value={enquirySearch}
              onChange={(e) => setEnquirySearch(e.target.value)}
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
            <select
              value={enquiryStatus}
              onChange={(e) => setEnquiryStatus(e.target.value as EnquiryStatus | "")}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Statuses</option>
              <option value="new">New</option>
              <option value="contacted">Contacted</option>
              <option value="follow_up">Follow Up</option>
              <option value="converted">Converted</option>
              <option value="closed">Closed</option>
            </select>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Prospect</th>
                  <th className="px-4 py-3">Phone</th>
                  <th className="px-4 py-3">Interested Course</th>
                  <th className="px-4 py-3">Follow-Up</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {enquiries.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                      No enquiries found.
                    </td>
                  </tr>
                ) : (
                  enquiries.map((enq) => (
                    <tr key={enq.id}>
                      <td className="px-4 py-3 font-medium">{enq.full_name}</td>
                      <td className="px-4 py-3">{enq.phone}</td>
                      <td className="px-4 py-3">{enq.interested_course_name || "—"}</td>
                      <td className="px-4 py-3 text-xs">{enq.follow_up_date || "—"}</td>
                      <td className="px-4 py-3">
                        <select
                          disabled={enq.status === "converted"}
                          value={enq.status}
                          onChange={(e) =>
                            void handleUpdateEnquiryStatus(enq.id, e.target.value as EnquiryStatus)
                          }
                          className="rounded border border-slate-200 bg-transparent px-2 py-1 text-xs capitalize dark:border-slate-700"
                        >
                          <option value="new">New</option>
                          <option value="contacted">Contacted</option>
                          <option value="follow_up">Follow Up</option>
                          <option value="converted">Converted</option>
                          <option value="closed">Closed</option>
                        </select>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {enq.status !== "converted" && isAdmin ? (
                          <button
                            type="button"
                            onClick={() => {
                              setConvertingEnquiry(enq);
                              setConvertForm({
                                email: enq.email || "",
                                emergency_contact_name: "",
                                emergency_contact_phone: "",
                                emergency_contact_relation: "",
                                course_id: enq.interested_course_id
                                  ? String(enq.interested_course_id)
                                  : "",
                              });
                            }}
                            className="rounded-md bg-brand-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-brand-700"
                          >
                            Convert
                          </button>
                        ) : enq.converted_student_id ? (
                          <Link
                            to={`/students/${enq.converted_student_id}`}
                            className="text-xs font-medium text-brand-600 hover:underline"
                          >
                            View Student
                          </Link>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "documents" && (
        <div className="space-y-4">
          <div className="flex items-center gap-3">
            <select
              value={docFilter}
              onChange={(e) => setDocFilter(e.target.value as "pending" | "verified" | "rejected" | "")}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Documents</option>
              <option value="pending">Pending</option>
              <option value="verified">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">File</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Remarks</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {docQueue.length === 0 ? (
                  <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No documents found.</td></tr>
                ) : (
                  docQueue.map((d) => (
                    <tr key={d.id}>
                      <td className="px-4 py-2.5">
                        <div className="font-medium">{d.student_name}</div>
                        <div className="font-mono text-slate-500">{d.student_code}</div>
                      </td>
                      <td className="px-4 py-2.5 capitalize">{d.doc_type.replace("_", " ")}</td>
                      <td className="px-4 py-2.5">{d.original_filename}</td>
                      <td className="px-4 py-2.5 capitalize font-semibold">{d.status === "verified" ? "Approved" : d.status}</td>
                      <td className="px-4 py-2.5 text-slate-500">{d.rejection_reason ?? "—"}</td>
                      <td className="px-4 py-2.5 text-right space-x-2">
                        <button
                          type="button"
                          onClick={() => void studentsApi.downloadDocument(d.student_id, d.id, d.original_filename)}
                          className="rounded border border-slate-300 px-2 py-1 hover:bg-slate-50 dark:border-slate-700"
                        >
                          Download
                        </button>
                        {isAdmin && d.status !== "verified" && (
                          <button
                            type="button"
                            onClick={() => void studentsApi.verifyDocument(d.student_id, d.id, { status: "verified" }).then(loadDocuments)}
                            className="rounded bg-emerald-600 px-2 py-1 text-white hover:bg-emerald-700"
                          >
                            Approve
                          </button>
                        )}
                        {isAdmin && d.status !== "rejected" && (
                          <button
                            type="button"
                            onClick={() => {
                              const reason = window.prompt("Rejection reason:", "Unclear scan, please re-upload");
                              if (reason !== null) {
                                void studentsApi.verifyDocument(d.student_id, d.id, { status: "rejected", rejection_reason: reason }).then(loadDocuments);
                              }
                            }}
                            className="rounded bg-red-600 px-2 py-1 text-white hover:bg-red-700"
                          >
                            Reject
                          </button>
                        )}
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
  );
}
