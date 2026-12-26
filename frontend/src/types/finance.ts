export type InvoiceStatus =
  | "draft"
  | "issued"
  | "partially_paid"
  | "paid"
  | "overdue"
  | "cancelled";

export type InvoiceItemType =
  | "tuition"
  | "additional_lesson"
  | "govt_fee"
  | "other_charge"
  | "cancellation_fee"
  | "discount";

export type PaymentMethod = "cash" | "upi" | "bank_transfer" | "card" | "other";
export type PaymentStatus = "pending" | "successful" | "failed" | "refunded";
export type AdjustmentType = "cancellation_charge" | "credit_note" | "fee_waiver" | "other";
export type SkillRating = "not_started" | "learning" | "needs_practice" | "competent";

export interface InvoiceItem {
  id: number;
  item_type: InvoiceItemType;
  description: string;
  quantity: number;
  unit_price: string;
  tax_rate_percent: string;
  tax_amount: string;
  line_total: string;
}

export interface PaymentRecord {
  id: number;
  receipt_number: string;
  invoice_id: number;
  student_id: number;
  amount: string;
  payment_method: PaymentMethod;
  status: PaymentStatus;
  reference_number: string | null;
  payment_date: string;
  notes: string | null;
  created_at: string;
}

export interface FinancialAdjustment {
  id: number;
  invoice_id: number;
  booking_id: number | null;
  adjustment_type: AdjustmentType;
  amount: string;
  reason: string;
  created_at: string;
}

export interface Invoice {
  id: number;
  invoice_number: string;
  student_id: number;
  student_name: string | null;
  student_code: string | null;
  enrollment_id: number | null;
  invoice_date: string;
  due_date: string | null;
  status: InvoiceStatus;
  subtotal_tuition: string;
  gst_total: string;
  govt_fee_total: string;
  discount_total: string;
  adjustment_total: string;
  total_amount: string;
  amount_paid: string;
  balance_due: string;
  notes: string | null;
  items: InvoiceItem[];
  payments: PaymentRecord[];
  adjustments: FinancialAdjustment[];
  created_at: string;
}

export interface FinanceDashboard {
  total_revenue_collected: string;
  outstanding_receivables: string;
  total_refunds: string;
  total_invoices: number;
  paid_invoices: number;
  partially_paid_invoices: number;
  overdue_invoices: number;
  course_wise_revenue: { course: string; revenue: string }[];
  monthly_revenue: { month: string; revenue: string }[];
  payment_method_summary: { method: string; amount: string }[];
  student_outstanding: {
    student_id: number;
    student_name: string;
    student_code: string;
    outstanding: string;
  }[];
}

export interface SkillAssessment {
  id: number;
  student_id: number;
  booking_id: number | null;
  instructor_id: number | null;
  instructor_name: string | null;
  skill_name: string;
  rating: SkillRating;
  notes: string | null;
  recommendation: string | null;
  assessed_at: string;
}

export interface TheoryTest {
  id: number;
  student_id: number;
  test_date: string;
  question_count: number;
  correct_answers: number;
  score_percent: string;
  passing_threshold_percent: string;
  passed: boolean;
  attempt_number: number;
  notes: string | null;
  created_at: string;
}

export interface StudentProgressSummary {
  student_id: number;
  student_name: string;
  student_code: string;
  standard_skills: string[];
  latest_skills: Record<string, SkillAssessment>;
  assessment_history: SkillAssessment[];
  theory_tests: TheoryTest[];
  completed_lessons: {
    booking_id: number;
    booking_code: string;
    course_name: string;
    instructor_name: string;
    vehicle_reg: string;
    start_time: string;
    duration_minutes: number;
    lesson_outcome: string | null;
    instructor_notes: string | null;
    attendance_marked: boolean;
  }[];
}
