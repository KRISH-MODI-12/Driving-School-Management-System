import { useEffect, useState } from "react";
import { intelligenceApi } from "../api/intelligence";
import { vehiclesApi } from "../api/vehicles";
import type {
  BusinessAssistantResponse,
  DTCStatus,
  IntelligenceDashboard,
} from "../types/intelligence";
import type { Vehicle } from "../types/vehicle";

interface IntelligencePanelProps {
  isAdmin?: boolean;
}

export function IntelligencePanel({ isAdmin = false }: IntelligencePanelProps) {
  const [dashboard, setDashboard] = useState<IntelligenceDashboard | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicleId, setSelectedVehicleId] = useState<number | "">("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  const [question, setQuestion] = useState("");
  const [assistantLoading, setAssistantLoading] = useState(false);
  const [assistantResponse, setAssistantResponse] = useState<BusinessAssistantResponse | null>(null);

  const loadData = async (initial = false) => {
    if (initial) setLoading(true);
    setError(null);
    try {
      const [dash, vehList] = await Promise.all([
        intelligenceApi.dashboard(),
        vehiclesApi.list({ page: 1, page_size: 50 }),
      ]);
      setDashboard(dash);
      setVehicles(vehList.items);
      if (vehList.items.length > 0 && selectedVehicleId === "") {
        setSelectedVehicleId(vehList.items[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load vehicle intelligence");
    } finally {
      if (initial) setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(true);
  }, []);

  const handleMockObdRead = async () => {
    if (!selectedVehicleId) return;
    setBusy(true);
    setActionMessage(null);
    setError(null);
    try {
      const snap = await intelligenceApi.mockObdRead(Number(selectedVehicleId));
      setActionMessage(
        `Read-only OBD-II snapshot recorded (#${snap.id}, adapter=${snap.adapter_name}, odometer=${snap.odometer_km ?? "N/A"} km).`
      );
      await loadData(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "OBD-II read failed");
    } finally {
      setBusy(false);
    }
  };

  const handleDtcUpdate = async (dtcId: number, status: DTCStatus) => {
    setBusy(true);
    setError(null);
    try {
      await intelligenceApi.updateDtc(dtcId, status);
      await loadData(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update DTC status");
    } finally {
      setBusy(false);
    }
  };

  const handleAckAlert = async (alertId: number) => {
    setBusy(true);
    setError(null);
    try {
      await intelligenceApi.acknowledgeAlert(alertId);
      await loadData(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to acknowledge alert");
    } finally {
      setBusy(false);
    }
  };

  const handleAskAssistant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAssistantLoading(true);
    setError(null);
    try {
      const res = await intelligenceApi.queryAssistant(question.trim());
      setAssistantResponse(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assistant query failed");
    } finally {
      setAssistantLoading(false);
    }
  };

  if (loading && !dashboard) {
    return <p className="text-sm text-slate-500">Loading vehicle intelligence & diagnostics...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Vehicle Intelligence & AI Business Assistant
          </h2>
          <p className="text-xs text-slate-500">
            Read-only OBD-II diagnostics (indications require technician confirmation; DTCs are never auto-cleared).
          </p>
        </div>

        {isAdmin && vehicles.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={selectedVehicleId}
              onChange={(e) => setSelectedVehicleId(e.target.value ? Number(e.target.value) : "")}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.registration_number} ({v.brand} {v.model})
                </option>
              ))}
            </select>
            <button
              onClick={handleMockObdRead}
              disabled={busy}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-brand-600 dark:hover:bg-brand-700"
            >
              {busy ? "Working..." : "Run Mock OBD-II Read"}
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}
      {actionMessage && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {actionMessage}
        </div>
      )}

      {dashboard && (
        <>
          {/* Summary KPI cards */}
          <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Fleet Vehicles</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">{dashboard.total_vehicles}</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Healthy</p>
              <p className="mt-1 text-2xl font-bold text-emerald-600">{dashboard.healthy_vehicles}</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">With Indications</p>
              <p className="mt-1 text-2xl font-bold text-amber-600">
                {dashboard.vehicles_with_indications}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Confirmed Faults</p>
              <p className="mt-1 text-2xl font-bold text-red-600">
                {dashboard.vehicles_with_confirmed_faults}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Open Alerts</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {dashboard.unacknowledged_alerts}
              </p>
            </div>
          </div>

          {/* Active DTCs */}
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h3 className="mb-3 text-sm font-semibold text-slate-900">
              Diagnostic Trouble Codes (DTC)
            </h3>
            {dashboard.active_dtcs.length === 0 ? (
              <p className="text-sm text-slate-500">No active diagnostic trouble codes.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs text-slate-500">
                      <th className="py-2 pr-3">Vehicle</th>
                      <th className="py-2 pr-3">Code</th>
                      <th className="py-2 pr-3">Description</th>
                      <th className="py-2 pr-3">Severity</th>
                      <th className="py-2 pr-3">Status</th>
                      {isAdmin && <th className="py-2">Actions</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {dashboard.active_dtcs.map((d) => (
                      <tr key={d.id}>
                        <td className="py-2 pr-3 font-medium">{d.vehicle_reg ?? d.vehicle_id}</td>
                        <td className="py-2 pr-3 font-mono text-xs">{d.dtc_code}</td>
                        <td className="py-2 pr-3">{d.description}</td>
                        <td className="py-2 pr-3 uppercase text-xs">{d.severity}</td>
                        <td className="py-2 pr-3">
                          <span
                            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                              d.status === "confirmed_fault"
                                ? "bg-red-100 text-red-700"
                                : "bg-amber-100 text-amber-800"
                            }`}
                          >
                            {d.status === "confirmed_fault" ? "Confirmed Fault" : "Indication"}
                          </span>
                        </td>
                        {isAdmin && (
                          <td className="py-2 flex gap-2">
                            {d.status === "indication" && (
                              <button
                                onClick={() => handleDtcUpdate(d.id, "confirmed_fault")}
                                className="rounded border border-red-300 px-2 py-0.5 text-xs text-red-700 hover:bg-red-50"
                              >
                                Confirm Fault
                              </button>
                            )}
                            <button
                              onClick={() => handleDtcUpdate(d.id, "resolved")}
                              className="rounded border border-emerald-300 px-2 py-0.5 text-xs text-emerald-700 hover:bg-emerald-50"
                            >
                              Mark Resolved
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Maintenance Alerts & Fuel Efficiency */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-900">Maintenance Alerts</h3>
              {dashboard.alerts.length === 0 ? (
                <p className="text-sm text-slate-500">No unacknowledged maintenance alerts.</p>
              ) : (
                <ul className="space-y-2">
                  {dashboard.alerts.map((a) => (
                    <li
                      key={a.id}
                      className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 text-sm"
                    >
                      <div>
                        <p className="font-medium text-slate-900">
                          {a.vehicle_reg ?? `Vehicle #${a.vehicle_id}`} · {a.alert_type}
                        </p>
                        <p className="text-xs text-slate-600">{a.message}</p>
                      </div>
                      {isAdmin && (
                        <button
                          onClick={() => handleAckAlert(a.id)}
                          className="shrink-0 rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
                        >
                          Acknowledge
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-900">
                Fuel Efficiency Analytics
              </h3>
              {dashboard.fuel_efficiency.length === 0 ? (
                <p className="text-sm text-slate-500">No vehicle fuel records available.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs text-slate-500">
                        <th className="py-2 pr-2">Vehicle</th>
                        <th className="py-2 pr-2">Dist (km)</th>
                        <th className="py-2 pr-2">Fuel (L)</th>
                        <th className="py-2 pr-2">km/L</th>
                        <th className="py-2">₹/km</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {dashboard.fuel_efficiency.map((f) => (
                        <tr key={f.vehicle_id}>
                          <td className="py-2 pr-2 font-medium">{f.registration_number}</td>
                          <td className="py-2 pr-2">{f.distance_tracked_km}</td>
                          <td className="py-2 pr-2">{f.total_fuel_liters}</td>
                          <td className="py-2 pr-2">{f.km_per_liter ?? "—"}</td>
                          <td className="py-2">
                            {f.cost_per_km_inr ? `₹${f.cost_per_km_inr}` : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {/* AI Business Assistant */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900">AI Business Assistant (RBAC-Scoped)</h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Ask about fleet health, maintenance alerts, bookings, or (Admin only) revenue summaries.
        </p>
        <form onSubmit={handleAskAssistant} className="mt-3 flex gap-2">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g., How is fleet health and are there any open maintenance alerts?"
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={assistantLoading}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {assistantLoading ? "Querying..." : "Ask Assistant"}
          </button>
        </form>
        {assistantResponse && (
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm">
            <p className="text-slate-800">{assistantResponse.answer}</p>
            <p className="mt-2 text-xs text-slate-500">
              Scope: <span className="font-mono">{assistantResponse.role_scope}</span> · Tools:{" "}
              <span className="font-mono">{assistantResponse.tools_used.join(", ")}</span>
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
