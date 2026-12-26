import { apiRequest } from "./client";
import type {
  AttendanceStatus,
  AvailabilitySlot,
  EmploymentStatus,
  Instructor,
  InstructorAttendance,
  InstructorLeave,
  LeaveStatus,
  MonthlyAttendanceSummary,
  PaginatedInstructors,
  SalaryRecord,
  StudentAssignment,
  VehicleCategory,
} from "../types/instructor";

export const instructorsApi = {
  list: (params: {
    search?: string;
    status?: EmploymentStatus | "";
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return apiRequest<PaginatedInstructors>(`/instructors?${qs.toString()}`);
  },
  create: (payload: {
    full_name: string;
    email: string;
    phone: string;
    licence_number: string;
    licence_expiry: string;
    qualified_vehicles: VehicleCategory[];
    monthly_salary_inr: number;
    joining_date?: string;
    specialization?: string;
    notes?: string;
    assigned_vehicle_id?: number;
  }) => apiRequest<Instructor>("/instructors", { method: "POST", body: JSON.stringify(payload) }),
  update: (
    id: number,
    payload: Partial<{
      full_name: string;
      email: string;
      phone: string;
      licence_number: string;
      licence_expiry: string;
      qualified_vehicles: VehicleCategory[];
      monthly_salary_inr: number;
      employment_status: EmploymentStatus;
      joining_date: string;
      specialization: string;
      notes: string;
      assigned_vehicle_id: number | null;
    }>
  ) => apiRequest<Instructor>(`/instructors/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  updateSelf: (id: number, payload: { phone?: string; specialization?: string; notes?: string }) =>
    apiRequest<Instructor>(`/instructors/${id}/self`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getAvailability: (id: number) => apiRequest<AvailabilitySlot[]>(`/instructors/${id}/availability`),
  updateAvailability: (id: number, slots: AvailabilitySlot[]) =>
    apiRequest<AvailabilitySlot[]>(`/instructors/${id}/availability`, {
      method: "PUT",
      body: JSON.stringify(slots),
    }),
  listLeaves: (id: number) => apiRequest<InstructorLeave[]>(`/instructors/${id}/leaves`),
  requestLeave: (id: number, payload: { start_date: string; end_date: string; reason: string }) =>
    apiRequest<InstructorLeave>(`/instructors/${id}/leaves`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  reviewLeave: (leaveId: number, status: LeaveStatus) =>
    apiRequest<InstructorLeave>(`/instructors/leaves/${leaveId}/review`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  checkIn: (id: number) =>
    apiRequest<InstructorAttendance>(`/instructors/${id}/attendance/check-in`, { method: "POST" }),
  checkOut: (id: number) =>
    apiRequest<InstructorAttendance>(`/instructors/${id}/attendance/check-out`, { method: "POST" }),
  markAttendance: (id: number, payload: { attendance_date: string; status: AttendanceStatus }) =>
    apiRequest<InstructorAttendance>(`/instructors/${id}/attendance`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getAttendance: (id: number, month?: string) =>
    apiRequest<MonthlyAttendanceSummary>(
      `/instructors/${id}/attendance${month ? `?month=${month}` : ""}`
    ),
  assignStudent: (
    instructorId: number,
    payload: { student_id: number; vehicle_category: VehicleCategory; notes?: string }
  ) =>
    apiRequest<StudentAssignment>(`/instructors/${instructorId}/assign-student`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAssignedStudents: (instructorId: number, activeOnly = true) =>
    apiRequest<StudentAssignment[]>(`/instructors/${instructorId}/students?active_only=${activeOnly}`),
  listSalaries: (instructorId: number) =>
    apiRequest<SalaryRecord[]>(`/instructors/${instructorId}/salaries`),
  createSalary: (
    instructorId: number,
    payload: { salary_month: string; bonus_inr?: number; deductions_inr?: number; notes?: string }
  ) =>
    apiRequest<SalaryRecord>(`/instructors/${instructorId}/salaries`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  paySalary: (salaryId: number, payment_reference: string) =>
    apiRequest<SalaryRecord>(`/instructors/salaries/${salaryId}/pay`, {
      method: "PATCH",
      body: JSON.stringify({ payment_reference }),
    }),
};
