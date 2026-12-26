import { apiRequest, getStoredTokens } from "./client";
import type { VehicleCategory } from "../types/instructor";
import type {
  FleetDashboard,
  FuelType,
  MaintenanceStatus,
  MaintenanceType,
  PaginatedVehicles,
  TransmissionType,
  Vehicle,
  VehicleAssignment,
  VehicleDetail,
  VehicleDocument,
  VehicleFuelExpense,
  VehicleMaintenance,
  VehicleStatus,
} from "../types/vehicle";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

export const vehiclesApi = {
  fleetDashboard: () => apiRequest<FleetDashboard>("/vehicles/fleet-dashboard"),
  list: (params: {
    search?: string;
    status?: VehicleStatus | "";
    category?: VehicleCategory | "";
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    if (params.category) qs.set("category", params.category);
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return apiRequest<PaginatedVehicles>(`/vehicles?${qs.toString()}`);
  },
  create: (payload: {
    registration_number: string;
    brand: string;
    model: string;
    manufacturing_year: number;
    category: VehicleCategory;
    transmission_type: TransmissionType;
    fuel_type: FuelType;
    seating_capacity: number;
    is_dual_control: boolean;
    odometer_km: number;
    notes?: string;
  }) => apiRequest<Vehicle>("/vehicles", { method: "POST", body: JSON.stringify(payload) }),
  getDetail: (vehicleId: number) => apiRequest<VehicleDetail>(`/vehicles/${vehicleId}`),
  update: (
    vehicleId: number,
    payload: Partial<{
      brand: string;
      model: string;
      odometer_km: number;
      status: VehicleStatus;
      is_dual_control: boolean;
      notes: string;
    }>
  ) => apiRequest<Vehicle>(`/vehicles/${vehicleId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  addDocument: async (
    vehicleId: number,
    payload: {
      doc_type: string;
      document_number?: string;
      issue_date?: string;
      expiry_date?: string;
      file?: File | null;
    }
  ): Promise<VehicleDocument> => {
    const form = new FormData();
    form.append("doc_type", payload.doc_type);
    if (payload.document_number) form.append("document_number", payload.document_number);
    if (payload.issue_date) form.append("issue_date", payload.issue_date);
    if (payload.expiry_date) form.append("expiry_date", payload.expiry_date);
    if (payload.file) form.append("file", payload.file);

    const { accessToken } = getStoredTokens();
    const res = await fetch(`${API_BASE}/vehicles/${vehicleId}/documents`, {
      method: "POST",
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      body: form,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(typeof err.detail === "string" ? err.detail : "Failed to save document.");
    }
    return (await res.json()) as VehicleDocument;
  },
  downloadDocument: async (vehicleId: number, docId: number, filename: string): Promise<void> => {
    const { accessToken } = getStoredTokens();
    const res = await fetch(`${API_BASE}/vehicles/${vehicleId}/documents/${docId}/download`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
    });
    if (!res.ok) throw new Error("Failed to download vehicle document.");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },
  addMaintenance: (
    vehicleId: number,
    payload: {
      maintenance_type: MaintenanceType;
      status: MaintenanceStatus;
      service_date: string;
      odometer_km: number;
      description: string;
      workshop?: string;
      cost_inr: number;
      next_service_due_date?: string;
      next_service_due_km?: number;
    }
  ) =>
    apiRequest<VehicleMaintenance>(`/vehicles/${vehicleId}/maintenance`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateMaintenance: (maintenanceId: number, payload: { status: MaintenanceStatus }) =>
    apiRequest<VehicleMaintenance>(`/vehicles/maintenance/${maintenanceId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  assignInstructor: (vehicleId: number, payload: { instructor_id: number; notes?: string }) =>
    apiRequest<VehicleAssignment>(`/vehicles/${vehicleId}/assignments`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  endAssignment: (assignmentId: number) =>
    apiRequest<VehicleAssignment>(`/vehicles/assignments/${assignmentId}/end`, {
      method: "PATCH",
    }),
  addFuelExpense: (
    vehicleId: number,
    payload: {
      expense_date: string;
      quantity_liters: number;
      amount_inr: number;
      odometer_km: number;
      notes?: string;
    }
  ) =>
    apiRequest<VehicleFuelExpense>(`/vehicles/${vehicleId}/fuel`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
