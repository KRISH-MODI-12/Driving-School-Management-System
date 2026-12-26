import { apiFetchRaw, apiRequest } from "./client";
import type {
  Course,
  DocumentStatus,
  Enquiry,
  EnquiryStatus,
  Enrollment,
  EnrollmentStatus,
  PaginatedEnquiries,
  PaginatedStudents,
  Student,
  StudentDocument,
  StudentProfile,
  StudentStatus,
} from "../types/student";

export const coursesApi = {
  list: () => apiRequest<Course[]>("/courses"),
};

export const studentsApi = {
  list: (params: {
    search?: string;
    status?: StudentStatus | "";
    course_id?: number;
    instructor_id?: number;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    if (params.course_id) qs.set("course_id", String(params.course_id));
    if (params.instructor_id) qs.set("instructor_id", String(params.instructor_id));
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return apiRequest<PaginatedStudents>(`/students?${qs.toString()}`);
  },
  create: (payload: {
    full_name: string;
    email: string;
    phone: string;
    date_of_birth?: string;
    address?: string;
    emergency_contact_name: string;
    emergency_contact_phone: string;
    emergency_contact_relation?: string;
    notes?: string;
  }) => apiRequest<Student>("/students", { method: "POST", body: JSON.stringify(payload) }),
  getProfile: (studentId: number) => apiRequest<StudentProfile>(`/students/${studentId}`),
  getMyProfile: () => apiRequest<StudentProfile>("/students/me"),
  updateMe: (payload: {
    phone?: string;
    date_of_birth?: string;
    address?: string;
    emergency_contact_name?: string;
    emergency_contact_phone?: string;
    emergency_contact_relation?: string;
  }) => apiRequest<Student>("/students/me", { method: "PATCH", body: JSON.stringify(payload) }),
  update: (
    studentId: number,
    payload: Partial<{
      full_name: string;
      email: string;
      phone: string;
      address: string;
      emergency_contact_name: string;
      emergency_contact_phone: string;
      emergency_contact_relation: string;
      status: StudentStatus;
      notes: string;
    }>
  ) => apiRequest<Student>(`/students/${studentId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  enroll: (studentId: number, payload: { course_id: number; extra_lessons?: number; notes?: string }) =>
    apiRequest<Enrollment>(`/students/${studentId}/enrollments`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateEnrollment: (
    enrollmentId: number,
    payload: { status?: EnrollmentStatus; extra_lessons?: number; notes?: string }
  ) =>
    apiRequest<Enrollment>(`/students/enrollments/${enrollmentId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listMyDocuments: () => apiRequest<StudentDocument[]>("/students/me/documents"),
  listDocumentQueue: (status?: DocumentStatus | "") =>
    apiRequest<
      {
        id: number;
        student_id: number;
        student_code: string;
        student_name: string;
        doc_type: string;
        original_filename: string;
        content_type: string;
        file_size_bytes: number;
        expiry_date: string | null;
        status: DocumentStatus;
        rejection_reason: string | null;
        created_at: string;
      }[]
    >(`/students/documents/queue${status ? `?status=${status}` : ""}`),
  uploadDocument: async (
    studentId: number,
    payload: { doc_type: string; expiry_date?: string; file: File }
  ): Promise<StudentDocument> => {
    const form = new FormData();
    form.append("doc_type", payload.doc_type);
    if (payload.expiry_date) form.append("expiry_date", payload.expiry_date);
    form.append("file", payload.file);

    return apiRequest<StudentDocument>(`/students/${studentId}/documents`, {
      method: "POST",
      body: form,
    });
  },
  verifyDocument: (
    studentId: number,
    docId: number,
    payload: { status: DocumentStatus; rejection_reason?: string }
  ) =>
    apiRequest<StudentDocument>(`/students/${studentId}/documents/${docId}/verify`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  fetchQrSvg: async (studentId: number): Promise<string> => {
    const res = await apiFetchRaw(`/students/${studentId}/qr`);
    return await res.text();
  },
  downloadDocument: async (studentId: number, docId: number, filename: string): Promise<void> => {
    const res = await apiFetchRaw(`/students/${studentId}/documents/${docId}/download`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },
};

export const enquiriesApi = {
  list: (params: { search?: string; status?: EnquiryStatus | ""; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return apiRequest<PaginatedEnquiries>(`/enquiries?${qs.toString()}`);
  },
  create: (payload: {
    full_name: string;
    email?: string;
    phone: string;
    interested_course_id?: number;
    follow_up_date?: string;
    source?: string;
    notes?: string;
  }) => apiRequest<Enquiry>("/enquiries", { method: "POST", body: JSON.stringify(payload) }),
  update: (
    enquiryId: number,
    payload: {
      status?: EnquiryStatus;
      interested_course_id?: number;
      follow_up_date?: string;
      notes?: string;
    }
  ) => apiRequest<Enquiry>(`/enquiries/${enquiryId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  convert: (
    enquiryId: number,
    payload: {
      email: string;
      emergency_contact_name: string;
      emergency_contact_phone: string;
      emergency_contact_relation?: string;
      course_id?: number;
    }
  ) =>
    apiRequest<Student>(`/enquiries/${enquiryId}/convert`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
