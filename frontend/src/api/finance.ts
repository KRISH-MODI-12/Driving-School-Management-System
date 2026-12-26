import { apiRequest } from "./client";
import type {
  AdjustmentType,
  FinanceDashboard,
  Invoice,
  InvoiceItemType,
  InvoiceStatus,
  PaymentMethod,
  PaymentRecord,
  SkillAssessment,
  SkillRating,
  StudentProgressSummary,
  TheoryTest,
} from "../types/finance";

export const financeApi = {
  dashboard: (params?: { date_from?: string; date_to?: string; course_id?: number }) => {
    const qs = new URLSearchParams();
    if (params?.date_from) qs.set("date_from", params.date_from);
    if (params?.date_to) qs.set("date_to", params.date_to);
    if (params?.course_id) qs.set("course_id", String(params.course_id));
    const q = qs.toString();
    return apiRequest<FinanceDashboard>(`/finance/dashboard${q ? `?${q}` : ""}`);
  },
  listInvoices: (params?: { student_id?: number; status?: InvoiceStatus | "" }) => {
    const qs = new URLSearchParams();
    if (params?.student_id) qs.set("student_id", String(params.student_id));
    if (params?.status) qs.set("status", params.status);
    const q = qs.toString();
    return apiRequest<Invoice[]>(`/finance/invoices${q ? `?${q}` : ""}`);
  },
  createInvoice: (payload: {
    student_id: number;
    enrollment_id?: number;
    due_date?: string;
    notes?: string;
    items: {
      item_type: InvoiceItemType;
      description: string;
      quantity: number;
      unit_price: string;
      tax_rate_percent: string;
    }[];
  }) => apiRequest<Invoice>("/finance/invoices", { method: "POST", body: JSON.stringify(payload) }),
  recordPayment: (payload: {
    invoice_id: number;
    amount: string;
    payment_method: PaymentMethod;
    reference_number?: string;
    notes?: string;
  }) => apiRequest<PaymentRecord>("/finance/payments", { method: "POST", body: JSON.stringify(payload) }),
  applyAdjustment: (payload: {
    invoice_id: number;
    adjustment_type: AdjustmentType;
    amount: string;
    reason: string;
  }) => apiRequest("/finance/adjustments", { method: "POST", body: JSON.stringify(payload) }),
  purchaseAdditionalLessons: (payload: {
    student_id: number;
    enrollment_id: number;
    lessons_count: number;
    price_per_lesson: string;
    create_invoice: boolean;
  }) =>
    apiRequest("/finance/additional-lessons", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export const progressApi = {
  getStudentProgress: (studentId: number) =>
    apiRequest<StudentProgressSummary>(`/progress/students/${studentId}`),
  recordAssessment: (payload: {
    student_id: number;
    skill_name: string;
    rating: SkillRating;
    notes?: string;
    recommendation?: string;
  }) =>
    apiRequest<SkillAssessment>("/progress/assessments", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  recordTheoryTest: (payload: {
    student_id: number;
    question_count: number;
    correct_answers: number;
    notes?: string;
  }) =>
    apiRequest<TheoryTest>("/progress/theory-tests", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
