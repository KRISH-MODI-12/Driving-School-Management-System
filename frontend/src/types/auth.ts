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
  assigned_instructor?: {
    name: string;
    code: string;
    specialization: string | null;
    vehicle_category: string;
  } | null;
  metrics: {
    enrolled_course: string;
    lessons_completed: number;
    lessons_allocated?: number;
    practical_driving_hours?: number;
    upcoming_bookings: number;
    rto_status: string;
  };
  attendance_history?: {
    booking_code: string;
    course_name: string;
    date: string;
    duration_minutes: number;
    status: string;
  }[];
  skill_assessments?: {
    skill_name: string;
    rating: string;
    score_percent: number;
    assessed_at: string;
  }[];
  learning_progress_trend?: {
    label: string;
    score_percent: number;
  }[];
  available_courses: CourseSummary[];
}

export interface BackupEntry {
  filename: string;
  size_bytes: number;
  modified_at?: string;
  created_at?: string;
}

export type AnalyticsRange = "7d" | "30d" | "6m" | "1y";

export interface EnrollmentTrendPoint {
  period: string;
  label: string;
  count: number;
}

export interface CourseDistributionPoint {
  course_name: string;
  count: number;
  percentage: number;
}

export interface ProgressStagePoint {
  stage: "Not Started" | "Beginner" | "Intermediate" | "Advanced" | "Completed" | string;
  count: number;
}

export interface RevenueTrendPoint {
  period: string;
  label: string;
  revenue_inr: number;
}

export interface InstructorPerformancePoint {
  instructor_name: string;
  instructor_code: string;
  completed_lessons: number;
  assessments_logged: number;
  avg_skill_score: number;
}

export interface AdminAnalyticsData {
  range: AnalyticsRange;
  granularity: "day" | "month";
  enrollment_trend: EnrollmentTrendPoint[];
  course_distribution: CourseDistributionPoint[];
  progress_overview: ProgressStagePoint[];
  revenue_trend: RevenueTrendPoint[];
  instructor_performance: InstructorPerformancePoint[];
}

export interface DrivingHoursPoint {
  period: string;
  label: string;
  hours: number;
}

export interface PerformanceImprovementPoint {
  period: string;
  label: string;
  avg_score: number | null;
  assessments_count: number;
}

export interface LessonStatusPoint {
  status: string;
  count: number;
  percentage: number;
}

export interface InstructorAnalyticsData {
  range: AnalyticsRange;
  granularity: "day" | "month";
  linked: boolean;
  assigned_students_count: number;
  student_progress: ProgressStagePoint[];
  weekly_driving_hours: DrivingHoursPoint[];
  performance_improvement: PerformanceImprovementPoint[];
  lesson_status_distribution: LessonStatusPoint[];
}

export interface StudentPortalFullData {
  linked: boolean;
  profile: {
    id: number;
    student_code: string;
    full_name: string;
    email: string;
    phone: string;
    date_of_birth: string | null;
    address: string | null;
    emergency_contact_name: string;
    emergency_contact_phone: string;
    emergency_contact_relation: string | null;
    enrollment_date: string;
    status: string;
    qr_token: string;
    is_demo: boolean;
  } | null;
  summary_cards: {
    enrolled_course: string;
    overall_learning_progress_percent: number;
    completed_lessons: number;
    remaining_lessons: number;
    total_practical_hours: number;
    attendance_percent: number;
    upcoming_lesson: {
      booking_code: string;
      start_time: string;
      course_name: string;
      instructor_name: string;
      vehicle_reg: string;
    } | null;
    licence_status: string;
  } | null;
  course_info: {
    enrolled_course: string;
    course_code: string | null;
    course_duration_days: number | null;
    lesson_duration_minutes: number | null;
    lessons_allocated: number;
    lessons_completed: number;
    lessons_remaining: number;
    completion_percent: number;
    course_fee_inr: number;
    amount_paid_inr: number;
    balance_due_inr: number;
    payment_status: string;
    assigned_instructor: {
      name: string;
      code: string;
      specialization: string | null;
      phone: string;
    } | null;
    assigned_vehicle: {
      registration_number: string;
      brand: string;
      model: string;
      category: string;
    } | null;
    start_date: string | null;
    expected_completion_date: string | null;
  } | null;
  learning_analytics: {
    overall_completion_percent: number;
    theory_progress_percent: number;
    practical_progress_percent: number;
    skill_assessment_avg_percent: number;
    weekly_progress_trend: { label: string; score_percent: number }[];
    lesson_comparison: { label: string; count: number }[];
  } | null;
  practical_records: {
    id: number;
    booking_code: string;
    lesson_date: string;
    instructor_name: string;
    vehicle_used: string;
    duration_minutes: number;
    skills_practised: string;
    remarks: string;
    status: string;
  }[];
  weekly_practical_hours: { label: string; hours: number }[];
  skill_assessments: {
    skill_name: string;
    current_rating: string;
    current_score_percent: number;
    previous_rating: string | null;
    previous_score_percent: number | null;
    assessed_at: string;
    feedback: string;
    recommendation: string;
  }[];
  attendance: {
    present_days: number;
    absent_days: number;
    late_arrivals: number;
    rescheduled_count: number;
    attendance_percent: number;
    upcoming_schedule: {
      booking_code: string;
      date: string;
      duration_minutes: number;
      course_name: string;
      instructor_name: string;
      vehicle_reg: string;
      status: string;
    }[];
    previous_history: {
      booking_code: string;
      date: string;
      duration_minutes: number;
      course_name: string;
      status: string;
    }[];
  } | null;
  licence_progress: {
    is_demo: boolean;
    learner_licence: {
      application_ref: string;
      status: string;
      submission_date: string | null;
      vehicle_categories: string[];
      rto_office: string | null;
      ll_number: string | null;
      issue_date: string | null;
      expiry_date: string | null;
    } | null;
    driving_licence: {
      application_ref: string;
      status: string;
      submission_date: string | null;
      dl_number: string | null;
      issue_date: string | null;
      expiry_date: string | null;
    } | null;
    rto_tests: {
      booking_ref: string;
      test_type: string;
      test_date: string;
      outcome: string;
      attempt_number: number;
      rto_office: string | null;
      notes: string | null;
    }[];
  } | null;
  payments_summary: {
    total_fee_inr: number;
    amount_paid_inr: number;
    remaining_balance_inr: number;
    invoices: {
      id: number;
      invoice_number: string;
      invoice_date: string;
      total_amount: number;
      amount_paid: number;
      balance_due: number;
      status: string;
    }[];
    payments: {
      id: number;
      receipt_number: string;
      amount: number;
      payment_method: string;
      payment_date: string;
      status: string;
    }[];
  } | null;
  notifications: {
    id: string;
    kind: string;
    title: string;
    message: string;
    created_at: string;
  }[];
}
