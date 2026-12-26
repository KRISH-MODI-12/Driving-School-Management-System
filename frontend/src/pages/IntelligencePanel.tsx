import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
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

          {/* Simulated Demo Notice (Admin only) */}
          {isAdmin && dashboard.vehicle_details?.some((v) => v.is_simulated_demo) && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
              <strong>SIMULATED DEMO DATA:</strong> OBD-II snapshots, diagnostic indications, and demo fleet metrics below are simulated for demonstration. No physical OBD-II adapter is connected and no faults are auto-cleared.
            </div>
          )}

          {/* 4 Vehicle Health Analytics Charts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-1 text-sm font-semibold text-slate-900">
                Fuel Efficiency Comparison (km/l)
              </h3>
              <p className="mb-3 text-xs text-slate-500">Computed from vehicle odometer &amp; fuel logs</p>
              {dashboard.fuel_efficiency.filter((f) => f.km_per_liter !== null).length === 0 ? (
                <p className="text-sm text-slate-500">Insufficient fuel logs to compute km/l.</p>
              ) : (
                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={dashboard.fuel_efficiency.filter((f) => f.km_per_liter !== null)}
                      margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="registration_number" tick={{ fontSize: 10, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <Tooltip formatter={(v) => [`${v} km/l`, "Efficiency"]} />
                      <Bar dataKey="km_per_liter" name="km/l" fill="#2563eb" radius={[6, 6, 0, 0]} maxBarSize={36} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-1 text-sm font-semibold text-slate-900">
                Monthly Vehicle Usage (km)
              </h3>
              <p className="mb-3 text-xs text-slate-500">Distance tracked across fleet odometer logs</p>
              {!dashboard.monthly_usage || dashboard.monthly_usage.length === 0 ? (
                <p className="text-sm text-slate-500">No monthly distance records available.</p>
              ) : (
                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dashboard.monthly_usage} margin={{ top: 8, right: 12, left: -8, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <Tooltip formatter={(v) => [`${v} km`, "Distance"]} />
                      <Bar dataKey="distance_km" name="Distance (km)" fill="#0ea5e9" radius={[6, 6, 0, 0]} maxBarSize={36} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-1 text-sm font-semibold text-slate-900">
                Maintenance Cost Trends (₹)
              </h3>
              <p className="mb-3 text-xs text-slate-500">Monthly service &amp; repair expenses</p>
              {!dashboard.maintenance_cost_trends || dashboard.maintenance_cost_trends.length === 0 ? (
                <p className="text-sm text-slate-500">No maintenance cost records available.</p>
              ) : (
                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={dashboard.maintenance_cost_trends} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <YAxis tickFormatter={(v) => `₹${v}`} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                      <Tooltip formatter={(v) => [`₹${Number(v).toLocaleString("en-IN")}`, "Cost"]} />
                      <Line type="monotone" dataKey="cost_inr" name="Cost (₹)" stroke="#f59e0b" strokeWidth={2.5} dot={{ r: 3.5 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-1 text-sm font-semibold text-slate-900">
                Vehicle Health Distribution
              </h3>
              <p className="mb-3 text-xs text-slate-500">Healthy vs diagnostic indications vs confirmed faults</p>
              {!dashboard.health_distribution || dashboard.health_distribution.length === 0 ? (
                <p className="text-sm text-slate-500">No health distribution records available.</p>
              ) : (
                <div className="h-[220px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={dashboard.health_distribution.filter((d) => d.count > 0)}
                        dataKey="count"
                        nameKey="status"
                        cx="50%"
                        cy="45%"
                        innerRadius={48}
                        outerRadius={76}
                        paddingAngle={3}
                      >
                        {dashboard.health_distribution
                          .filter((d) => d.count > 0)
                          .map((entry) => (
                            <Cell
                              key={entry.status}
                              fill={
                                entry.status === "Healthy"
                                  ? "#10b981"
                                  : entry.status === "With Indications"
                                    ? "#f59e0b"
                                    : "#ef4444"
                              }
                            />
                          ))}
                      </Pie>
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Detailed Fleet Vehicle Table */}
          {dashboard.vehicle_details && dashboard.vehicle_details.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="mb-3 text-sm font-semibold text-slate-900">
                Fleet Vehicle Health &amp; Compliance Details
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">Reg. No.</th>
                      <th className="py-2 pr-3">Vehicle</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Assigned Instructor</th>
                      <th className="py-2 pr-3">Insurance Exp.</th>
                      <th className="py-2 pr-3">PUC Exp.</th>
                      <th className="py-2 pr-3">Last / Next Service</th>
                      <th className="py-2 pr-3">Odometer</th>
                      <th className="py-2">Health</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {dashboard.vehicle_details.map((v) => (
                      <tr key={v.id}>
                        <td className="py-2 pr-3 font-mono font-semibold text-brand-700">
                          {v.registration_number}
                          {v.is_simulated_demo && (
                            <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                              DEMO
                            </span>
                          )}
                        </td>
                        <td className="py-2 pr-3">{v.brand} {v.model}</td>
                        <td className="py-2 pr-3 capitalize">{v.category.replace("_", " ")}</td>
                        <td className="py-2 pr-3">{v.assigned_instructor ?? "Unassigned"}</td>
                        <td className="py-2 pr-3">{v.insurance_expiry ?? "—"}</td>
                        <td className="py-2 pr-3">{v.puc_expiry ?? "—"}</td>
                        <td className="py-2 pr-3">
                          {v.last_service_date ?? "—"} / {v.next_service_date ?? "—"}
                        </td>
                        <td className="py-2 pr-3">{v.odometer_km.toLocaleString("en-IN")} km</td>
                        <td className="py-2">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                              v.health_status === "Healthy"
                                ? "bg-emerald-100 text-emerald-700"
                                : v.health_status === "With Indications"
                                  ? "bg-amber-100 text-amber-800"
                                  : "bg-red-100 text-red-700"
                            }`}
                          >
                            {v.health_status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {/* AI Business Assistant */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900">AI Business Assistant (RBAC-Scoped)</h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Ask about fleet health, servicing, fuel efficiency, insurance expiry, maintenance expenses, or (Admin only) revenue summaries.
        </p>
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {[
            "Which vehicles need servicing?",
            "Which vehicles have low fuel efficiency?",
            "How many vehicles are healthy?",
            "Which vehicles have upcoming insurance expiry?",
            "What are the maintenance expenses?",
          ].map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => setQuestion(preset)}
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-700 hover:bg-slate-100"
            >
              {preset}
            </button>
          ))}
        </div>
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
