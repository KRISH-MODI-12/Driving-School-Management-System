import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Download, FileUp, Fuel, UserCheck, Wrench } from "lucide-react";
import { instructorsApi } from "../api/instructors";
import { vehiclesApi } from "../api/vehicles";
import { useAuth } from "../auth/AuthContext";
import { AppLayout } from "../components/AppLayout";
import { StatCard } from "../components/StatCard";
import type { Instructor } from "../types/instructor";
import type {
  MaintenanceType,
  VehicleDetail,
  VehicleStatus,
} from "../types/vehicle";

export function VehicleDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const vehicleId = Number(id);

  const [tab, setTab] = useState("documents");
  const [detail, setDetail] = useState<VehicleDetail | null>(null);
  const [instructors, setInstructors] = useState<Instructor[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Document form
  const [docForm, setDocForm] = useState({
    doc_type: "insurance",
    document_number: "",
    issue_date: "",
    expiry_date: "",
    file: null as File | null,
  });

  // Maintenance form
  const [maintForm, setMaintForm] = useState({
    maintenance_type: "routine_service" as MaintenanceType,
    service_date: new Date().toISOString().slice(0, 10),
    odometer_km: 0,
    description: "",
    workshop: "",
    cost_inr: 0,
  });

  // Assignment form
  const [assignInstructorId, setAssignInstructorId] = useState("");

  // Fuel form
  const [fuelForm, setFuelForm] = useState({
    expense_date: new Date().toISOString().slice(0, 10),
    quantity_liters: 10,
    amount_inr: 1000,
    odometer_km: 0,
    notes: "",
  });

  async function loadDetail() {
    setError(null);
    try {
      const d = await vehiclesApi.getDetail(vehicleId);
      setDetail(d);
      setMaintForm((m) => ({ ...m, odometer_km: d.vehicle.odometer_km }));
      setFuelForm((f) => ({ ...f, odometer_km: d.vehicle.odometer_km }));
      if (isAdmin) {
        const instRes = await instructorsApi.list({ status: "active", page: 1, page_size: 100 });
        setInstructors(instRes.items);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load vehicle.");
    }
  }

  useEffect(() => {
    if (!Number.isNaN(vehicleId)) void loadDetail();
  }, [vehicleId]);

  async function handleStatusChange(status: VehicleStatus) {
    setError(null);
    try {
      await vehiclesApi.update(vehicleId, { status });
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update vehicle status.");
    }
  }

  async function handleAddDoc(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await vehiclesApi.addDocument(vehicleId, {
        doc_type: docForm.doc_type,
        document_number: docForm.document_number || undefined,
        issue_date: docForm.issue_date || undefined,
        expiry_date: docForm.expiry_date || undefined,
        file: docForm.file,
      });
      setDocForm({
        doc_type: "insurance",
        document_number: "",
        issue_date: "",
        expiry_date: "",
        file: null,
      });
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add document.");
    }
  }

  async function handleAddMaintenance(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await vehiclesApi.addMaintenance(vehicleId, {
        ...maintForm,
        status: "in_progress",
        workshop: maintForm.workshop || undefined,
      });
      setMaintForm({ ...maintForm, description: "", workshop: "", cost_inr: 0 });
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to log maintenance.");
    }
  }

  async function handleAssignInstructor(e: React.FormEvent) {
    e.preventDefault();
    if (!assignInstructorId) return;
    setError(null);
    try {
      await vehiclesApi.assignInstructor(vehicleId, { instructor_id: Number(assignInstructorId) });
      setAssignInstructorId("");
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to assign instructor.");
    }
  }

  async function handleAddFuel(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await vehiclesApi.addFuelExpense(vehicleId, {
        ...fuelForm,
        notes: fuelForm.notes || undefined,
      });
      setFuelForm({ ...fuelForm, notes: "" });
      await loadDetail();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record fuel expense.");
    }
  }

  return (
    <AppLayout
      title={detail ? `${detail.vehicle.brand} ${detail.vehicle.model}` : "Vehicle Details"}
      subtitle={
        detail
          ? `${detail.vehicle.registration_number} · ${detail.vehicle.vehicle_code}`
          : "Loading..."
      }
      activeTab={tab}
      onSelectTab={setTab}
      navItems={[
        { id: "documents", label: "Documents" },
        { id: "maintenance", label: "Maintenance" },
        { id: "assignments", label: "Instructor Assignments" },
        { id: "fuel", label: "Fuel & Expenses" },
      ]}
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>

        {detail && isAdmin && (
          <div className="flex items-center gap-2 text-xs">
            <span>Status:</span>
            <select
              value={detail.vehicle.status}
              onChange={(e) => void handleStatusChange(e.target.value as VehicleStatus)}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs capitalize dark:border-slate-700 dark:bg-slate-900"
            >
              <option value="active">Active</option>
              <option value="maintenance">Maintenance</option>
              <option value="unavailable">Unavailable</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
        )}
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {!detail ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Loading vehicle details...
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Odometer"
              value={`${detail.vehicle.odometer_km.toLocaleString("en-IN")} km`}
              hint={`${detail.vehicle.category.toUpperCase()} · ${detail.vehicle.transmission_type}`}
            />
            <StatCard
              label="Fuel Spend"
              value={`₹${detail.expense_summary.total_fuel_inr.toLocaleString("en-IN")}`}
              hint={`${detail.expense_summary.total_fuel_liters} L total`}
              icon={<Fuel className="h-5 w-5" />}
            />
            <StatCard
              label="Total Vehicle Expense"
              value={`₹${detail.expense_summary.total_expense_inr.toLocaleString("en-IN")}`}
              hint={`Maintenance ₹${detail.expense_summary.total_maintenance_inr.toLocaleString("en-IN")}`}
              icon={<Wrench className="h-5 w-5" />}
            />
          </div>

          {tab === "documents" && (
            <div className="space-y-4">
              {isAdmin && (
                <form
                  onSubmit={(e) => void handleAddDoc(e)}
                  className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-5"
                >
                  <select
                    value={docForm.doc_type}
                    onChange={(e) => setDocForm({ ...docForm, doc_type: e.target.value })}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="rc">Registration Certificate (RC)</option>
                    <option value="insurance">Insurance</option>
                    <option value="puc">PUC</option>
                    <option value="fitness">Fitness Certificate</option>
                    <option value="other">Other</option>
                  </select>
                  <input
                    type="text"
                    placeholder="Document No"
                    value={docForm.document_number}
                    onChange={(e) => setDocForm({ ...docForm, document_number: e.target.value })}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="date"
                    value={docForm.expiry_date}
                    onChange={(e) => setDocForm({ ...docForm, expiry_date: e.target.value })}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="file"
                    accept=".pdf,image/jpeg,image/png,image/webp"
                    onChange={(e) =>
                      setDocForm({ ...docForm, file: e.target.files?.[0] || null })
                    }
                    className="text-xs"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    <FileUp className="h-4 w-4" />
                    Add Doc
                  </button>
                </form>
              )}

              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="px-4 py-3">Type</th>
                      <th className="px-4 py-3">Number</th>
                      <th className="px-4 py-3">Expiry Date</th>
                      <th className="px-4 py-3 text-right">File</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {detail.documents.length === 0 ? (
                      <tr>
                        <td colSpan={4} className="px-4 py-6 text-center text-slate-500">
                          No documents recorded.
                        </td>
                      </tr>
                    ) : (
                      detail.documents.map((d) => (
                        <tr key={d.id}>
                          <td className="px-4 py-3 font-medium uppercase">{d.doc_type}</td>
                          <td className="px-4 py-3">{d.document_number || "—"}</td>
                          <td className="px-4 py-3 text-xs">{d.expiry_date || "—"}</td>
                          <td className="px-4 py-3 text-right">
                            {d.original_filename ? (
                              <button
                                type="button"
                                onClick={() =>
                                  void vehiclesApi.downloadDocument(
                                    vehicleId,
                                    d.id,
                                    d.original_filename!
                                  )
                                }
                                className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-xs hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                              >
                                <Download className="h-3.5 w-3.5" />
                                Download
                              </button>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === "maintenance" && (
            <div className="space-y-4">
              {isAdmin && (
                <form
                  onSubmit={(e) => void handleAddMaintenance(e)}
                  className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-5"
                >
                  <select
                    value={maintForm.maintenance_type}
                    onChange={(e) =>
                      setMaintForm({
                        ...maintForm,
                        maintenance_type: e.target.value as MaintenanceType,
                      })
                    }
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="routine_service">Routine Service</option>
                    <option value="repair">Repair</option>
                    <option value="damage_report">Damage Report</option>
                    <option value="inspection">Inspection</option>
                  </select>
                  <input
                    type="date"
                    required
                    value={maintForm.service_date}
                    onChange={(e) => setMaintForm({ ...maintForm, service_date: e.target.value })}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="text"
                    required
                    placeholder="Description *"
                    value={maintForm.description}
                    onChange={(e) => setMaintForm({ ...maintForm, description: e.target.value })}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="number"
                    min={0}
                    placeholder="Cost (INR)"
                    value={maintForm.cost_inr}
                    onChange={(e) =>
                      setMaintForm({ ...maintForm, cost_inr: Number(e.target.value) })
                    }
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    Log Service
                  </button>
                </form>
              )}

              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
                {detail.maintenance_records.length === 0 ? (
                  <p className="p-6 text-center text-sm text-slate-500">
                    No maintenance history yet.
                  </p>
                ) : (
                  detail.maintenance_records.map((m) => (
                    <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 p-4 text-sm">
                      <div>
                        <div className="font-medium">
                          {m.maintenance_type.replace("_", " ").toUpperCase()} · {m.description}
                        </div>
                        <div className="text-xs text-slate-500">
                          {m.service_date} · {m.odometer_km} km · ₹{m.cost_inr.toLocaleString("en-IN")}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="capitalize text-xs">{m.status.replace("_", " ")}</span>
                        {isAdmin && m.status === "in_progress" && (
                          <button
                            type="button"
                            onClick={() =>
                              void vehiclesApi
                                .updateMaintenance(m.id, { status: "completed" })
                                .then(() => loadDetail())
                            }
                            className="rounded bg-emerald-600 px-2.5 py-1 text-xs text-white"
                          >
                            Mark Completed
                          </button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {tab === "assignments" && (
            <div className="space-y-4">
              {isAdmin && (
                <form
                  onSubmit={(e) => void handleAssignInstructor(e)}
                  className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <select
                    required
                    value={assignInstructorId}
                    onChange={(e) => setAssignInstructorId(e.target.value)}
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="">Select qualified instructor...</option>
                    {instructors.map((inst) => (
                      <option key={inst.id} value={inst.id}>
                        {inst.full_name} ({inst.qualified_vehicles.join(", ")})
                      </option>
                    ))}
                  </select>
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    <UserCheck className="h-4 w-4" />
                    Assign Instructor
                  </button>
                </form>
              )}

              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
                {detail.assignments.length === 0 ? (
                  <p className="p-6 text-center text-sm text-slate-500">
                    No instructor assignments yet.
                  </p>
                ) : (
                  detail.assignments.map((a) => (
                    <div key={a.id} className="flex items-center justify-between p-4 text-sm">
                      <div>
                        <div className="font-medium">
                          {a.instructor_name} ({a.instructor_code})
                        </div>
                        <div className="text-xs text-slate-500">
                          From {new Date(a.assigned_from).toLocaleString()}
                          {a.assigned_until
                            ? ` → ${new Date(a.assigned_until).toLocaleString()}`
                            : ""}
                        </div>
                      </div>
                      {a.is_active && isAdmin ? (
                        <button
                          type="button"
                          onClick={() =>
                            void vehiclesApi.endAssignment(a.id).then(() => loadDetail())
                          }
                          className="rounded border border-slate-300 px-2.5 py-1 text-xs dark:border-slate-700"
                        >
                          End Assignment
                        </button>
                      ) : (
                        <span className="text-xs text-slate-500">
                          {a.is_active ? "Active" : "Ended"}
                        </span>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {tab === "fuel" && (
            <div className="space-y-4">
              {isAdmin && (
                <form
                  onSubmit={(e) => void handleAddFuel(e)}
                  className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-5"
                >
                  <input
                    type="date"
                    required
                    value={fuelForm.expense_date}
                    onChange={(e) => setFuelForm({ ...fuelForm, expense_date: e.target.value })}
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0.1"
                    required
                    placeholder="Liters"
                    value={fuelForm.quantity_liters}
                    onChange={(e) =>
                      setFuelForm({ ...fuelForm, quantity_liters: Number(e.target.value) })
                    }
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="number"
                    min={1}
                    required
                    placeholder="Amount (INR)"
                    value={fuelForm.amount_inr}
                    onChange={(e) =>
                      setFuelForm({ ...fuelForm, amount_inr: Number(e.target.value) })
                    }
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    type="number"
                    min={0}
                    required
                    placeholder="Odometer (km)"
                    value={fuelForm.odometer_km}
                    onChange={(e) =>
                      setFuelForm({ ...fuelForm, odometer_km: Number(e.target.value) })
                    }
                    className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    Record Fuel
                  </button>
                </form>
              )}

              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
                {detail.fuel_expenses.length === 0 ? (
                  <p className="p-6 text-center text-sm text-slate-500">
                    No fuel expenses recorded.
                  </p>
                ) : (
                  detail.fuel_expenses.map((f) => (
                    <div key={f.id} className="flex justify-between p-4 text-sm">
                      <span>
                        {f.expense_date} · {f.quantity_liters} L @ {f.odometer_km} km
                      </span>
                      <strong>₹{f.amount_inr.toLocaleString("en-IN")}</strong>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </AppLayout>
  );
}
