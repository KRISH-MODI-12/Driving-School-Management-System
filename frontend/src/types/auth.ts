export type UserRole = "admin" | "instructor" | "student";

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface CourseSummary {
  code: string;
  name: string;
  fee_inr: number;
  lessons: number;
  duration_minutes: number;
  includes_rto: boolean;
}

export interface AuditEventSummary {
  id: number;
  action: string;
  resource_type: string;
  created_at: string;
}

export interface AdminDashboardData {
  welcome_name: string;
  role: UserRole;
  metrics: {
    total_users: number;
    registered_students: number;
    active_students?: number;
    open_enquiries?: number;
    registered_instructors: number;
    active_courses?: number;
    inactive_courses?: number;
    active_enrollments?: number;
    expired_enrollments?: number;
    total_revenue_inr?: number;
    pending_payments_inr?: number;
    monthly_learner_target: number;
    dual_control_cars: number;
    training_scooters: number;
    instructor_capacity: number;
  };
  courses: CourseSummary[];
  recent_audit_events: AuditEventSummary[];
}

export type { LiveInstructorDashboardData as InstructorDashboardData } from "./instructor";

export interface StudentDashboardData {
  welcome_name: string;
  role: UserRole;
  student_id?: number | null;
  metrics: {
    enrolled_course: string;
    lessons_completed: number;
    upcoming_bookings: number;
    rto_status: string;
  };
  available_courses: CourseSummary[];
}

export interface BackupEntry {
  filename: string;
  size_bytes: number;
  modified_at?: string;
  created_at?: string;
}
