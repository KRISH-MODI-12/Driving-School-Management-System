export type DTCStatus = "indication" | "confirmed_fault" | "resolved";
export type AlertSeverity = "low" | "medium" | "high" | "critical";

export interface TelemetrySnapshot {
  id: number;
  vehicle_id: number;
  adapter_name: string;
  odometer_km: number | null;
  engine_rpm: number | null;
  coolant_temp_c: number | null;
  battery_voltage: number | null;
  fuel_level_percent: number | null;
  recorded_at: string;
}

export interface DiagnosticCode {
  id: number;
  vehicle_id: number;
  vehicle_reg: string | null;
  dtc_code: string;
  description: string;
  severity: AlertSeverity;
  status: DTCStatus;
  source: string;
  technician_notes: string | null;
  detected_at: string;
  resolved_at: string | null;
}

export interface MaintenanceAlert {
  id: number;
  vehicle_id: number;
  vehicle_reg: string | null;
  alert_type: string;
  severity: AlertSeverity;
  message: string;
  is_acknowledged: boolean;
  created_at: string;
}

export interface FuelEfficiency {
  vehicle_id: number;
  registration_number: string;
  distance_tracked_km: number;
  total_fuel_liters: number;
  total_fuel_cost_inr: string;
  km_per_liter: number | null;
  cost_per_km_inr: string | null;
}

export interface IntelligenceDashboard {
  total_vehicles: number;
  healthy_vehicles: number;
  vehicles_with_indications: number;
  vehicles_with_confirmed_faults: number;
  unacknowledged_alerts: number;
  active_dtcs: DiagnosticCode[];
  alerts: MaintenanceAlert[];
  fuel_efficiency: FuelEfficiency[];
}

export interface BusinessAssistantResponse {
  answer: string;
  tools_used: string[];
  data_grounded: Record<string, unknown>;
  role_scope: string;
}
