import { apiRequest } from "./client";

export interface ManagedCourse {
  id: number;
  code: string;
  name: string;
  vehicle_type: "car" | "two_wheeler";
  base_fee_inr: number;
  lessons_count: number;
  lesson_duration_minutes: number;
  includes_rto: boolean;
  validity_days: number;
  is_active: boolean;
  description: string | null;
}

export interface StudentEnrollment {
  id: number;
  course_id: number;
  course_code: string;
  course_name: string;
  vehicle_type: string;
  includes_rto: boolean;
  status: string;
  total_lessons_allocated: number;
  lessons_completed: number;
  extra_lessons: number;
  fee_snapshot_inr: number;
  amount_paid_inr: number;
  enrolled_at: string;
  expires_at: string | null;
  is_expired: boolean;
}

export interface AnnouncementItem {
  id: number;
  title: string;
  body: string;
  audience: "all" | "student" | "instructor";
  is_active: boolean;
  created_at: string;
}

export interface AIReportData {
  student_id: number;
  student_code?: string;
  student_name: string;
  is_simulated_demo?: boolean;
  overall_driving_score: number;
  driving_accuracy_pct: number | null;
  safety_score: number | null;
  trend_status: string;
  trend_delta: number;
  needs_additional_training: boolean;
  repeated_mistakes: { mistake_type: string; count: number; severity?: string }[];
  weekly_progress: {
    period: string;
    avg_score: number;
    accuracy_pct?: number;
    safety_score?: number;
    samples: number;
  }[];
  monthly_progress: { period: string; avg_score: number; samples: number }[];
  ai_vs_instructor: {
    ai_simulator_avg: number | null;
    theory_test_avg: number | null;
    instructor_practical_avg: number | null;
    cv_analyses_count: number;
    latest_cv_summary: {
      seatbelt: string;
      head_orientation: string;
      hand_position: string;
      posture: string;
    } | null;
    latest_instructor_remarks: string | null;
    latest_assessment_date?: string | null;
    latest_instructor_name?: string | null;
    areas_requiring_improvement?: string[];
  };
  recommendations: string[];
  data_grounding_note: string;
}

export const ecosystemApi = {
  // Courses (Admin)
  manageCourses: () => apiRequest<ManagedCourse[]>("/courses/manage"),
  createCourse: (payload: {
    code: string;
    name: string;
    vehicle_type: "car" | "two_wheeler";
    base_fee_inr: number;
    lessons_count: number;
    lesson_duration_minutes: number;
    includes_rto: boolean;
    validity_days: number;
    description?: string;
  }) => apiRequest<ManagedCourse>("/courses", { method: "POST", body: JSON.stringify(payload) }),
  updateCourse: (id: number, payload: Partial<ManagedCourse>) =>
    apiRequest<ManagedCourse>(`/courses/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteOrDeactivateCourse: (id: number) =>
    apiRequest<{ id: number; result: string }>(`/courses/${id}`, { method: "DELETE" }),

  // Courses (Student)
  myEnrollments: () => apiRequest<StudentEnrollment[]>("/courses/my-enrollments"),
  enrollCourse: (courseId: number) =>
    apiRequest<StudentEnrollment>(`/courses/${courseId}/enroll`, { method: "POST" }),
  renewEnrollment: (enrollmentId: number) =>
    apiRequest<StudentEnrollment>(`/courses/enrollments/${enrollmentId}/renew`, { method: "POST" }),
  upgradeEnrollment: (enrollmentId: number, targetCourseId: number) =>
    apiRequest<StudentEnrollment>(`/courses/enrollments/${enrollmentId}/upgrade`, {
      method: "POST",
      body: JSON.stringify({ target_course_id: targetCourseId }),
    }),

  // Announcements
  listAnnouncements: (audience?: "student" | "instructor", includeInactive = false) =>
    includeInactive
      ? apiRequest<AnnouncementItem[]>("/announcements/admin")
      : apiRequest<AnnouncementItem[]>(
          `/announcements${audience ? `?audience=${audience}` : ""}`
        ),
  createAnnouncement: (payload: { title: string; body: string; audience: "all" | "student" | "instructor" }) =>
    apiRequest<AnnouncementItem>("/announcements", { method: "POST", body: JSON.stringify(payload) }),
  updateAnnouncement: (id: number, payload: Partial<AnnouncementItem>) =>
    apiRequest<AnnouncementItem>(`/announcements/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteAnnouncement: (id: number) =>
    apiRequest<{ id: number; deleted: boolean }>(`/announcements/${id}`, { method: "DELETE" }),

  // AI Performance Reports
  myAiReport: () => apiRequest<AIReportData>("/learning/ai-report"),
  studentAiReport: (studentId: number) =>
    apiRequest<AIReportData>(`/learning/ai-report/student/${studentId}`),
};
