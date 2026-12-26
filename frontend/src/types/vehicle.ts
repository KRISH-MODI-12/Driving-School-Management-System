import type { VehicleCategory } from "./instructor";
import type { DocumentStatus } from "./student";

export type VehicleStatus = "active" | "inactive" | "maintenance" | "unavailable";
export type TransmissionType = "manual" | "automatic";
export type FuelType = "petrol" | "diesel" | "cng" | "electric";
export type MaintenanceType = "routine_service" | "repair" | "damage_report" | "inspection";
export type MaintenanceStatus = "scheduled" | "in_progress" | "completed" | "cancelled";

export interface Vehicle {
  id: number;
  vehicle_code: string;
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
  status: VehicleStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedVehicles {
  items: Vehicle[];
  total: number;
  page: number;
  page_size: number;
}

export interface VehicleDocument {
  id: number;
  vehicle_id: number;
  doc_type: string;
  document_number: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  original_filename: string | null;
  content_type: string | null;
  file_size_bytes: number | null;
  status: DocumentStatus;
  created_at: string;
}

export interface ExpiringVehicleDocument {
  id: number;
  vehicle_id: number;
  vehicle_code: string;
  registration_number: string;
  doc_type: string;
  document_number: string | null;
  expiry_date: string;
  days_remaining: number;
  is_expired: boolean;
}

export interface VehicleMaintenance {
  id: number;
  vehicle_id: number;
  vehicle_code: string | null;
  registration_number: string | null;
  maintenance_type: MaintenanceType;
  status: MaintenanceStatus;
  service_date: string;
  odometer_km: number;
  description: string;
  workshop: string | null;
  cost_inr: number;
  next_service_due_date: string | null;
  next_service_due_km: number | null;
  created_at: string;
}

export interface VehicleAssignment {
  id: number;
  vehicle_id: number;
  vehicle_code: string | null;
  registration_number: string | null;
  instructor_id: number;
  instructor_name: string | null;
  instructor_code: string | null;
  assigned_from: string;
  assigned_until: string | null;
  is_active: boolean;
  notes: string | null;
  created_at: string;
}

export interface VehicleFuelExpense {
  id: number;
  vehicle_id: number;
  expense_date: string;
  quantity_liters: number;
  amount_inr: number;
  odometer_km: number;
  notes: string | null;
  created_at: string;
}

export interface VehicleExpenseSummary {
  vehicle_id: number;
  total_fuel_liters: number;
  total_fuel_inr: number;
  total_maintenance_inr: number;
  total_expense_inr: number;
}

export interface VehicleDetail {
  vehicle: Vehicle;
  documents: VehicleDocument[];
  maintenance_records: VehicleMaintenance[];
  assignments: VehicleAssignment[];
  fuel_expenses: VehicleFuelExpense[];
  expense_summary: VehicleExpenseSummary;
}

export interface FleetDashboard {
  total_vehicles: number;
  active_vehicles: number;
  maintenance_vehicles: number;
  unavailable_vehicles: number;
  inactive_vehicles: number;
  expiring_documents: ExpiringVehicleDocument[];
  recent_maintenance: VehicleMaintenance[];
  total_fleet_fuel_inr: number;
  total_fleet_maintenance_inr: number;
  total_fleet_expense_inr: number;
}
