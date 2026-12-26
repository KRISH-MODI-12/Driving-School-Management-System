import React, { useEffect, useMemo, useState } from "react";
import { Calendar as CalendarIcon, CheckCircle2, Clock, Plus, RefreshCw, XCircle } from "lucide-react";
import { bookingsApi } from "../api/bookings";
import { instructorsApi } from "../api/instructors";
import { studentsApi } from "../api/students";
import { vehiclesApi } from "../api/vehicles";
import { useAuth } from "../auth/AuthContext";
import type { Booking, BookingStatus } from "../types/booking";
import type { Instructor } from "../types/instructor";
import type { Enrollment, Student } from "../types/student";
import type { Vehicle } from "../types/vehicle";

type ViewMode = "daily" | "weekly" | "monthly";

export function BookingsPanel() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const isInstructor = user?.role === "instructor";

  const [viewMode, setViewMode] = useState<ViewMode>("weekly");
  const [anchorDate, setAnchorDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [statusFilter, setStatusFilter] = useState<BookingStatus | "">("");
  const [instructorFilter, setInstructorFilter] = useState("");
  const [vehicleFilter, setVehicleFilter] = useState("");

  // Admin resource lists
  const [students, setStudents] = useState<Student[]>([]);
  const [instructors, setInstructors] = useState<Instructor[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [studentEnrollments, setStudentEnrollments] = useState<Enrollment[]>([]);

  const [showCreate, setShowCreate] = useState(false);
  const [rescheduleTarget, setRescheduleTarget] = useState<Booking | null>(null);
  const [completeTarget, setCompleteTarget] = useState<Booking | null>(null);
  const [cancelTarget, setCancelTarget] = useState<Booking | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [createForm, setCreateForm] = useState({
    student_id: "",
    enrollment_id: "",
    instructor_id: "",
    vehicle_id: "",
    date: new Date().toISOString().slice(0, 10),
    time: "09:00",
    notes: "",
  });

  const [rescheduleForm, setRescheduleForm] = useState({
    date: new Date().toISOString().slice(0, 10),
    time: "10:00",
  });

  const [completeForm, setCompleteForm] = useState({
    attendance_marked: true,
    lesson_outcome: "satisfactory",
    instructor_notes: "",
  });

  const [cancelReason, setCancelReason] = useState("");

  const dateRange = useMemo(() => {
    const base = new Date(`${anchorDate}T00:00:00`);
    const from = new Date(base);
    const to = new Date(base);
    if (viewMode === "daily") {
      to.setDate(from.getDate() + 1);
    } else if (viewMode === "weekly") {
      const day = from.getDay();
      const diff = day === 0 ? -6 : 1 - day;
      from.setDate(from.getDate() + diff);
      to.setTime(from.getTime());
      to.setDate(from.getDate() + 7);
    } else {
      from.setDate(1);
      to.setMonth(from.getMonth() + 1, 1);
    }
    return { from: from.toISOString(), to: to.toISOString() };
  }, [anchorDate, viewMode]);

  async function loadBookings() {
    setError(null);
    try {
      const res = await bookingsApi.list({
        status: statusFilter,
        instructor_id: instructorFilter ? Number(instructorFilter) : undefined,
        vehicle_id: vehicleFilter ? Number(vehicleFilter) : undefined,
        date_from: dateRange.from,
        date_to: dateRange.to,
        page: 1,
        page_size: 100,
      });
      setBookings(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load bookings.");
    }
  }

  useEffect(() => {
    void loadBookings();
  }, [dateRange, statusFilter, instructorFilter, vehicleFilter]);

  useEffect(() => {
    if (!isAdmin) return;
    Promise.all([
      studentsApi.list({ status: "active", page: 1, page_size: 100 }),
      instructorsApi.list({ status: "active", page: 1, page_size: 100 }),
      vehiclesApi.list({ status: "active", page: 1, page_size: 100 }),
    ])
      .then(([s, i, v]) => {
        setStudents(s.items);
        setInstructors(i.items);
        setVehicles(v.items);
      })
      .catch(() => {});
  }, [isAdmin]);

  async function handleSelectStudent(studentIdStr: string) {
    setCreateForm({ ...createForm, student_id: studentIdStr, enrollment_id: "" });
    if (!studentIdStr) {
      setStudentEnrollments([]);
      return;
    }
    try {
      const prof = await studentsApi.getProfile(Number(studentIdStr));
      setStudentEnrollments(prof.enrollments.filter((e) => e.status === "active"));
    } catch {
      setStudentEnrollments([]);
    }
  }

  async function handleCreateBooking(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const localIso = new Date(`${createForm.date}T${createForm.time}:00`).toISOString();
      await bookingsApi.create({
        student_id: Number(createForm.student_id),
        enrollment_id: Number(createForm.enrollment_id),
        instructor_id: Number(createForm.instructor_id),
        vehicle_id: Number(createForm.vehicle_id),
        start_time: localIso,
        notes: createForm.notes || undefined,
      });
      setShowCreate(false);
      await loadBookings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create booking.");
    }
  }

  async function handleReschedule(e: React.FormEvent) {
    e.preventDefault();
    if (!rescheduleTarget) return;
    setError(null);
    try {
      const localIso = new Date(`${rescheduleForm.date}T${rescheduleForm.time}:00`).toISOString();
      await bookingsApi.reschedule(rescheduleTarget.id, { start_time: localIso });
      setRescheduleTarget(null);
      await loadBookings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reschedule booking.");
    }
  }

  async function handleCancel(e: React.FormEvent) {
    e.preventDefault();
    if (!cancelTarget) return;
    setError(null);
    try {
      await bookingsApi.cancel(cancelTarget.id, cancelReason);
      setCancelTarget(null);
      setCancelReason("");
      await loadBookings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not cancel booking.");
    }
  }

  async function handleComplete(e: React.FormEvent) {
    e.preventDefault();
    if (!completeTarget) return;
    setError(null);
    try {
      await bookingsApi.complete(completeTarget.id, {
        attendance_marked: completeForm.attendance_marked,
        lesson_outcome: completeForm.lesson_outcome,
        instructor_notes: completeForm.instructor_notes || undefined,
      });
      setCompleteTarget(null);
      await loadBookings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete lesson.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
          {(["daily", "weekly", "monthly"] as ViewMode[]).map((mode) => (
            <button
              key={mode}
              type="button"
              onClick={() => setViewMode(mode)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium capitalize ${
                viewMode === mode
                  ? "bg-brand-600 text-white"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              {mode}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={anchorDate}
            onChange={(e) => setAnchorDate(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
          {isAdmin && (
            <button
              type="button"
              onClick={() => setShowCreate((s) => !s)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <Plus className="h-4 w-4" />
              Book Lesson
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Create Booking Form */}
      {showCreate && isAdmin && (
        <form
          onSubmit={(e) => void handleCreateBooking(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <h3 className="text-sm font-semibold">Schedule New Driving Lesson</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <select
              required
              value={createForm.student_id}
              onChange={(e) => void handleSelectStudent(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Active Student *</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.student_code})
                </option>
              ))}
            </select>
            <select
              required
              value={createForm.enrollment_id}
              onChange={(e) => setCreateForm({ ...createForm, enrollment_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Active Enrollment *</option>
              {studentEnrollments.map((enr) => (
                <option key={enr.id} value={enr.id}>
                  {enr.course_name} ({enr.lessons_completed}/{enr.total_lessons_allocated})
                </option>
              ))}
            </select>
            <select
              required
              value={createForm.instructor_id}
              onChange={(e) => setCreateForm({ ...createForm, instructor_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Instructor *</option>
              {instructors.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.full_name} ({i.qualified_vehicles.join(", ")})
                </option>
              ))}
            </select>
            <select
              required
              value={createForm.vehicle_id}
              onChange={(e) => setCreateForm({ ...createForm, vehicle_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Active Vehicle *</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.registration_number} — {v.brand} {v.model} ({v.category})
                </option>
              ))}
            </select>
            <input
              type="date"
              required
              value={createForm.date}
              onChange={(e) => setCreateForm({ ...createForm, date: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="time"
              required
              value={createForm.time}
              onChange={(e) => setCreateForm({ ...createForm, time: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Confirm Booking
            </button>
          </div>
        </form>
      )}

      {/* Modals for Reschedule / Cancel / Complete */}
      {rescheduleTarget && (
        <form
          onSubmit={(e) => void handleReschedule(e)}
          className="flex flex-wrap items-center gap-3 rounded-xl border border-brand-500/40 bg-brand-50/40 p-4 dark:bg-slate-900"
        >
          <span className="text-sm font-semibold">
            Reschedule {rescheduleTarget.booking_code}:
          </span>
          <input
            type="date"
            required
            value={rescheduleForm.date}
            onChange={(e) => setRescheduleForm({ ...rescheduleForm, date: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <input
            type="time"
            required
            value={rescheduleForm.time}
            onChange={(e) => setRescheduleForm({ ...rescheduleForm, time: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button type="submit" className="rounded bg-brand-600 px-3 py-1.5 text-xs text-white">
            Save New Time
          </button>
          <button
            type="button"
            onClick={() => setRescheduleTarget(null)}
            className="text-xs text-slate-500"
          >
            Close
          </button>
        </form>
      )}

      {cancelTarget && (
        <form
          onSubmit={(e) => void handleCancel(e)}
          className="flex flex-wrap items-center gap-3 rounded-xl border border-red-300 bg-red-50/50 p-4 dark:border-red-900 dark:bg-slate-900"
        >
          <span className="text-sm font-semibold">Cancel {cancelTarget.booking_code}:</span>
          <input
            type="text"
            required
            minLength={3}
            placeholder="Reason for cancellation *"
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
            className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button type="submit" className="rounded bg-red-600 px-3 py-1.5 text-xs text-white">
            Confirm Cancel
          </button>
          <button
            type="button"
            onClick={() => setCancelTarget(null)}
            className="text-xs text-slate-500"
          >
            Close
          </button>
        </form>
      )}

      {completeTarget && (
        <form
          onSubmit={(e) => void handleComplete(e)}
          className="grid gap-3 rounded-xl border border-emerald-300 bg-emerald-50/40 p-4 dark:border-emerald-900 dark:bg-slate-900 sm:grid-cols-4"
        >
          <select
            value={completeForm.lesson_outcome}
            onChange={(e) => setCompleteForm({ ...completeForm, lesson_outcome: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="satisfactory">Satisfactory</option>
            <option value="excellent">Excellent</option>
            <option value="needs_practice">Needs Practice</option>
          </select>
          <input
            type="text"
            placeholder="Instructor notes"
            value={completeForm.instructor_notes}
            onChange={(e) =>
              setCompleteForm({ ...completeForm, instructor_notes: e.target.value })
            }
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950 sm:col-span-2"
          />
          <div className="flex items-center gap-2">
            <button type="submit" className="rounded bg-emerald-600 px-3 py-1.5 text-xs text-white">
              Complete Lesson
            </button>
            <button
              type="button"
              onClick={() => setCompleteTarget(null)}
              className="text-xs text-slate-500"
            >
              Close
            </button>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as BookingStatus | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Statuses</option>
          <option value="scheduled">Scheduled</option>
          <option value="confirmed">Confirmed</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
          <option value="no_show">No Show</option>
        </select>

        {isAdmin && (
          <>
            <select
              value={instructorFilter}
              onChange={(e) => setInstructorFilter(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Instructors</option>
              {instructors.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.full_name}
                </option>
              ))}
            </select>
            <select
              value={vehicleFilter}
              onChange={(e) => setVehicleFilter(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="">All Vehicles</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.registration_number}
                </option>
              ))}
            </select>
          </>
        )}
      </div>

      {/* Bookings Agenda Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Booking</th>
              <th className="px-4 py-3">Date & Time</th>
              <th className="px-4 py-3">Student & Course</th>
              <th className="px-4 py-3">Instructor & Vehicle</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {bookings.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No lessons scheduled for this {viewMode} window.
                </td>
              </tr>
            ) : (
              bookings.map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                    {b.booking_code}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div className="flex items-center gap-1 font-medium">
                      <CalendarIcon className="h-3.5 w-3.5 text-slate-400" />
                      {new Date(b.start_time).toLocaleDateString()}
                    </div>
                    <div className="flex items-center gap-1 text-slate-500">
                      <Clock className="h-3.5 w-3.5" />
                      {new Date(b.start_time).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}{" "}
                      ({b.duration_minutes} min)
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{b.student_name}</div>
                    <div className="text-xs text-slate-500">{b.course_name}</div>
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div>{b.instructor_name}</div>
                    <div className="text-slate-500">{b.vehicle_reg}</div>
                  </td>
                  <td className="px-4 py-3 capitalize text-xs font-medium">
                    {b.status.replace("_", " ")}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex flex-wrap justify-end gap-1.5">
                      {(isAdmin || isInstructor) &&
                        (b.status === "scheduled" || b.status === "confirmed") && (
                          <button
                            type="button"
                            onClick={() =>
                              void bookingsApi
                                .updateStatus(b.id, "in_progress")
                                .then(() => loadBookings())
                            }
                            className="rounded bg-sky-600 px-2 py-1 text-xs text-white"
                          >
                            Start
                          </button>
                        )}
                      {(isAdmin || isInstructor) &&
                        (b.status === "scheduled" ||
                          b.status === "confirmed" ||
                          b.status === "in_progress") && (
                          <button
                            type="button"
                            onClick={() => setCompleteTarget(b)}
                            className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-xs text-white"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            Complete
                          </button>
                        )}
                      {(b.status === "scheduled" || b.status === "confirmed") && (
                        <>
                          <button
                            type="button"
                            onClick={() => setRescheduleTarget(b)}
                            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                          >
                            <RefreshCw className="h-3 w-3" />
                            Reschedule
                          </button>
                          <button
                            type="button"
                            onClick={() => setCancelTarget(b)}
                            className="inline-flex items-center gap-1 rounded border border-red-200 px-2 py-1 text-xs text-red-600 dark:border-red-900"
                          >
                            <XCircle className="h-3 w-3" />
                            Cancel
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
  );
}
