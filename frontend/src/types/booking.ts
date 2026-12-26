export type BookingStatus =
  | "scheduled"
  | "confirmed"
  | "in_progress"
  | "completed"
  | "cancelled"
  | "no_show";

export interface DrivingSession {
  id: number;
  booking_id: number;
  actual_start_at: string | null;
  actual_end_at: string | null;
  attendance_marked: boolean;
  instructor_notes: string | null;
  lesson_outcome: string | null;
}

export interface Booking {
  id: number;
  booking_code: string;
  student_id: number;
  student_name: string | null;
  student_code: string | null;
  enrollment_id: number;
  course_id: number;
  course_name: string | null;
  instructor_id: number;
  instructor_name: string | null;
  instructor_code: string | null;
  vehicle_id: number;
  vehicle_reg: string | null;
  vehicle_label: string | null;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  status: BookingStatus;
  notes: string | null;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  cancelled_within_cutoff: boolean | null;
  session: DrivingSession | null;
  created_at: string;
}

export interface PaginatedBookings {
  items: Booking[];
  total: number;
  page: number;
  page_size: number;
}

export interface NotificationItem {
  id: number;
  event_type: string;
  channel: string;
  subject: string;
  message: string;
  booking_id: number | null;
  status: string;
  created_at: string;
}
