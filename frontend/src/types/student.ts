export type StudentStatus = "active" | "completed" | "inactive";
export type EnquiryStatus = "new" | "contacted" | "follow_up" | "converted" | "closed";
export type EnrollmentStatus = "active" | "completed" | "cancelled" | "on_hold";
export type DocumentStatus = "pending" | "verified" | "rejected";

export interface Course {
  id: number;
  code: string;
  name: string;
  vehicle_type: "two_wheeler" | "car";
  base_fee_inr: number;
  lessons_count: number;
  lesson_duration_minutes: number;
  includes_rto: boolean;
  is_active: boolean;
  description: string | null;
}

export interface Student {
  id: number;
  user_id: number | null;
  student_code: string;
  qr_token: string;
  full_name: string;
  email: string;
  phone: string;
  date_of_birth: string | null;
  address: string | null;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  emergency_contact_relation: string | null;
  status: StudentStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
  enrolled_course?: string | null;
  assigned_instructor?: string | null;
  enrolled_at?: string | null;
  payment_status?: string | null;
  attendance_rate?: string | null;
  learning_progress_percent?: number | null;
  licence_status?: string | null;
  is_demo?: boolean;
}

export interface PaginatedStudents {
  items: Student[];
  total: number;
  page: number;
  page_size: number;
}

export interface Enrollment {
  id: number;
  student_id: number;
  course_id: number;
  course_name: string | null;
  course_code: string | null;
  status: EnrollmentStatus;
  extra_lessons: number;
  total_lessons_allocated: number;
  lessons_completed: number;
  fee_snapshot_inr: number;
  amount_paid_inr: number;
  enrolled_at: string;
  completed_at: string | null;
  notes: string | null;
}

export interface StudentDocument {
  id: number;
  student_id: number;
  doc_type: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  status: DocumentStatus;
  expiry_date: string | null;
  verified_by_user_id: number | null;
  verified_at: string | null;
  rejection_reason: string | null;
  created_at: string;
}

export interface StudentProfile {
  student: Student;
  enrollments: Enrollment[];
  documents: StudentDocument[];
  payment_summary: {
    total_fee_inr: number;
    total_paid_inr: number;
    outstanding_inr: number;
  };
  attendance_summary: {
    total_lessons_allocated: number;
    lessons_completed: number;
    completion_percent: number;
  };
  lesson_history: Record<string, unknown>[];
}

export interface Enquiry {
  id: number;
  full_name: string;
  email: string | null;
  phone: string;
  interested_course_id: number | null;
  interested_course_name: string | null;
  status: EnquiryStatus;
  follow_up_date: string | null;
  source: string | null;
  notes: string | null;
  converted_student_id: number | null;
  converted_at: string | null;
  created_at: string;
}

export interface PaginatedEnquiries {
  items: Enquiry[];
  total: number;
  page: number;
  page_size: number;
}
