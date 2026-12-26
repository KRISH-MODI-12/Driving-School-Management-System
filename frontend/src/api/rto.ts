import { apiRequest, getStoredTokens } from "./client";
import type { VehicleCategory } from "../types/instructor";
import type { DocumentStatus } from "../types/student";
import type {
  DLApplication,
  DLStatus,
  LLApplication,
  LLStatus,
  LicenceDocument,
  RTODashboard,
  RTOOffice,
  RTOTest,
  RTOTestOutcome,
} from "../types/rto";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

export const rtoApi = {
  dashboard: () => apiRequest<RTODashboard>("/rto/dashboard"),
  listOffices: () => apiRequest<RTOOffice[]>("/rto/offices"),
  createOffice: (payload: {
    rto_code: string;
    name: string;
    address: string;
    city: string;
    state: string;
    contact_phone?: string;
  }) => apiRequest<RTOOffice>("/rto/offices", { method: "POST", body: JSON.stringify(payload) }),
  listLL: () => apiRequest<LLApplication[]>("/rto/ll"),
  createLL: (payload: {
    student_id: number;
    rto_office_id?: number;
    vehicle_categories: VehicleCategory[];
    notes?: string;
  }) => apiRequest<LLApplication>("/rto/ll", { method: "POST", body: JSON.stringify(payload) }),
  updateLL: (
    llId: number,
    payload: Partial<{
      status: LLStatus;
      ll_number: string;
      issue_date: string;
      submission_date: string;
    }>
  ) => apiRequest<LLApplication>(`/rto/ll/${llId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  listDL: () => apiRequest<DLApplication[]>("/rto/dl"),
  createDL: (payload: {
    student_id: number;
    ll_application_id: number;
    vehicle_categories: VehicleCategory[];
  }) => apiRequest<DLApplication>("/rto/dl", { method: "POST", body: JSON.stringify(payload) }),
  updateDL: (
    dlId: number,
    payload: Partial<{ status: DLStatus; dl_number: string; issue_date: string }>
  ) => apiRequest<DLApplication>(`/rto/dl/${dlId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  listTests: () => apiRequest<RTOTest[]>("/rto/tests"),
  scheduleTest: (payload: {
    student_id: number;
    ll_application_id: number;
    dl_application_id?: number;
    rto_office_id: number;
    test_type: "two_wheeler" | "four_wheeler";
    vehicle_category: VehicleCategory;
    test_date: string;
  }) => apiRequest<RTOTest>("/rto/tests", { method: "POST", body: JSON.stringify(payload) }),
  recordOutcome: (testId: number, outcome: RTOTestOutcome, instructor_notes?: string) =>
    apiRequest<RTOTest>(`/rto/tests/${testId}/outcome`, {
      method: "PATCH",
      body: JSON.stringify({ outcome, instructor_notes }),
    }),
  scheduleRetest: (testId: number, test_date: string) =>
    apiRequest<RTOTest>(`/rto/tests/${testId}/retest`, {
      method: "POST",
      body: JSON.stringify({ test_date }),
    }),
  listDocuments: () => apiRequest<LicenceDocument[]>("/rto/documents"),
  verifyDocument: (docId: number, status: DocumentStatus) =>
    apiRequest<LicenceDocument>(`/rto/documents/${docId}/verify`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  downloadDocument: async (docId: number, filename: string) => {
    const { accessToken } = getStoredTokens();
    const res = await fetch(`${API_BASE}/rto/documents/${docId}/download`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    });
    if (!res.ok) throw new Error("Failed to download document.");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },
  createGovtFeeInvoice: (payload: {
    student_id: number;
    fee_category: "ll_fee" | "dl_fee" | "rto_test_fee" | "retest_fee" | "other_govt_fee";
    amount: string;
    description: string;
    ll_application_id?: number;
    dl_application_id?: number;
    rto_test_id?: number;
  }) => apiRequest("/rto/govt-fees", { method: "POST", body: JSON.stringify(payload) }),
};
