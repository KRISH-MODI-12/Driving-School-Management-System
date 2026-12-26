import { useEffect, useState } from "react";
import { Printer, X } from "lucide-react";
import { apiRequest } from "../api/client";

interface GSTSummaryPayload {
  invoice: {
    id: number;
    invoice_number: string;
    invoice_date: string;
    due_date: string | null;
    status: string;
    items: {
      id: number;
      item_type: string;
      description: string;
      quantity: number;
      unit_price: string;
      tax_rate_percent: string;
      tax_amount: string;
      line_total: string;
    }[];
    payments: {
      id: number;
      receipt_number: string;
      amount: string;
      payment_method: string;
      payment_date: string;
      status: string;
    }[];
  };
  school: {
    legal_name: string;
    address: string | null;
    gstin: string | null;
    supply_mode: string;
  };
  student_billing: {
    student_code: string;
    full_name: string;
    email: string;
    phone: string;
    address: string | null;
  };
  tax_breakdown: {
    taxable_amount: string;
    cgst_amount: string;
    sgst_amount: string;
    igst_amount: string;
    gst_total: string;
    govt_fee_total: string;
    discount_total: string;
    adjustment_total: string;
    grand_total: string;
    amount_paid: string;
    balance_due: string;
  };
}

export function GSTInvoiceModal({
  invoiceId,
  onClose,
}: {
  invoiceId: number;
  onClose: () => void;
}) {
  const [data, setData] = useState<GSTSummaryPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<GSTSummaryPayload>(`/finance/invoices/${invoiceId}/gst-summary`)
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load GST invoice."));
  }, [invoiceId]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 print:bg-white print:p-0">
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl bg-white p-6 shadow-xl print:max-h-none print:shadow-none">
        <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3 print:hidden">
          <h2 className="text-base font-semibold text-slate-900">Tax / GST Invoice</h2>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
            >
              <Printer className="h-3.5 w-3.5" />
              Print / Save PDF
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {error && <p className="text-sm text-red-600">{error}</p>}
        {!data && !error && <p className="text-sm text-slate-500">Loading invoice...</p>}
        {data && (
          <div className="space-y-5 text-xs text-slate-800">
            <div className="flex flex-wrap justify-between gap-4 border-b border-slate-200 pb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">{data.school.legal_name}</h3>
                {data.school.address && <p className="text-slate-600">{data.school.address}</p>}
                <p className="text-slate-500">
                  GSTIN: {data.school.gstin ?? "Not Configured"} · Supply:{" "}
                  <span className="capitalize">{data.school.supply_mode}</span>
                </p>
              </div>
              <div className="text-right">
                <p className="font-mono text-sm font-bold text-brand-700">
                  {data.invoice.invoice_number}
                </p>
                <p>Date: {data.invoice.invoice_date}</p>
                <p className="capitalize font-semibold">
                  Status: {data.invoice.status.replace("_", " ")}
                </p>
              </div>
            </div>

            <div>
              <h4 className="font-semibold uppercase text-slate-500">Billed To</h4>
              <p className="mt-1 font-semibold">
                {data.student_billing.full_name} ({data.student_billing.student_code})
              </p>
              <p>
                {data.student_billing.email} · {data.student_billing.phone}
              </p>
              {data.student_billing.address && <p>{data.student_billing.address}</p>}
            </div>

            <table className="w-full text-left">
              <thead className="border-y border-slate-200 bg-slate-50 uppercase text-slate-500">
                <tr>
                  <th className="px-2 py-2">Description</th>
                  <th className="px-2 py-2">Qty</th>
                  <th className="px-2 py-2">Rate</th>
                  <th className="px-2 py-2">GST %</th>
                  <th className="px-2 py-2">Tax</th>
                  <th className="px-2 py-2 text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.invoice.items.map((item) => (
                  <tr key={item.id}>
                    <td className="px-2 py-2">{item.description}</td>
                    <td className="px-2 py-2">{item.quantity}</td>
                    <td className="px-2 py-2">₹{item.unit_price}</td>
                    <td className="px-2 py-2">{item.tax_rate_percent}%</td>
                    <td className="px-2 py-2">₹{item.tax_amount}</td>
                    <td className="px-2 py-2 text-right font-medium">₹{item.line_total}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="ml-auto max-w-xs space-y-1 border-t border-slate-200 pt-3">
              <div className="flex justify-between"><span>Taxable Tuition:</span><span>₹{data.tax_breakdown.taxable_amount}</span></div>
              {data.school.supply_mode === "interstate" ? (
                <div className="flex justify-between"><span>IGST:</span><span>₹{data.tax_breakdown.igst_amount}</span></div>
              ) : (
                <>
                  <div className="flex justify-between"><span>CGST:</span><span>₹{data.tax_breakdown.cgst_amount}</span></div>
                  <div className="flex justify-between"><span>SGST:</span><span>₹{data.tax_breakdown.sgst_amount}</span></div>
                </>
              )}
              <div className="flex justify-between"><span>Govt / RTO Fees:</span><span>₹{data.tax_breakdown.govt_fee_total}</span></div>
              <div className="flex justify-between font-bold text-sm border-t border-slate-200 pt-1">
                <span>Grand Total:</span><span>₹{data.tax_breakdown.grand_total}</span>
              </div>
              <div className="flex justify-between text-emerald-700"><span>Paid:</span><span>₹{data.tax_breakdown.amount_paid}</span></div>
              <div className="flex justify-between font-semibold"><span>Balance Due:</span><span>₹{data.tax_breakdown.balance_due}</span></div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
