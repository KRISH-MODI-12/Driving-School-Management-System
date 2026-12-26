import React, { useEffect, useState } from "react";
import { Calendar, CheckCircle2, Edit3, Search, UserPlus, Users, Wallet, XCircle } from "lucide-react";
import { instructorsApi } from "../api/instructors";
import { studentsApi } from "../api/students";
import { vehiclesApi } from "../api/vehicles";
import type {
  AvailabilitySlot,
  EmploymentStatus,
  Instructor,
  InstructorLeave,
  MonthlyAttendanceSummary,
  SalaryRecord,
  StudentAssignment,
  VehicleCategory,
} from "../types/instructor";
import type { Student } from "../types/student";
import type { Vehicle } from "../types/vehicle";

const DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function licenceBadge(expiryStr: string): { label: string; cls: string } {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const exp = new Date(`${expiryStr}T00:00:00`);
  const diffDays = Math.ceil((exp.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
  if (diffDays < 0) return { label: "Expired", cls: "bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300" };
  if (diffDays <= 30) return { label: "Expiring Soon", cls: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300" };
  return { label: "Valid", cls: "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300" };
}

export function InstructorsPanel() {
  const [instructors, setInstructors] = useState<Instructor[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<EmploymentStatus | "">("");
  const [selected, setSelected] = useState<Instructor | null>(null);
  const [detailTab, setDetailTab] = useState<
    "availability" | "attendance" | "leaves" | "students" | "salaries"
  >("availability");
  const [showNew, setShowNew] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Detail state
  const [availability, setAvailability] = useState<AvailabilitySlot[]>([]);
  const [attendance, setAttendance] = useState<MonthlyAttendanceSummary | null>(null);
  const [leaves, setLeaves] = useState<InstructorLeave[]>([]);
  const [assigned, setAssigned] = useState<StudentAssignment[]>([]);
  const [salaries, setSalaries] = useState<SalaryRecord[]>([]);
  const [allStudents, setAllStudents] = useState<Student[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [includeHistory, setIncludeHistory] = useState(false);
  const [editing, setEditing] = useState<Instructor | null>(null);
  const [editForm, setEditForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    licence_number: "",
    licence_expiry: "",
    monthly_salary_inr: 28000,
    employment_status: "active" as EmploymentStatus,
    joining_date: "",
    specialization: "",
    notes: "",
    car: true,
    two_wheeler: false,
    assigned_vehicle_id: "",
  });

  // Forms
  const [newForm, setNewForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    licence_number: "",
    licence_expiry: "",
    monthly_salary_inr: 28000,
    joining_date: "",
    specialization: "",
    notes: "",
    assigned_vehicle_id: "",
    car: true,
    two_wheeler: false,
  });

  const [assignForm, setAssignForm] = useState({
    student_id: "",
    vehicle_category: "car" as VehicleCategory,
  });

  const [salaryForm, setSalaryForm] = useState({
    salary_month: new Date().toISOString().slice(0, 7),
    bonus_inr: 0,
    deductions_inr: 0,
  });

  async function loadInstructors() {
    setError(null);
    try {
      const res = await instructorsApi.list({
        search: search || undefined,
        status: statusFilter,
        page: 1,
        page_size: 50,
      });
      setInstructors(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load instructors.");
    }
  }

  async function loadDetail(inst: Instructor, historyFlag = includeHistory) {
    setSelected(inst);
    setError(null);
    try {
      const [avail, att, lvs, stList, sal, studRes] = await Promise.all([
        instructorsApi.getAvailability(inst.id),
        instructorsApi.getAttendance(inst.id),
        instructorsApi.listLeaves(inst.id),
        instructorsApi.listAssignedStudents(inst.id, !historyFlag),
        instructorsApi.listSalaries(inst.id),
        studentsApi.list({ status: "active", page: 1, page_size: 100 }),
      ]);
      setAvailability(avail);
      setAttendance(att);
      setLeaves(lvs);
      setAssigned(stList);
      setSalaries(sal);
      setAllStudents(studRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load instructor details.");
    }
  }

  useEffect(() => {
    void loadInstructors();
    vehiclesApi
      .list({ status: "active", page: 1, page_size: 100 })
      .then((res) => setVehicles(res.items))
      .catch(() => {});
  }, [search, statusFilter]);

  function openEditModal(inst: Instructor) {
    setEditing(inst);
    setEditForm({
      full_name: inst.full_name,
      email: inst.email,
      phone: inst.phone,
      licence_number: inst.licence_number,
      licence_expiry: inst.licence_expiry,
      monthly_salary_inr: inst.monthly_salary_inr,
      employment_status: inst.employment_status,
      joining_date: inst.joining_date || "",
      specialization: inst.specialization || "",
      notes: inst.notes || "",
      car: inst.qualified_vehicles.includes("car"),
      two_wheeler: inst.qualified_vehicles.includes("two_wheeler"),
      assigned_vehicle_id: inst.assigned_vehicle_id ? String(inst.assigned_vehicle_id) : "",
    });
  }

  async function handleSaveEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!editing) return;
    const vehiclesList: VehicleCategory[] = [];
    if (editForm.car) vehiclesList.push("car");
    if (editForm.two_wheeler) vehiclesList.push("two_wheeler");
    if (vehiclesList.length === 0) {
      setError("Select at least one qualified vehicle category.");
      return;
    }
    setError(null);
    try {
      const updated = await instructorsApi.update(editing.id, {
        full_name: editForm.full_name,
        email: editForm.email,
        phone: editForm.phone,
        licence_number: editForm.licence_number,
        licence_expiry: editForm.licence_expiry,
        monthly_salary_inr: Number(editForm.monthly_salary_inr),
        employment_status: editForm.employment_status,
        joining_date: editForm.joining_date || undefined,
        specialization: editForm.specialization || undefined,
        notes: editForm.notes || undefined,
        qualified_vehicles: vehiclesList,
        assigned_vehicle_id: editForm.assigned_vehicle_id ? Number(editForm.assigned_vehicle_id) : null,
      });
      setEditing(null);
      await loadInstructors();
      if (selected?.id === updated.id) setSelected(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update instructor.");
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    const vehicles: VehicleCategory[] = [];
    if (newForm.car) vehicles.push("car");
    if (newForm.two_wheeler) vehicles.push("two_wheeler");
    if (vehicles.length === 0) {
      setError("Select at least one qualified vehicle category.");
      return;
    }

    setError(null);
    try {
      await instructorsApi.create({
        full_name: newForm.full_name,
        email: newForm.email,
        phone: newForm.phone,
        licence_number: newForm.licence_number,
        licence_expiry: newForm.licence_expiry,
        qualified_vehicles: vehicles,
        monthly_salary_inr: Number(newForm.monthly_salary_inr),
        joining_date: newForm.joining_date || undefined,
        specialization: newForm.specialization || undefined,
        notes: newForm.notes || undefined,
        assigned_vehicle_id: newForm.assigned_vehicle_id ? Number(newForm.assigned_vehicle_id) : undefined,
      });
      setShowNew(false);
      await loadInstructors();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create instructor.");
    }
  }

  async function handleToggleStatus(inst: Instructor) {
    const next: EmploymentStatus = inst.employment_status === "active" ? "inactive" : "active";
    try {
      const updated = await instructorsApi.update(inst.id, { employment_status: next });
      await loadInstructors();
      if (selected?.id === inst.id) setSelected(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status.");
    }
  }

  async function handleSaveAvailability() {
    if (!selected) return;
    setError(null);
    try {
      const updated = await instructorsApi.updateAvailability(selected.id, availability);
      setAvailability(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save availability.");
    }
  }

  async function handleAssignStudent(e: React.FormEvent) {
    e.preventDefault();
    if (!selected || !assignForm.student_id) return;
    setError(null);
    try {
      await instructorsApi.assignStudent(selected.id, {
        student_id: Number(assignForm.student_id),
        vehicle_category: assignForm.vehicle_category,
      });
      setAssignForm({ ...assignForm, student_id: "" });
      await loadDetail(selected);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assignment failed.");
    }
  }

  async function handleCreateSalary(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    setError(null);
    try {
      await instructorsApi.createSalary(selected.id, salaryForm);
      await loadDetail(selected);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create salary record.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Instructors ({total})</h2>
          <p className="text-xs text-slate-500">
            Profiles, weekly availability, attendance, student allocation & monthly payouts.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowNew((s) => !s)}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
        >
          <UserPlus className="h-4 w-4" />
          Add Instructor
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {showNew && (
        <form
          onSubmit={(e) => void handleCreate(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <h3 className="text-sm font-semibold">Register New Instructor</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              type="text"
              required
              placeholder="Full Name *"
              value={newForm.full_name}
              onChange={(e) => setNewForm({ ...newForm, full_name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="email"
              required
              placeholder="Email *"
              value={newForm.email}
              onChange={(e) => setNewForm({ ...newForm, email: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="tel"
              required
              placeholder="Phone *"
              value={newForm.phone}
              onChange={(e) => setNewForm({ ...newForm, phone: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="Driving Licence No *"
              value={newForm.licence_number}
              onChange={(e) => setNewForm({ ...newForm, licence_number: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="date"
              required
              value={newForm.licence_expiry}
              onChange={(e) => setNewForm({ ...newForm, licence_expiry: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="number"
              min={0}
              required
              placeholder="Monthly Salary (INR)"
              value={newForm.monthly_salary_inr}
              onChange={(e) => setNewForm({ ...newForm, monthly_salary_inr: Number(e.target.value) })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              placeholder="Specialization (e.g. Defensive Driving)"
              value={newForm.specialization}
              onChange={(e) => setNewForm({ ...newForm, specialization: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="date"
              title="Joining Date"
              value={newForm.joining_date}
              onChange={(e) => setNewForm({ ...newForm, joining_date: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <select
              value={newForm.assigned_vehicle_id}
              onChange={(e) => setNewForm({ ...newForm, assigned_vehicle_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Optional Primary Vehicle...</option>
              {vehicles
                .filter((v) => !instructors.some((inst) => inst.assigned_vehicle_id === v.id))
                .map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.registration_number} — {v.brand} {v.model} ({v.category})
                  </option>
                ))}
            </select>
            <input
              type="text"
              placeholder="Notes (optional)"
              value={newForm.notes}
              onChange={(e) => setNewForm({ ...newForm, notes: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-3 dark:border-slate-700 dark:bg-slate-950"
            />
            <div className="flex items-center gap-4 text-sm sm:col-span-2">
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={newForm.car}
                  onChange={(e) => setNewForm({ ...newForm, car: e.target.checked })}
                />
                Car Qualified
              </label>
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={newForm.two_wheeler}
                  onChange={(e) => setNewForm({ ...newForm, two_wheeler: e.target.checked })}
                />
                Two-Wheeler Qualified
              </label>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowNew(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Save Instructor
            </button>
          </div>
        </form>
      )}

      {/* Search & Filter */}
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search instructors..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as EmploymentStatus | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="on_leave">On Leave</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      {/* Instructor List */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Code</th>
              <th className="px-4 py-3">Instructor</th>
              <th className="px-4 py-3">Categories</th>
              <th className="px-4 py-3">Licence Expiry</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {instructors.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No instructors found.
                </td>
              </tr>
            ) : (
              instructors.map((inst) => (
                <tr key={inst.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                    {inst.instructor_code}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{inst.full_name}</div>
                    <div className="text-xs text-slate-500">{inst.email}</div>
                  </td>
                  <td className="px-4 py-3 text-xs uppercase">
                    {inst.qualified_vehicles.join(", ")}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div>{inst.licence_expiry}</div>
                    <span className={`mt-0.5 inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold ${licenceBadge(inst.licence_expiry).cls}`}>
                      {licenceBadge(inst.licence_expiry).label}
                    </span>
                  </td>
                  <td className="px-4 py-3 capitalize">{inst.employment_status}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => openEditModal(inst)}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        <Edit3 className="h-3 w-3" /> Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => void loadDetail(inst)}
                        className="rounded border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        Manage
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleToggleStatus(inst)}
                        className="rounded border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        {inst.employment_status === "active" ? "Deactivate" : "Activate"}
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Selected Instructor Detail Workspace */}
      {selected && (
        <div className="space-y-4 rounded-xl border border-brand-500/30 bg-white p-5 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
            <div>
              <h3 className="text-base font-semibold">
                {selected.full_name} ({selected.instructor_code})
              </h3>
              <p className="text-xs text-slate-500">
                Salary: ₹{selected.monthly_salary_inr.toLocaleString("en-IN")}/mo · Licence:{" "}
                {selected.licence_number} ({licenceBadge(selected.licence_expiry).label})
                {selected.assigned_vehicle_label ? ` · Vehicle: ${selected.assigned_vehicle_label}` : ""}
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  ["availability", "Availability", Calendar],
                  ["attendance", "Attendance", CheckCircle2],
                  ["leaves", "Leaves", XCircle],
                  ["students", "Assigned Students", Users],
                  ["salaries", "Salaries", Wallet],
                ] as const
              ).map(([id, label, Icon]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setDetailTab(id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
                    detailTab === id
                      ? "bg-brand-600 text-white"
                      : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </div>
          </div>

          {detailTab === "availability" && (
            <div className="space-y-3">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                      <th className="py-2">Day</th>
                      <th className="py-2">Working</th>
                      <th className="py-2">Start</th>
                      <th className="py-2">End</th>
                      <th className="py-2">Break Start</th>
                      <th className="py-2">Break End</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {availability.map((slot, idx) => (
                      <tr key={slot.day_of_week}>
                        <td className="py-2 font-medium">{DAY_NAMES[slot.day_of_week]}</td>
                        <td className="py-2">
                          <input
                            type="checkbox"
                            checked={slot.is_working_day}
                            onChange={(e) => {
                              const copy = [...availability];
                              copy[idx] = { ...slot, is_working_day: e.target.checked };
                              setAvailability(copy);
                            }}
                          />
                        </td>
                        <td className="py-2">
                          <input
                            type="time"
                            disabled={!slot.is_working_day}
                            value={(slot.start_time || "08:00").slice(0, 5)}
                            onChange={(e) => {
                              const copy = [...availability];
                              copy[idx] = { ...slot, start_time: e.target.value };
                              setAvailability(copy);
                            }}
                            className="rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:bg-slate-950"
                          />
                        </td>
                        <td className="py-2">
                          <input
                            type="time"
                            disabled={!slot.is_working_day}
                            value={(slot.end_time || "18:00").slice(0, 5)}
                            onChange={(e) => {
                              const copy = [...availability];
                              copy[idx] = { ...slot, end_time: e.target.value };
                              setAvailability(copy);
                            }}
                            className="rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:bg-slate-950"
                          />
                        </td>
                        <td className="py-2">
                          <input
                            type="time"
                            disabled={!slot.is_working_day}
                            value={(slot.break_start || "13:00").slice(0, 5)}
                            onChange={(e) => {
                              const copy = [...availability];
                              copy[idx] = { ...slot, break_start: e.target.value };
                              setAvailability(copy);
                            }}
                            className="rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:bg-slate-950"
                          />
                        </td>
                        <td className="py-2">
                          <input
                            type="time"
                            disabled={!slot.is_working_day}
                            value={(slot.break_end || "14:00").slice(0, 5)}
                            onChange={(e) => {
                              const copy = [...availability];
                              copy[idx] = { ...slot, break_end: e.target.value };
                              setAvailability(copy);
                            }}
                            className="rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:bg-slate-950"
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <button
                type="button"
                onClick={() => void handleSaveAvailability()}
                className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
              >
                Save Weekly Schedule
              </button>
            </div>
          )}

          {detailTab === "attendance" && attendance && (
            <div className="space-y-3 text-sm">
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                  Present: <strong>{attendance.present_days}</strong>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                  Half-day: <strong>{attendance.half_days}</strong>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                  Absent: <strong>{attendance.absent_days}</strong>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                  On Leave: <strong>{attendance.leave_days}</strong>
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="rounded-lg border border-brand-200 bg-brand-50/40 p-3 dark:border-brand-900 dark:bg-brand-950/30">
                  Monthly Teaching Hours: <strong>{attendance.monthly_teaching_hours} hrs</strong>
                </div>
                <div className="rounded-lg border border-brand-200 bg-brand-50/40 p-3 dark:border-brand-900 dark:bg-brand-950/30">
                  Monthly Completed Lessons: <strong>{attendance.monthly_completed_lessons}</strong>
                </div>
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-3 dark:border-emerald-900 dark:bg-emerald-950/30">
                  Total Teaching Hours: <strong>{attendance.total_teaching_hours} hrs</strong>
                </div>
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-3 dark:border-emerald-900 dark:bg-emerald-950/30">
                  Total Completed Lessons: <strong>{attendance.total_completed_lessons}</strong>
                </div>
              </div>
              {attendance.records.length === 0 ? (
                <p className="text-xs text-slate-500">No attendance records this month.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                  {attendance.records.map((r) => (
                    <li key={r.id} className="flex justify-between py-2">
                      <span>{r.attendance_date}</span>
                      <span className="capitalize">{r.status.replace("_", " ")}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {detailTab === "leaves" && (
            <div className="space-y-2 text-sm">
              {leaves.length === 0 ? (
                <p className="text-xs text-slate-500">No leave requests.</p>
              ) : (
                leaves.map((lv) => (
                  <div
                    key={lv.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
                  >
                    <div>
                      <strong>
                        {lv.start_date} → {lv.end_date}
                      </strong>{" "}
                      · {lv.reason}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="capitalize">{lv.status}</span>
                      {lv.status === "pending" && (
                        <>
                          <button
                            type="button"
                            onClick={() =>
                              void instructorsApi
                                .reviewLeave(lv.id, "approved")
                                .then(() => loadDetail(selected))
                            }
                            className="rounded bg-emerald-600 px-2 py-1 text-white"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              void instructorsApi
                                .reviewLeave(lv.id, "rejected")
                                .then(() => loadDetail(selected))
                            }
                            className="rounded bg-red-600 px-2 py-1 text-white"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {detailTab === "students" && (
            <div className="space-y-3">
              <form onSubmit={(e) => void handleAssignStudent(e)} className="flex flex-wrap gap-2">
                <select
                  required
                  value={assignForm.student_id}
                  onChange={(e) => setAssignForm({ ...assignForm, student_id: e.target.value })}
                  className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="">Select active student...</option>
                  {allStudents.map((st) => (
                    <option key={st.id} value={st.id}>
                      {st.full_name} ({st.student_code})
                    </option>
                  ))}
                </select>
                <select
                  value={assignForm.vehicle_category}
                  onChange={(e) =>
                    setAssignForm({
                      ...assignForm,
                      vehicle_category: e.target.value as VehicleCategory,
                    })
                  }
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="car">Car</option>
                  <option value="two_wheeler">Two-Wheeler</option>
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Assign Student
                </button>
                <label className="inline-flex items-center gap-2 px-2 text-xs text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={includeHistory}
                    onChange={(e) => {
                      const next = e.target.checked;
                      setIncludeHistory(next);
                      if (selected) void loadDetail(selected, next);
                    }}
                  />
                  Include History
                </label>
              </form>

              {assigned.length === 0 ? (
                <p className="text-xs text-slate-500">No students assigned yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                  {assigned.map((a) => (
                    <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <div>
                        <strong>{a.student_name}</strong> ({a.student_code})
                        <span className={`ml-2 rounded-full px-2 py-0.5 text-[10px] font-semibold ${a.is_active ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>
                          {a.is_active ? "Active" : "Historical"}
                        </span>
                        <div className="text-[11px] text-slate-500">
                          Assigned: {a.assigned_at.slice(0, 10)}
                          {a.unassigned_at ? ` · Unassigned: ${a.unassigned_at.slice(0, 10)}` : ""}
                        </div>
                      </div>
                      <span className="uppercase">{a.vehicle_category}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {detailTab === "salaries" && (
            <div className="space-y-3">
              <form onSubmit={(e) => void handleCreateSalary(e)} className="flex flex-wrap gap-2">
                <input
                  type="month"
                  required
                  value={salaryForm.salary_month}
                  onChange={(e) => setSalaryForm({ ...salaryForm, salary_month: e.target.value })}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="number"
                  min={0}
                  placeholder="Bonus"
                  value={salaryForm.bonus_inr}
                  onChange={(e) =>
                    setSalaryForm({ ...salaryForm, bonus_inr: Number(e.target.value) })
                  }
                  className="w-28 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  type="number"
                  min={0}
                  placeholder="Deductions"
                  value={salaryForm.deductions_inr}
                  onChange={(e) =>
                    setSalaryForm({ ...salaryForm, deductions_inr: Number(e.target.value) })
                  }
                  className="w-28 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Generate Monthly Salary
                </button>
              </form>

              {salaries.length === 0 ? (
                <p className="text-xs text-slate-500">No salary records yet.</p>
              ) : (
                <div className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                  {salaries.map((s) => (
                    <div key={s.id} className="flex items-center justify-between py-2">
                      <div>
                        <strong>{s.salary_month}</strong> · Net ₹
                        {s.net_payable_inr.toLocaleString("en-IN")} ({s.status})
                      </div>
                      {s.status === "pending" && (
                        <button
                          type="button"
                          onClick={() =>
                            void instructorsApi
                              .paySalary(s.id, `PAY-${s.salary_month}-${s.id}`)
                              .then(() => loadDetail(selected))
                          }
                          className="rounded bg-emerald-600 px-2.5 py-1 text-white"
                        >
                          Mark Paid
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Edit Instructor Modal */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <form
            onSubmit={(e) => void handleSaveEdit(e)}
            className="w-full max-w-2xl space-y-4 rounded-xl bg-white p-6 shadow-xl dark:bg-slate-900"
          >
            <h3 className="text-base font-semibold">
              Edit Instructor — {editing.full_name} ({editing.instructor_code})
            </h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                type="text"
                required
                placeholder="Full Name"
                value={editForm.full_name}
                onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="email"
                required
                placeholder="Email"
                value={editForm.email}
                onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="tel"
                required
                placeholder="Phone"
                value={editForm.phone}
                onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="text"
                required
                placeholder="Licence Number"
                value={editForm.licence_number}
                onChange={(e) => setEditForm({ ...editForm, licence_number: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="date"
                required
                value={editForm.licence_expiry}
                onChange={(e) => setEditForm({ ...editForm, licence_expiry: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="number"
                min={0}
                required
                value={editForm.monthly_salary_inr}
                onChange={(e) => setEditForm({ ...editForm, monthly_salary_inr: Number(e.target.value) })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <select
                value={editForm.employment_status}
                onChange={(e) => setEditForm({ ...editForm, employment_status: e.target.value as EmploymentStatus })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="active">Active</option>
                <option value="on_leave">On Leave</option>
                <option value="inactive">Inactive</option>
              </select>
              <input
                type="date"
                title="Joining Date"
                value={editForm.joining_date}
                onChange={(e) => setEditForm({ ...editForm, joining_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="text"
                placeholder="Specialization"
                value={editForm.specialization}
                onChange={(e) => setEditForm({ ...editForm, specialization: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <select
                value={editForm.assigned_vehicle_id}
                onChange={(e) => setEditForm({ ...editForm, assigned_vehicle_id: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="">No Primary Vehicle</option>
                {vehicles
                  .filter(
                    (v) =>
                      v.id === editing.assigned_vehicle_id ||
                      !instructors.some((inst) => inst.assigned_vehicle_id === v.id)
                  )
                  .map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.registration_number} — {v.brand} {v.model} ({v.category})
                    </option>
                  ))}
              </select>
              <input
                type="text"
                placeholder="Notes"
                value={editForm.notes}
                onChange={(e) => setEditForm({ ...editForm, notes: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2 dark:border-slate-700 dark:bg-slate-950"
              />
              <div className="flex items-center gap-4 text-sm sm:col-span-2">
                <label className="inline-flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={editForm.car}
                    onChange={(e) => setEditForm({ ...editForm, car: e.target.checked })}
                  />
                  Car Qualified
                </label>
                <label className="inline-flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={editForm.two_wheeler}
                    onChange={(e) => setEditForm({ ...editForm, two_wheeler: e.target.checked })}
                  />
                  Two-Wheeler Qualified
                </label>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                Save Changes
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
