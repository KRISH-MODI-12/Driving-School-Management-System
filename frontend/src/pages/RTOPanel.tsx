import React, { useEffect, useState } from "react";
import { Building2, Calendar, FileBadge2, Plus, RefreshCw } from "lucide-react";
import { apiRequest } from "../api/client";
import { rtoApi } from "../api/rto";
import { studentsApi } from "../api/students";
import { StatCard } from "../components/StatCard";
import type { VehicleCategory } from "../types/instructor";
import type {
  DLApplication,
  LLApplication,
  RTODashboard,
  RTOOffice,
  RTOTest,
} from "../types/rto";
import type { Student } from "../types/student";

export function RTOPanel() {
  const [subTab, setSubTab] = useState<"ll" | "dl" | "tests" | "offices" | "expiries">("ll");
  const [expiries, setExpiries] = useState<{
    expired_count: number;
    expiring_soon_count: number;
    valid_count: number;
    items: {
      id: number;
      licence_type: string;
      application_ref: string;
      licence_number: string | null;
      student_code: string;
      student_name: string;
      issue_date: string | null;
      expiry_date: string;
      expiry_status: string;
      days_remaining: number;
      is_demo: boolean;
    }[];
  } | null>(null);
  const [dash, setDash] = useState<RTODashboard | null>(null);
  const [llList, setLlList] = useState<LLApplication[]>([]);
  const [dlList, setDlList] = useState<DLApplication[]>([]);
  const [tests, setTests] = useState<RTOTest[]>([]);
  const [offices, setOffices] = useState<RTOOffice[]>([]);
  const [students, setStudents] = useState<Student[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [llForm, setLlForm] = useState({
    student_id: "",
    rto_office_id: "",
    vehicle_category: "car" as VehicleCategory,
  });
  const [issueModal, setIssueModal] = useState<{ id: number; type: "ll" | "dl" } | null>(null);
  const [issueNum, setIssueNum] = useState("");
  const [issueDate, setIssueDate] = useState(new Date().toISOString().slice(0, 10));

  const [dlForm, setDlForm] = useState({
    student_id: "",
    ll_application_id: "",
    vehicle_category: "car" as VehicleCategory,
  });

  const [testForm, setTestForm] = useState({
    student_id: "",
    ll_application_id: "",
    rto_office_id: "",
    test_type: "four_wheeler" as "two_wheeler" | "four_wheeler",
    test_date: new Date().toISOString().slice(0, 10),
  });

  const [officeForm, setOfficeForm] = useState({
    rto_code: "",
    name: "",
    address: "",
    city: "",
    state: "",
  });

  async function loadAll() {
    setError(null);
    try {
      const [d, ll, dl, t, o, s, exp] = await Promise.all([
        rtoApi.dashboard(),
        rtoApi.listLL(),
        rtoApi.listDL(),
        rtoApi.listTests(),
        rtoApi.listOffices(),
        studentsApi.list({ page: 1, page_size: 100 }),
        apiRequest<NonNullable<typeof expiries>>("/rto/expiries?within_days=30"),
      ]);
      setDash(d);
      setLlList(ll);
      setDlList(dl);
      setTests(t);
      setOffices(o);
      setStudents(s.items);
      setExpiries(exp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load RTO data.");
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleCreateLL(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await rtoApi.createLL({
        student_id: Number(llForm.student_id),
        rto_office_id: llForm.rto_office_id ? Number(llForm.rto_office_id) : undefined,
        vehicle_categories: [llForm.vehicle_category],
      });
      setLlForm({ ...llForm, student_id: "" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create LL application.");
    }
  }

  async function handleIssueConfirm(e: React.FormEvent) {
    e.preventDefault();
    if (!issueModal) return;
    setError(null);
    try {
      if (issueModal.type === "ll") {
        await rtoApi.updateLL(issueModal.id, {
          status: "issued",
          ll_number: issueNum,
          issue_date: issueDate,
        });
      } else {
        await rtoApi.updateDL(issueModal.id, {
          status: "issued",
          dl_number: issueNum,
          issue_date: issueDate,
        });
      }
      setIssueModal(null);
      setIssueNum("");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not issue licence.");
    }
  }

  async function handleCreateDL(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await rtoApi.createDL({
        student_id: Number(dlForm.student_id),
        ll_application_id: Number(dlForm.ll_application_id),
        vehicle_categories: [dlForm.vehicle_category],
      });
      setDlForm({ ...dlForm, student_id: "", ll_application_id: "" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create DL application.");
    }
  }

  async function handleScheduleTest(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await rtoApi.scheduleTest({
        student_id: Number(testForm.student_id),
        ll_application_id: Number(testForm.ll_application_id),
        rto_office_id: Number(testForm.rto_office_id),
        test_type: testForm.test_type,
        vehicle_category: testForm.test_type === "two_wheeler" ? "two_wheeler" : "car",
        test_date: testForm.test_date,
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not schedule RTO test.");
    }
  }

  async function handleCreateOffice(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await rtoApi.createOffice(officeForm);
      setOfficeForm({ rto_code: "", name: "", address: "", city: "", state: "" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add RTO office.");
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {dash && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="LL Applications"
            value={dash.total_ll_applications}
            hint={`${dash.issued_lls} issued · ${dash.pending_ll_applications} pending`}
            icon={<FileBadge2 className="h-5 w-5" />}
          />
          <StatCard
            label="Pending DL Apps"
            value={dash.pending_dl_applications}
            hint={`${dash.recent_completed_applications.length} recently issued`}
          />
          <StatCard
            label="Upcoming RTO Tests"
            value={dash.upcoming_rto_tests}
            hint={`${dash.failed_tests_followup} failed needing retest`}
            icon={<Calendar className="h-5 w-5" />}
          />
          <StatCard
            label="Expiring LLs (30d)"
            value={dash.expiring_lls.length}
            hint="Learner licences expiring soon"
          />
        </div>
      )}

      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
        {(
          [
            ["ll", "Learner's Licences"],
            ["dl", "Driving Licences"],
            ["tests", "RTO Tests & Retests"],
            ["expiries", "Licence Expiries"],
            ["offices", "RTO Offices"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setSubTab(id)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              subTab === id
                ? "bg-brand-600 text-white"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {issueModal && (
        <form
          onSubmit={(e) => void handleIssueConfirm(e)}
          className="flex flex-wrap items-center gap-3 rounded-xl border border-emerald-300 bg-emerald-50/40 p-4 dark:border-emerald-900 dark:bg-slate-900"
        >
          <span className="text-sm font-semibold">
            Issue Official {issueModal.type.toUpperCase()} Number:
          </span>
          <input
            type="text"
            required
            placeholder="Official Licence Number *"
            value={issueNum}
            onChange={(e) => setIssueNum(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <input
            type="date"
            required
            value={issueDate}
            onChange={(e) => setIssueDate(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button type="submit" className="rounded bg-emerald-600 px-3 py-1.5 text-xs text-white">
            Confirm Issue
          </button>
          <button
            type="button"
            onClick={() => setIssueModal(null)}
            className="text-xs text-slate-500"
          >
            Cancel
          </button>
        </form>
      )}

      {subTab === "ll" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleCreateLL(e)}
            className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
          >
            <select
              required
              value={llForm.student_id}
              onChange={(e) => setLlForm({ ...llForm, student_id: e.target.value })}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Student *</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.student_code})
                </option>
              ))}
            </select>
            <select
              value={llForm.rto_office_id}
              onChange={(e) => setLlForm({ ...llForm, rto_office_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select RTO Office</option>
              {offices.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.rto_code} — {o.name}
                </option>
              ))}
            </select>
            <select
              value={llForm.vehicle_category}
              onChange={(e) =>
                setLlForm({ ...llForm, vehicle_category: e.target.value as VehicleCategory })
              }
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="car">Car (LMV)</option>
              <option value="two_wheeler">Two-Wheeler (MCWG)</option>
            </select>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <Plus className="h-4 w-4" />
              New LL App
            </button>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Ref</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">LL Number / Dates</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {llList.map((ll) => (
                  <tr key={ll.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                      {ll.application_ref}
                    </td>
                    <td className="px-4 py-3">{ll.student_name}</td>
                    <td className="px-4 py-3 text-xs">
                      {ll.ll_number ? (
                        <div>
                          <strong>{ll.ll_number}</strong> · Eligible: {ll.earliest_dl_test_date} ·
                          Exp: {ll.expiry_date}
                        </div>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3 capitalize text-xs">{ll.status.replace(/_/g, " ")}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-1.5">
                        {ll.status === "draft" && (
                          <button
                            type="button"
                            onClick={() =>
                              void rtoApi
                                .updateLL(ll.id, { status: "submitted" })
                                .then(() => loadAll())
                            }
                            className="rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                          >
                            Submit
                          </button>
                        )}
                        {ll.status === "submitted" && (
                          <button
                            type="button"
                            onClick={() =>
                              void rtoApi
                                .updateLL(ll.id, { status: "approved" })
                                .then(() => loadAll())
                            }
                            className="rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                          >
                            Approve
                          </button>
                        )}
                        {ll.status === "approved" && (
                          <button
                            type="button"
                            onClick={() => setIssueModal({ id: ll.id, type: "ll" })}
                            className="rounded bg-emerald-600 px-2 py-1 text-xs text-white"
                          >
                            Issue LL
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "dl" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleCreateDL(e)}
            className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
          >
            <select
              required
              value={dlForm.student_id}
              onChange={(e) => setDlForm({ ...dlForm, student_id: e.target.value })}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Student *</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name}
                </option>
              ))}
            </select>
            <select
              required
              value={dlForm.ll_application_id}
              onChange={(e) => setDlForm({ ...dlForm, ll_application_id: e.target.value })}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Issued LL *</option>
              {llList
                .filter((l) => l.status === "issued")
                .map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.ll_number} ({l.student_name})
                  </option>
                ))}
            </select>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              New DL App
            </button>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Ref</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Linked LL</th>
                  <th className="px-4 py-3">DL Number</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {dlList.map((dl) => (
                  <tr key={dl.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                      {dl.application_ref}
                    </td>
                    <td className="px-4 py-3">{dl.student_name}</td>
                    <td className="px-4 py-3 text-xs">{dl.ll_number}</td>
                    <td className="px-4 py-3 text-xs font-semibold">{dl.dl_number || "—"}</td>
                    <td className="px-4 py-3 capitalize text-xs">{dl.status.replace(/_/g, " ")}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-1.5">
                        {dl.status === "draft" && (
                          <button
                            type="button"
                            onClick={() =>
                              void rtoApi
                                .updateDL(dl.id, { status: "submitted" })
                                .then(() => loadAll())
                            }
                            className="rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                          >
                            Submit
                          </button>
                        )}
                        {dl.status === "submitted" && (
                          <button
                            type="button"
                            onClick={() =>
                              void rtoApi
                                .updateDL(dl.id, { status: "approved" })
                                .then(() => loadAll())
                            }
                            className="rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                          >
                            Approve
                          </button>
                        )}
                        {dl.status === "approved" && (
                          <button
                            type="button"
                            onClick={() => setIssueModal({ id: dl.id, type: "dl" })}
                            className="rounded bg-emerald-600 px-2 py-1 text-xs text-white"
                          >
                            Issue DL
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "tests" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleScheduleTest(e)}
            className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-5"
          >
            <select
              required
              value={testForm.student_id}
              onChange={(e) => setTestForm({ ...testForm, student_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Student *</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name}
                </option>
              ))}
            </select>
            <select
              required
              value={testForm.ll_application_id}
              onChange={(e) => setTestForm({ ...testForm, ll_application_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Issued LL *</option>
              {llList
                .filter((l) => l.status === "issued")
                .map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.ll_number} (Elig: {l.earliest_dl_test_date})
                  </option>
                ))}
            </select>
            <select
              required
              value={testForm.rto_office_id}
              onChange={(e) => setTestForm({ ...testForm, rto_office_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">RTO Office *</option>
              {offices.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.rto_code} — {o.name}
                </option>
              ))}
            </select>
            <input
              type="date"
              required
              value={testForm.test_date}
              onChange={(e) => setTestForm({ ...testForm, test_date: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Schedule Test
            </button>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Ref</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">RTO & Date</th>
                  <th className="px-4 py-3">Attempt</th>
                  <th className="px-4 py-3">Outcome</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {tests.map((t) => (
                  <tr key={t.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                      {t.booking_ref}
                    </td>
                    <td className="px-4 py-3">{t.student_name}</td>
                    <td className="px-4 py-3 text-xs">
                      {t.rto_office_name} · {t.test_date}
                    </td>
                    <td className="px-4 py-3 text-xs">#{t.attempt_number}</td>
                    <td className="px-4 py-3 capitalize text-xs font-semibold">{t.outcome}</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-1.5">
                        {t.outcome === "pending" && (
                          <>
                            <button
                              type="button"
                              onClick={() =>
                                void rtoApi.recordOutcome(t.id, "passed").then(() => loadAll())
                              }
                              className="rounded bg-emerald-600 px-2 py-1 text-xs text-white"
                            >
                              Pass
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void rtoApi.recordOutcome(t.id, "failed").then(() => loadAll())
                              }
                              className="rounded bg-red-600 px-2 py-1 text-xs text-white"
                            >
                              Fail
                            </button>
                          </>
                        )}
                        {t.outcome === "failed" && (
                          <button
                            type="button"
                            onClick={() => {
                              const nextDate = new Date(Date.now() + 86400000 * 7)
                                .toISOString()
                                .slice(0, 10);
                              void rtoApi.scheduleRetest(t.id, nextDate).then(() => loadAll());
                            }}
                            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                          >
                            <RefreshCw className="h-3 w-3" />
                            Retest (+7d)
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === "offices" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleCreateOffice(e)}
            className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-6"
          >
            <input
              type="text"
              required
              placeholder="RTO Code (e.g. GJ01)"
              value={officeForm.rto_code}
              onChange={(e) => setOfficeForm({ ...officeForm, rto_code: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="Office Name"
              value={officeForm.name}
              onChange={(e) => setOfficeForm({ ...officeForm, name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="Address"
              value={officeForm.address}
              onChange={(e) => setOfficeForm({ ...officeForm, address: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="City"
              value={officeForm.city}
              onChange={(e) => setOfficeForm({ ...officeForm, city: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              required
              placeholder="State"
              value={officeForm.state}
              onChange={(e) => setOfficeForm({ ...officeForm, state: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <Building2 className="h-4 w-4" />
              Add RTO
            </button>
          </form>

          <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
            {offices.map((o) => (
              <div key={o.id} className="flex justify-between p-4 text-sm">
                <div>
                  <strong>{o.rto_code}</strong> — {o.name}
                  <div className="text-xs text-slate-500">
                    {o.address}, {o.city}, {o.state}
                  </div>
                </div>
                <span className="text-xs">{o.is_active ? "Active" : "Inactive"}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "expiries" && expiries && (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Expired Licences" value={expiries.expired_count} />
            <StatCard label="Expiring Within 30d" value={expiries.expiring_soon_count} />
            <StatCard label="Valid Licences" value={expiries.valid_count} />
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Licence / Ref</th>
                  <th className="px-4 py-3">Issue / Expiry</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {expiries.items.map((item) => (
                  <tr key={`${item.licence_type}-${item.id}`}>
                    <td className="px-4 py-2.5">
                      <span className="font-medium">{item.student_name}</span>{" "}
                      <span className="font-mono text-slate-500">({item.student_code})</span>
                      {item.is_demo && (
                        <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                          DEMO
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">{item.licence_type}</td>
                    <td className="px-4 py-2.5 font-mono">{item.licence_number ?? item.application_ref}</td>
                    <td className="px-4 py-2.5">{item.issue_date ?? "—"} / {item.expiry_date}</td>
                    <td className="px-4 py-2.5">
                      <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold capitalize ${
                        item.expiry_status === "expired"
                          ? "bg-red-100 text-red-700"
                          : item.expiry_status === "expiring_soon"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-emerald-100 text-emerald-700"
                      }`}>
                        {item.expiry_status.replace("_", " ")} ({item.days_remaining}d)
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
