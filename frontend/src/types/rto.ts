import type { VehicleCategory } from "./instructor";
import type { DocumentStatus } from "./student";

export type LLStatus =
  | "draft"
  | "documents_pending"
  | "ready_for_submission"
  | "submitted"
  | "under_review"
  | "approved"
  | "rejected"
  | "issued"
  | "expired";

export type DLStatus =
  | "draft"
  | "documents_pending"
  | "ready_for_submission"
  | "submitted"
  | "under_review"
  | "approved"
  | "rejected"
  | "issued";

export type RTOTestOutcome = "pending" | "passed" | "failed" | "cancelled" | "rescheduled";

export interface RTOOffice {
  id: number;
  rto_code: string;
  name: string;
  address: string;
  city: string;
  state: string;
  contact_phone: string | null;
  contact_email: string | null;
  is_active: boolean;
  created_at: string;
}

export interface LLApplication {
  id: number;
  application_ref: string;
  student_id: number;
  student_name: string | null;
  student_code: string | null;
  rto_office_id: number | null;
  rto_office_name: string | null;
  vehicle_categories: VehicleCategory[];
  status: LLStatus;
  submission_date: string | null;
  ll_number: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  earliest_dl_test_date: string | null;
  govt_fee_invoice_id: number | null;
  notes: string | null;
  created_at: string;
}

export interface DLApplication {
  id: number;
  application_ref: string;
  student_id: number;
  student_name: string | null;
  student_code: string | null;
  ll_application_id: number;
  ll_number: string | null;
  rto_office_id: number | null;
  rto_office_name: string | null;
  vehicle_categories: VehicleCategory[];
  status: DLStatus;
  submission_date: string | null;
  dl_number: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  govt_fee_invoice_id: number | null;
  notes: string | null;
  created_at: string;
}

export interface LicenceDocument {
  id: number;
  student_id: number;
  ll_application_id: number | null;
  dl_application_id: number | null;
  doc_type: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  expiry_date: string | null;
  status: DocumentStatus;
  rejection_reason: string | null;
  created_at: string;
}

export interface RTOTest {
  id: number;
  booking_ref: string;
  student_id: number;
  student_name: string | null;
  student_code: string | null;
  ll_application_id: number;
  dl_application_id: number | null;
  rto_office_id: number;
  rto_office_name: string | null;
  test_type: string;
  vehicle_category: VehicleCategory;
  assigned_vehicle_id: number | null;
  test_date: string;
  test_time: string | null;
  attempt_number: number;
  rescheduled_from_test_id: number | null;
  outcome: RTOTestOutcome;
  instructor_notes: string | null;
  preparation_notes: string | null;
  govt_fee_invoice_id: number | null;
  created_at: string;
}

export interface RTODashboard {
  total_ll_applications: number;
  pending_ll_applications: number;
  submitted_ll_applications: number;
  issued_lls: number;
  pending_dl_applications: number;
  upcoming_rto_tests: number;
  failed_tests_followup: number;
  expiring_lls: LLApplication[];
  recent_completed_applications: DLApplication[];
}
