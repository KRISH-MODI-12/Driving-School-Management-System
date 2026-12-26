export type EmploymentStatus = "active" | "on_leave" | "inactive";
export type LeaveStatus = "pending" | "approved" | "rejected";
export type AttendanceStatus = "present" | "half_day" | "absent" | "on_leave";
export type SalaryStatus = "pending" | "paid";
export type VehicleCategory = "car" | "two_wheeler";

export interface Instructor {
  id: number;
  user_id: number | null;
  instructor_code: string;
  full_name: string;
  email: string;
  phone: string;
  licence_number: string;
  licence_expiry: string;
  qualified_vehicles: VehicleCategory[];
  monthly_salary_inr: number;
  employment_status: EmploymentStatus;
  joining_date: string | null;
  specialization: string | null;
  notes: string | null;
  assigned_vehicle_id?: number | null;
  assigned_vehicle_label?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedInstructors {
  items: Instructor[];
  total: number;
  page: number;
  page_size: number;
}

export interface AvailabilitySlot {
  id?: number;
  instructor_id?: number;
  day_of_week: number;
  is_working_day: boolean;
  start_time: string | null;
  end_time: string | null;
  break_start: string | null;
  break_end: string | null;
}

export interface InstructorLeave {
  id: number;
  instructor_id: number;
  start_date: string;
  end_date: string;
  reason: string;
  status: LeaveStatus;
  reviewed_by_user_id: number | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface InstructorAttendance {
  id: number;
  instructor_id: number;
  attendance_date: string;
  status: AttendanceStatus;
  check_in_at: string | null;
  check_out_at: string | null;
  notes: string | null;
}

export interface MonthlyAttendanceSummary {
  month: string;
  present_days: number;
  half_days: number;
  absent_days: number;
  leave_days: number;
  total_completed_lessons: number;
  total_teaching_hours: number;
  monthly_completed_lessons: number;
  monthly_teaching_hours: number;
  records: InstructorAttendance[];
}

export interface StudentAssignment {
  id: number;
  student_id: number;
  student_name: string | null;
  student_code: string | null;
  instructor_id: number;
  instructor_name: string | null;
  instructor_code: string | null;
  enrollment_id: number | null;
  vehicle_category: VehicleCategory;
  is_active: boolean;
  assigned_at: string;
  unassigned_at: string | null;
  notes: string | null;
}

export interface SalaryRecord {
  id: number;
  instructor_id: number;
  instructor_name: string | null;
  instructor_code: string | null;
  salary_month: string;
  base_salary_inr: number;
  bonus_inr: number;
  deductions_inr: number;
  net_payable_inr: number;
  status: SalaryStatus;
  payment_reference: string | null;
  paid_at: string | null;
  notes: string | null;
  created_at: string;
}

export interface LiveInstructorDashboardData {
  welcome_name: string;
  role: string;
  instructor: {
    id: number;
    instructor_code: string;
    full_name: string;
    email: string;
    phone: string;
    licence_number: string;
    licence_expiry: string;
    qualified_vehicles: VehicleCategory[];
    employment_status: EmploymentStatus;
    specialization: string | null;
  } | null;
  metrics: {
    assigned_students: number;
    assigned_sessions_today: number;
    pending_lesson_reports: number;
    today_attendance: string;
  };
  assigned_students: {
    assignment_id: number;
    student_id: number;
    student_name: string;
    student_code: string;
    vehicle_category: VehicleCategory;
    assigned_at: string;
  }[];
  weekly_schedule: {
    day_of_week: number;
    is_working_day: boolean;
    start_time: string | null;
    end_time: string | null;
    break_start: string | null;
    break_end: string | null;
  }[];
  today_lessons: Record<string, unknown>[];
  pending_reports: Record<string, unknown>[];
}
