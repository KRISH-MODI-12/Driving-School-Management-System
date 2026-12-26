import { apiRequest } from "./client";
import type {
  BusinessAssistantResponse,
  DTCStatus,
  DiagnosticCode,
  IntelligenceDashboard,
  MaintenanceAlert,
  TelemetrySnapshot,
} from "../types/intelligence";

export const intelligenceApi = {
  dashboard: () => apiRequest<IntelligenceDashboard>("/intelligence/dashboard"),
  mockObdRead: (vehicleId: number) =>
    apiRequest<TelemetrySnapshot>(`/intelligence/vehicles/${vehicleId}/obd-mock-read`, {
      method: "POST",
    }),
  updateDtc: (dtcId: number, status: DTCStatus, technician_notes?: string) =>
    apiRequest<DiagnosticCode>(`/intelligence/dtcs/${dtcId}`, {
      method: "PATCH",
      body: JSON.stringify({ status, technician_notes }),
    }),
  acknowledgeAlert: (alertId: number) =>
    apiRequest<MaintenanceAlert>(`/intelligence/alerts/${alertId}/acknowledge`, {
      method: "PATCH",
    }),
  queryAssistant: (question: string) =>
    apiRequest<BusinessAssistantResponse>("/intelligence/assistant/query", {
      method: "POST",
      body: JSON.stringify({ question, confirm_action: false }),
    }),
};
