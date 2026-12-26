import { useEffect, useState } from "react";
import { Bell, RefreshCw } from "lucide-react";
import { apiRequest } from "../api/client";

interface NotificationRow {
  id: number;
  recipient_user_id: number | null;
  recipient_email: string | null;
  event_type: string;
  channel: string;
  subject: string | null;
  message: string;
  status: string;
  created_at: string;
}

export function NotificationsAdminPanel() {
  const [logs, setLogs] = useState<NotificationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [summary, setSummary] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadLogs() {
    setLoading(true);
    setError(null);
    try {
      setLogs(await apiRequest<NotificationRow[]>("/admin/reminders"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load notification logs.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadLogs();
  }, []);

  async function handleRunSweep() {
    setRunning(true);
    setSummary(null);
    setError(null);
    try {
      const res = await apiRequest<Record<string, number>>("/admin/reminders/run", {
        method: "POST",
      });
      setSummary(
        `Reminder sweep complete: ${res.lesson_reminders} lesson, ${res.payment_reminders} payment, ${res.licence_expiry_reminders} licence, ${res.vehicle_compliance_reminders} vehicle doc, ${res.maintenance_reminders} maintenance reminder(s).`
      );
      await loadLogs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reminder sweep failed.");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-2.5">
          <Bell className="h-5 w-5 text-brand-600" />
          <div>
            <h2 className="text-base font-semibold">Automated Notifications &amp; Reminders</h2>
            <p className="text-xs text-slate-500">
              Scheduled &amp; on-demand reminders for lessons, payments, licence expiries, and fleet compliance.
            </p>
          </div>
        </div>
        <button
          type="button"
          disabled={running}
          onClick={() => void handleRunSweep()}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${running ? "animate-spin" : ""}`} />
          {running ? "Running Sweep..." : "Run Reminder Sweep"}
        </button>
      </div>

      {summary && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-700">
          {summary}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Event</th>
              <th className="px-4 py-3">Recipient</th>
              <th className="px-4 py-3">Subject &amp; Message</th>
              <th className="px-4 py-3">Channel / Status</th>
              <th className="px-4 py-3">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {loading ? (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">Loading logs...</td></tr>
            ) : logs.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">No notifications recorded yet.</td></tr>
            ) : (
              logs.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{l.event_type}</td>
                  <td className="px-4 py-2.5">{l.recipient_email ?? `User #${l.recipient_user_id ?? "—"}`}</td>
                  <td className="px-4 py-2.5">
                    <div className="font-medium">{l.subject ?? "Notification"}</div>
                    <div className="text-slate-500">{l.message}</div>
                  </td>
                  <td className="px-4 py-2.5 capitalize">{l.channel} · {l.status}</td>
                  <td className="px-4 py-2.5 text-slate-500">{new Date(l.created_at).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
