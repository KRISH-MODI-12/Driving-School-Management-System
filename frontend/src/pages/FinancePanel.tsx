import React, { useEffect, useState } from "react";
import { FileText, Plus, Printer, Receipt, RotateCcw, Wallet } from "lucide-react";
import { financeApi } from "../api/finance";
import { coursesApi, studentsApi } from "../api/students";
import { GSTInvoiceModal } from "../components/GSTInvoiceModal";
import { StatCard } from "../components/StatCard";
import type {
  AdjustmentType,
  FinanceDashboard,
  Invoice,
  InvoiceStatus,
  PaymentMethod,
} from "../types/finance";
import type { Course, Enrollment, Student } from "../types/student";

export function FinancePanel() {
  const [dashboard, setDashboard] = useState<FinanceDashboard | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [students, setStudents] = useState<Student[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [studentEnrollments, setStudentEnrollments] = useState<Enrollment[]>([]);

  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [courseFilter, setCourseFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<InvoiceStatus | "">("");

  const [showCreateInvoice, setShowCreateInvoice] = useState(false);
  const [paymentTarget, setPaymentTarget] = useState<Invoice | null>(null);
  const [adjustTarget, setAdjustTarget] = useState<Invoice | null>(null);
  const [printTarget, setPrintTarget] = useState<Invoice | null>(null);
  const [gstInvoiceId, setGstInvoiceId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [invForm, setInvForm] = useState({
    student_id: "",
    enrollment_id: "",
    tuition_desc: "Course Tuition Fee",
    tuition_amount: "7500.00",
    gst_rate: "0.00",
    govt_fee_amount: "0.00",
    discount_amount: "0.00",
    notes: "",
  });

  const [payForm, setPayForm] = useState({
    amount: "",
    payment_method: "upi" as PaymentMethod,
    reference_number: "",
    notes: "",
  });

  const [adjForm, setAdjForm] = useState({
    adjustment_type: "cancellation_charge" as AdjustmentType,
    amount: "",
    reason: "",
  });

  async function loadAll() {
    setError(null);
    try {
      const [dash, invList] = await Promise.all([
        financeApi.dashboard({
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          course_id: courseFilter ? Number(courseFilter) : undefined,
        }),
        financeApi.listInvoices({ status: statusFilter }),
      ]);
      setDashboard(dash);
      setInvoices(invList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load financial data.");
    }
  }

  useEffect(() => {
    void loadAll();
  }, [dateFrom, dateTo, courseFilter, statusFilter]);

  useEffect(() => {
    Promise.all([studentsApi.list({ page: 1, page_size: 100 }), coursesApi.list()])
      .then(([s, c]) => {
        setStudents(s.items);
        setCourses(c);
      })
      .catch(() => {});
  }, []);

  async function handleSelectStudent(studentIdStr: string) {
    setInvForm({ ...invForm, student_id: studentIdStr, enrollment_id: "" });
    if (!studentIdStr) {
      setStudentEnrollments([]);
      return;
    }
    try {
      const prof = await studentsApi.getProfile(Number(studentIdStr));
      setStudentEnrollments(prof.enrollments);
    } catch {
      setStudentEnrollments([]);
    }
  }

  async function handleCreateInvoice(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const items: {
        item_type: "tuition" | "govt_fee" | "discount";
        description: string;
        quantity: number;
        unit_price: string;
        tax_rate_percent: string;
      }[] = [
        {
          item_type: "tuition",
          description: invForm.tuition_desc,
          quantity: 1,
          unit_price: invForm.tuition_amount,
          tax_rate_percent: invForm.gst_rate,
        },
      ];
      if (Number(invForm.govt_fee_amount) > 0) {
        items.push({
          item_type: "govt_fee",
          description: "Government / RTO Fee (Non-taxable)",
          quantity: 1,
          unit_price: invForm.govt_fee_amount,
          tax_rate_percent: "0.00",
        });
      }
      if (Number(invForm.discount_amount) > 0) {
        items.push({
          item_type: "discount",
          description: "Authorized Discount",
          quantity: 1,
          unit_price: invForm.discount_amount,
          tax_rate_percent: "0.00",
        });
      }

      await financeApi.createInvoice({
        student_id: Number(invForm.student_id),
        enrollment_id: invForm.enrollment_id ? Number(invForm.enrollment_id) : undefined,
        notes: invForm.notes || undefined,
        items,
      });
      setShowCreateInvoice(false);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create invoice.");
    }
  }

  async function handleRecordPayment(e: React.FormEvent) {
    e.preventDefault();
    if (!paymentTarget) return;
    setError(null);
    try {
      await financeApi.recordPayment({
        invoice_id: paymentTarget.id,
        amount: payForm.amount,
        payment_method: payForm.payment_method,
        reference_number: payForm.reference_number || undefined,
        notes: payForm.notes || undefined,
      });
      setPaymentTarget(null);
      setPayForm({ amount: "", payment_method: "upi", reference_number: "", notes: "" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Payment failed.");
    }
  }

  async function handleApplyAdjustment(e: React.FormEvent) {
    e.preventDefault();
    if (!adjustTarget) return;
    setError(null);
    try {
      await financeApi.applyAdjustment({
        invoice_id: adjustTarget.id,
        adjustment_type: adjForm.adjustment_type,
        amount: adjForm.amount,
        reason: adjForm.reason,
      });
      setAdjustTarget(null);
      setAdjForm({ adjustment_type: "cancellation_charge", amount: "", reason: "" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Adjustment failed.");
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {dashboard && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Net Revenue Collected"
            value={`₹${Number(dashboard.total_revenue_collected).toLocaleString("en-IN")}`}
            hint={`${dashboard.paid_invoices} paid · ${dashboard.partially_paid_invoices} partial`}
            icon={<Wallet className="h-5 w-5" />}
          />
          <StatCard
            label="Outstanding Receivables"
            value={`₹${Number(dashboard.outstanding_receivables).toLocaleString("en-IN")}`}
            hint={`${dashboard.overdue_invoices} overdue invoices`}
            icon={<FileText className="h-5 w-5" />}
          />
          <StatCard
            label="Total Invoices"
            value={dashboard.total_invoices}
            hint="Non-cancelled invoices"
            icon={<Receipt className="h-5 w-5" />}
          />
          <StatCard
            label="Total Refunds"
            value={`₹${Number(dashboard.total_refunds).toLocaleString("en-IN")}`}
            hint="Processed refunds"
            icon={<RotateCcw className="h-5 w-5" />}
          />
        </div>
      )}

      {/* Filters & Action */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
          <select
            value={courseFilter}
            onChange={(e) => setCourseFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Courses</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as InvoiceStatus | "")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Statuses</option>
            <option value="issued">Issued</option>
            <option value="partially_paid">Partially Paid</option>
            <option value="paid">Paid</option>
            <option value="overdue">Overdue</option>
          </select>
        </div>

        <button
          type="button"
          onClick={() => setShowCreateInvoice((s) => !s)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
        >
          <Plus className="h-4 w-4" />
          Create Invoice
        </button>
      </div>

      {/* Create Invoice Form */}
      {showCreateInvoice && (
        <form
          onSubmit={(e) => void handleCreateInvoice(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <h3 className="text-sm font-semibold">
            New Itemized Invoice (Tuition, GST & Government Fee Separated)
          </h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <select
              required
              value={invForm.student_id}
              onChange={(e) => void handleSelectStudent(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Select Student *</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.student_code})
                </option>
              ))}
            </select>
            <select
              value={invForm.enrollment_id}
              onChange={(e) => setInvForm({ ...invForm, enrollment_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">Link Enrollment (optional)</option>
              {studentEnrollments.map((enr) => (
                <option key={enr.id} value={enr.id}>
                  {enr.course_name} (₹{enr.fee_snapshot_inr})
                </option>
              ))}
            </select>
            <input
              type="text"
              required
              placeholder="Tuition Description"
              value={invForm.tuition_desc}
              onChange={(e) => setInvForm({ ...invForm, tuition_desc: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              placeholder="Tuition Amount (₹)"
              value={invForm.tuition_amount}
              onChange={(e) => setInvForm({ ...invForm, tuition_amount: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="number"
              step="0.01"
              min="0"
              max="28"
              placeholder="GST % (e.g. 18.00)"
              value={invForm.gst_rate}
              onChange={(e) => setInvForm({ ...invForm, gst_rate: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="number"
              step="0.01"
              min="0"
              placeholder="Govt / RTO Fee (₹, 0% GST)"
              value={invForm.govt_fee_amount}
              onChange={(e) => setInvForm({ ...invForm, govt_fee_amount: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="number"
              step="0.01"
              min="0"
              placeholder="Discount (₹)"
              value={invForm.discount_amount}
              onChange={(e) => setInvForm({ ...invForm, discount_amount: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreateInvoice(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Issue Invoice
            </button>
          </div>
        </form>
      )}

      {/* Payment Modal */}
      {paymentTarget && (
        <form
          onSubmit={(e) => void handleRecordPayment(e)}
          className="grid gap-3 rounded-xl border border-emerald-300 bg-emerald-50/40 p-4 dark:border-emerald-900 dark:bg-slate-900 sm:grid-cols-5"
        >
          <div className="text-xs font-semibold self-center">
            Pay {paymentTarget.invoice_number} (Due: ₹{paymentTarget.balance_due})
          </div>
          <input
            type="number"
            step="0.01"
            min="0.01"
            required
            placeholder="Amount"
            value={payForm.amount}
            onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <select
            value={payForm.payment_method}
            onChange={(e) =>
              setPayForm({ ...payForm, payment_method: e.target.value as PaymentMethod })
            }
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="upi">UPI</option>
            <option value="cash">Cash</option>
            <option value="bank_transfer">Bank Transfer</option>
            <option value="card">Card</option>
            <option value="other">Other</option>
          </select>
          <input
            type="text"
            placeholder="Reference No"
            value={payForm.reference_number}
            onChange={(e) => setPayForm({ ...payForm, reference_number: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <div className="flex items-center gap-2">
            <button type="submit" className="rounded bg-emerald-600 px-3 py-1.5 text-xs text-white">
              Record Payment
            </button>
            <button
              type="button"
              onClick={() => setPaymentTarget(null)}
              className="text-xs text-slate-500"
            >
              Close
            </button>
          </div>
        </form>
      )}

      {/* Adjustment Modal */}
      {adjustTarget && (
        <form
          onSubmit={(e) => void handleApplyAdjustment(e)}
          className="grid gap-3 rounded-xl border border-amber-300 bg-amber-50/40 p-4 dark:border-amber-900 dark:bg-slate-900 sm:grid-cols-5"
        >
          <div className="text-xs font-semibold self-center">
            Adjust {adjustTarget.invoice_number}
          </div>
          <select
            value={adjForm.adjustment_type}
            onChange={(e) =>
              setAdjForm({ ...adjForm, adjustment_type: e.target.value as AdjustmentType })
            }
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="cancellation_charge">Cancellation Charge (+)</option>
            <option value="credit_note">Credit Note (-)</option>
            <option value="fee_waiver">Fee Waiver (-)</option>
          </select>
          <input
            type="number"
            step="0.01"
            min="0.01"
            required
            placeholder="Amount"
            value={adjForm.amount}
            onChange={(e) => setAdjForm({ ...adjForm, amount: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <input
            type="text"
            required
            placeholder="Reason *"
            value={adjForm.reason}
            onChange={(e) => setAdjForm({ ...adjForm, reason: e.target.value })}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <div className="flex items-center gap-2">
            <button type="submit" className="rounded bg-amber-600 px-3 py-1.5 text-xs text-white">
              Apply
            </button>
            <button
              type="button"
              onClick={() => setAdjustTarget(null)}
              className="text-xs text-slate-500"
            >
              Close
            </button>
          </div>
        </form>
      )}

      {/* Printable Invoice & Receipt Preview */}
      {printTarget && (
        <div className="rounded-xl border border-slate-300 bg-white p-6 text-sm dark:border-slate-700 dark:bg-slate-900">
          <div className="flex items-start justify-between border-b border-slate-200 pb-4 dark:border-slate-800">
            <div>
              <h3 className="text-lg font-bold">DriveX Invoice — {printTarget.invoice_number}</h3>
              <p className="text-xs text-slate-500">
                Student: {printTarget.student_name} ({printTarget.student_code}) · Date:{" "}
                {printTarget.invoice_date}
              </p>
            </div>
            <div className="flex gap-2 print:hidden">
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1 rounded bg-brand-600 px-3 py-1.5 text-xs text-white"
              >
                <Printer className="h-3.5 w-3.5" />
                Print
              </button>
              <button
                type="button"
                onClick={() => setPrintTarget(null)}
                className="rounded border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700"
              >
                Close
              </button>
            </div>
          </div>

          <table className="my-4 w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
              <tr>
                <th className="py-2">Component</th>
                <th className="py-2">Description</th>
                <th className="py-2">Qty</th>
                <th className="py-2">GST %</th>
                <th className="py-2 text-right">Line Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {printTarget.items.map((it) => (
                <tr key={it.id}>
                  <td className="py-2 uppercase">{it.item_type.replace("_", " ")}</td>
                  <td className="py-2">{it.description}</td>
                  <td className="py-2">{it.quantity}</td>
                  <td className="py-2">{it.tax_rate_percent}%</td>
                  <td className="py-2 text-right">₹{it.line_total}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="grid gap-1 text-right text-xs">
            <div>Tuition Subtotal: ₹{printTarget.subtotal_tuition}</div>
            <div>GST Total: ₹{printTarget.gst_total}</div>
            <div>Government / RTO Fees: ₹{printTarget.govt_fee_total}</div>
            <div>Discounts: -₹{printTarget.discount_total}</div>
            <div>Adjustments: ₹{printTarget.adjustment_total}</div>
            <div className="text-sm font-bold">Total: ₹{printTarget.total_amount}</div>
            <div className="text-emerald-600">Paid: ₹{printTarget.amount_paid}</div>
            <div className="font-semibold">Balance Due: ₹{printTarget.balance_due}</div>
          </div>
        </div>
      )}

      {/* Invoices Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Invoice</th>
              <th className="px-4 py-3">Student</th>
              <th className="px-4 py-3">Breakdown</th>
              <th className="px-4 py-3">Total / Paid / Due</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {invoices.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No invoices created yet.
                </td>
              </tr>
            ) : (
              invoices.map((inv) => (
                <tr key={inv.id}>
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-brand-600">
                    {inv.invoice_number}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{inv.student_name}</div>
                    <div className="text-xs text-slate-500">{inv.student_code}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    Tuition ₹{inv.subtotal_tuition} · GST ₹{inv.gst_total} · Govt ₹
                    {inv.govt_fee_total}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div className="font-semibold">Total: ₹{inv.total_amount}</div>
                    <div className="text-emerald-600">Paid: ₹{inv.amount_paid}</div>
                    <div className="text-amber-600">Due: ₹{inv.balance_due}</div>
                  </td>
                  <td className="px-4 py-3 capitalize text-xs font-medium">
                    {inv.status.replace("_", " ")}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex flex-wrap justify-end gap-1.5">
                      <button
                        type="button"
                        onClick={() => setPrintTarget(inv)}
                        className="rounded border border-slate-200 px-2 py-1 text-xs dark:border-slate-700"
                      >
                        Receipt
                      </button>
                      <button
                        type="button"
                        onClick={() => setGstInvoiceId(inv.id)}
                        className="rounded border border-brand-300 px-2 py-1 text-xs text-brand-700 dark:border-brand-800 dark:text-brand-300"
                      >
                        GST Invoice
                      </button>
                      {Number(inv.balance_due) > 0 && inv.status !== "cancelled" && (
                        <button
                          type="button"
                          onClick={() => {
                            setPaymentTarget(inv);
                            setPayForm({ ...payForm, amount: inv.balance_due });
                          }}
                          className="rounded bg-emerald-600 px-2 py-1 text-xs text-white"
                        >
                          Pay
                        </button>
                      )}
                      {inv.status !== "cancelled" && (
                        <button
                          type="button"
                          onClick={() => setAdjustTarget(inv)}
                          className="rounded border border-amber-300 px-2 py-1 text-xs text-amber-700 dark:border-amber-800 dark:text-amber-300"
                        >
                          Adjust
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {gstInvoiceId !== null && (
        <GSTInvoiceModal invoiceId={gstInvoiceId} onClose={() => setGstInvoiceId(null)} />
      )}
    </div>
  );
}
