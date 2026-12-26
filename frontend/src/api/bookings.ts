import { apiRequest } from "./client";
import type {
  Booking,
  BookingStatus,
  NotificationItem,
  PaginatedBookings,
} from "../types/booking";

export const bookingsApi = {
  list: (params: {
    student_id?: number;
    instructor_id?: number;
    vehicle_id?: number;
    status?: BookingStatus | "";
    date_from?: string;
    date_to?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.student_id) qs.set("student_id", String(params.student_id));
    if (params.instructor_id) qs.set("instructor_id", String(params.instructor_id));
    if (params.vehicle_id) qs.set("vehicle_id", String(params.vehicle_id));
    if (params.status) qs.set("status", params.status);
    if (params.date_from) qs.set("date_from", params.date_from);
    if (params.date_to) qs.set("date_to", params.date_to);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return apiRequest<PaginatedBookings>(`/bookings?${qs.toString()}`);
  },
  create: (payload: {
    student_id: number;
    enrollment_id: number;
    instructor_id: number;
    vehicle_id: number;
    start_time: string;
    duration_minutes?: number;
    notes?: string;
  }) => apiRequest<Booking>("/bookings", { method: "POST", body: JSON.stringify(payload) }),
  reschedule: (
    bookingId: number,
    payload: {
      start_time: string;
      duration_minutes?: number;
      instructor_id?: number;
      vehicle_id?: number;
      notes?: string;
    }
  ) =>
    apiRequest<Booking>(`/bookings/${bookingId}/reschedule`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cancel: (bookingId: number, reason: string) =>
    apiRequest<Booking>(`/bookings/${bookingId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  updateStatus: (bookingId: number, status: BookingStatus, notes?: string) =>
    apiRequest<Booking>(`/bookings/${bookingId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes }),
    }),
  complete: (
    bookingId: number,
    payload: { attendance_marked: boolean; instructor_notes?: string; lesson_outcome: string }
  ) =>
    apiRequest<Booking>(`/bookings/${bookingId}/complete`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  notifications: () => apiRequest<NotificationItem[]>("/bookings/notifications/me"),
};
