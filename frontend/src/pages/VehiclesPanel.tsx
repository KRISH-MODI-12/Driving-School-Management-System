import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, Car, Plus, Search, Wrench } from "lucide-react";
import { apiFetchRaw, apiRequest } from "../api/client";
import { vehiclesApi } from "../api/vehicles";
import { useAuth } from "../auth/AuthContext";
import { StatCard } from "../components/StatCard";
import type { VehicleCategory } from "../types/instructor";
import type {
  FleetDashboard,
  FuelType,
  TransmissionType,
  Vehicle,
  VehicleStatus,
} from "../types/vehicle";

export function VehiclesPanel() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [fleet, setFleet] = useState<FleetDashboard | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [incidents, setIncidents] = useState<
    {
      id: number;
      vehicle_id: number;
      vehicle_reg: string;
      vehicle_name: string;
      incident_date: string;
      severity: string;
      status: string;
      description: string;
      repair_cost_inr: number;
      has_photo: boolean;
    }[]
  >([]);
  const [incForm, setIncForm] = useState({
    vehicle_id: "",
    incident_date: new Date().toISOString().slice(0, 10),
    severity: "medium",
    description: "",
  });
  const [incPhoto, setIncPhoto] = useState<File | null>(null);
  const [incBusy, setIncBusy] = useState(false);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<VehicleStatus | "">("");
  const [categoryFilter, setCategoryFilter] = useState<VehicleCategory | "">("");
  const [showNew, setShowNew] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    registration_number: "",
    brand: "",
    model: "",
    manufacturing_year: 2024,
    category: "car" as VehicleCategory,
    transmission_type: "manual" as TransmissionType,
    fuel_type: "petrol" as FuelType,
    seating_capacity: 4,
    is_dual_control: true,
    odometer_km: 0,
  });

  async function loadAll() {
    setError(null);
    try {
      const [listRes, incRes] = await Promise.all([
        vehiclesApi.list({
          search: search || undefined,
          status: statusFilter,
          category: categoryFilter,
          page: 1,
          page_size: 50,
        }),
        apiRequest<typeof incidents>("/vehicles/incidents"),
      ]);
      setVehicles(listRes.items);
      setTotal(listRes.total);
      setIncidents(incRes);
      if (isAdmin) {
        try {
          setFleet(await vehiclesApi.fleetDashboard());
        } catch {
          // ignore
        }
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load fleet data.");
    }
  }

  async function handleReportIncident(e: React.FormEvent) {
    e.preventDefault();
    if (!incForm.vehicle_id) return;
    setIncBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("incident_date", incForm.incident_date);
      fd.append("severity", incForm.severity);
      fd.append("description", incForm.description);
      fd.append("mark_unavailable", "true");
      if (incPhoto) fd.append("photo", incPhoto);
      await apiFetchRaw(`/vehicles/${incForm.vehicle_id}/incidents`, {
        method: "POST",
        body: fd,
      });
      setIncForm({ ...incForm, description: "" });
      setIncPhoto(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to report breakdown.");
    } finally {
      setIncBusy(false);
    }
  }

  async function handleIncidentStatus(id: number, status: string, repairCost = 0) {
    setError(null);
    try {
      await apiRequest(`/vehicles/incidents/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, repair_cost_inr: repairCost }),
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update incident.");
    }
  }

  useEffect(() => {
    void loadAll();
  }, [search, statusFilter, categoryFilter]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await vehiclesApi.create(form);
      setShowNew(false);
      setForm({
        registration_number: "",
        brand: "",
        model: "",
        manufacturing_year: 2024,
        category: "car",
        transmission_type: "manual",
        fuel_type: "petrol",
        seating_capacity: 4,
        is_dual_control: true,
        odometer_km: 0,
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register vehicle.");
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {fleet && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Total Fleet"
              value={fleet.total_vehicles}
              hint={`${fleet.active_vehicles} active · ${fleet.unavailable_vehicles} unavailable`}
              icon={<Car className="h-5 w-5" />}
            />
            <StatCard
              label="Under Maintenance"
              value={fleet.maintenance_vehicles}
              hint="Blocked from active training"
              icon={<Wrench className="h-5 w-5" />}
            />
            <StatCard
              label="Expiring Docs (30d)"
              value={fleet.expiring_documents.length}
              hint="Includes expired compliance docs"
              icon={<AlertTriangle className="h-5 w-5" />}
            />
            <StatCard
              label="Total Fleet Expenses"
              value={`₹${fleet.total_fleet_expense_inr.toLocaleString("en-IN")}`}
              hint={`Fuel ₹${fleet.total_fleet_fuel_inr.toLocaleString("en-IN")} · Maint ₹${fleet.total_fleet_maintenance_inr.toLocaleString("en-IN")}`}
            />
          </div>

          {fleet.expiring_documents.length > 0 && (
            <div className="rounded-xl border border-amber-300/70 bg-amber-50/70 p-4 dark:border-amber-900 dark:bg-amber-950/30">
              <h3 className="mb-2 text-sm font-semibold text-amber-900 dark:text-amber-200">
                Document Expiry Alerts
              </h3>
              <ul className="space-y-1 text-xs text-amber-800 dark:text-amber-300">
                {fleet.expiring_documents.slice(0, 5).map((d) => (
                  <li key={d.id} className="flex justify-between">
                    <span>
                      <strong>{d.registration_number}</strong> ({d.doc_type.toUpperCase()}) — expires{" "}
                      {d.expiry_date}
                    </span>
                    <span className="font-semibold">
                      {d.is_expired ? "EXPIRED" : `${d.days_remaining}d left`}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold">Vehicles ({total})</h2>
        <button
          type="button"
          onClick={() => setShowNew((s) => !s)}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
        >
          <Plus className="h-4 w-4" />
          Register Vehicle
        </button>
      </div>

      {showNew && (
        <form
          onSubmit={(e) => void handleCreate(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <h3 className="text-sm font-semibold">Register Training Vehicle</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              type="text"
              required
              placeholder="Registration No (e.g. GJ01AB1234) *"
              value={form.registration_number}
              onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="Brand (e.g. Maruti Suzuki) *"
              value={form.brand}
              onChange={(e) => setForm({ ...form, brand: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="Model (e.g. Swift) *"
              value={form.model}
              onChange={(e) => setForm({ ...form, model: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="number"
              required
              min={1995}
              max={2030}
              value={form.manufacturing_year}
              onChange={(e) => setForm({ ...form, manufacturing_year: Number(e.target.value) })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <select
              value={form.category}
              onChange={(e) =>
                setForm({
                  ...form,
                  category: e.target.value as VehicleCategory,
                  seating_capacity: e.target.value === "two_wheeler" ? 2 : 4,
                  is_dual_control: e.target.value === "car",
                })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="car">Car</option>
              <option value="two_wheeler">Two-Wheeler</option>
            </select>
            <select
              value={form.transmission_type}
              onChange={(e) =>
                setForm({ ...form, transmission_type: e.target.value as TransmissionType })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="manual">Manual</option>
              <option value="automatic">Automatic</option>
            </select>
            <select
              value={form.fuel_type}
              onChange={(e) => setForm({ ...form, fuel_type: e.target.value as FuelType })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="petrol">Petrol</option>
              <option value="diesel">Diesel</option>
              <option value="cng">CNG</option>
              <option value="electric">Electric</option>
            </select>
            <input
              type="number"
              min={0}
              placeholder="Odometer (km)"
              value={form.odometer_km}
              onChange={(e) => setForm({ ...form, odometer_km: Number(e.target.value) })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <label className="inline-flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.is_dual_control}
                onChange={(e) => setForm({ ...form, is_dual_control: e.target.checked })}
              />
              Dual-Control Equipped
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowNew(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Save Vehicle
            </button>
          </div>
        </form>
      )}

      {/* Search & Filters */}
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search registration, code, brand, model..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value as VehicleCategory | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Categories</option>
          <option value="car">Cars</option>
          <option value="two_wheeler">Two-Wheelers</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as VehicleStatus | "")}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="maintenance">Maintenance</option>
          <option value="unavailable">Unavailable</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      {/* Vehicle Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Reg. No</th>
              <th className="px-4 py-3">Vehicle</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Odometer</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Manage</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {vehicles.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No vehicles registered yet.
                </td>
              </tr>
            ) : (
              vehicles.map((v) => (
                <tr key={v.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                    {v.registration_number}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">
                      {v.brand} {v.model} ({v.manufacturing_year})
                    </div>
                    <div className="text-xs text-slate-500">
                      {v.vehicle_code} · {v.transmission_type} · {v.fuel_type}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs uppercase">{v.category}</td>
                  <td className="px-4 py-3">{v.odometer_km.toLocaleString("en-IN")} km</td>
                  <td className="px-4 py-3 capitalize">{v.status}</td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/vehicles/${v.id}`}
                      className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      Open <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Vehicle Breakdown & Incident Reporting */}
      <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="text-sm font-semibold">Vehicle Breakdown &amp; Incident Reporting</h3>
        <form onSubmit={(e) => void handleReportIncident(e)} className="grid gap-3 text-xs sm:grid-cols-5">
          <select
            required
            value={incForm.vehicle_id}
            onChange={(e) => setIncForm({ ...incForm, vehicle_id: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">Select Vehicle *</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.registration_number} ({v.brand} {v.model})
              </option>
            ))}
          </select>
          <input
            type="date"
            required
            value={incForm.incident_date}
            onChange={(e) => setIncForm({ ...incForm, incident_date: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
          />
          <select
            value={incForm.severity}
            onChange={(e) => setIncForm({ ...incForm, severity: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="low">Low Severity</option>
            <option value="medium">Medium Severity</option>
            <option value="high">High Severity</option>
          </select>
          <input
            type="text"
            required
            minLength={5}
            placeholder="Incident description *"
            value={incForm.description}
            onChange={(e) => setIncForm({ ...incForm, description: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
          />
          <div className="flex items-center gap-2">
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setIncPhoto(e.target.files?.[0] ?? null)}
              className="w-full text-[11px]"
            />
            <button
              type="submit"
              disabled={incBusy}
              className="shrink-0 rounded-lg bg-red-600 px-3 py-2 font-semibold text-white hover:bg-red-700 disabled:opacity-50"
            >
              Report
            </button>
          </div>
        </form>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
              <tr>
                <th className="py-2">Vehicle</th>
                <th className="py-2">Date</th>
                <th className="py-2">Severity</th>
                <th className="py-2">Description</th>
                <th className="py-2">Status</th>
                <th className="py-2">Repair Cost</th>
                {isAdmin && <th className="py-2 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {incidents.length === 0 ? (
                <tr><td colSpan={7} className="py-4 text-center text-slate-500">No breakdown or incident reports recorded.</td></tr>
              ) : (
                incidents.map((inc) => (
                  <tr key={inc.id}>
                    <td className="py-2 font-mono font-semibold">{inc.vehicle_reg}</td>
                    <td className="py-2">{inc.incident_date}</td>
                    <td className="py-2 capitalize">{inc.severity}</td>
                    <td className="py-2">{inc.description}</td>
                    <td className="py-2 capitalize font-medium">{inc.status.replace("_", " ")}</td>
                    <td className="py-2">₹{inc.repair_cost_inr.toLocaleString("en-IN")}</td>
                    {isAdmin && (
                      <td className="py-2 text-right space-x-1.5">
                        {inc.status === "reported" && (
                          <button type="button" onClick={() => void handleIncidentStatus(inc.id, "under_inspection")} className="rounded border border-slate-300 px-2 py-0.5">
                            Inspect
                          </button>
                        )}
                        {inc.status !== "resolved" && (
                          <button
                            type="button"
                            onClick={() => {
                              const cost = Number(window.prompt("Repair cost (INR):", "1500") || "0");
                              void handleIncidentStatus(inc.id, "resolved", Number.isFinite(cost) ? cost : 0);
                            }}
                            className="rounded bg-emerald-600 px-2 py-0.5 text-white"
                          >
                            Resolve
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
