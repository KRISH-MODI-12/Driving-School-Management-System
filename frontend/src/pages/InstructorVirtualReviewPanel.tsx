import { useEffect, useState } from "react";
import { MessageSquarePlus } from "lucide-react";
import { virtualCoachApi } from "../api/virtualCoach";
import type { SimulatorSession } from "../types/virtualCoach";

export function InstructorVirtualReviewPanel() {
  const [sessions, setSessions] = useState<SimulatorSession[]>([]);
  const [reviewTarget, setReviewTarget] = useState<SimulatorSession | null>(null);
  const [notes, setNotes] = useState("");
  const [recommended, setRecommended] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function loadSessions() {
    setError(null);
    try {
      setSessions(await virtualCoachApi.allSessions());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load simulator sessions.");
    }
  }

  useEffect(() => {
    void loadSessions();
  }, []);

  async function handleSaveReview(e: React.FormEvent) {
    e.preventDefault();
    if (!reviewTarget) return;
    setError(null);
    try {
      await virtualCoachApi.reviewSession(reviewTarget.id, {
        instructor_notes: notes || undefined,
        recommended_practice: recommended || undefined,
      });
      setReviewTarget(null);
      setNotes("");
      setRecommended("");
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save review.");
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
        <p className="font-semibold text-slate-800 dark:text-slate-100">
          3D Simulator Review (Admin & Instructor View)
        </p>
        <p className="mt-0.5">
          Review completed student 3D simulator sessions and leave feedback below. To launch and
          drive the interactive 3D simulator, sign in as a Student and open{" "}
          <span className="font-medium">AI Driving Coach (3D)</span>. Virtual simulator performance
          is educational and remains separate from official practical driving assessments.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {reviewTarget && (
        <form
          onSubmit={(e) => void handleSaveReview(e)}
          className="grid gap-3 rounded-xl border border-brand-500/40 bg-white p-4 dark:bg-slate-900 sm:grid-cols-3"
        >
          <input
            type="text"
            placeholder="Instructor feedback notes"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <input
            type="text"
            placeholder="Recommended practice lesson"
            value={recommended}
            onChange={(e) => setRecommended(e.target.value)}
            className="rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <div className="flex items-center gap-2">
            <button type="submit" className="rounded bg-brand-600 px-3 py-2 text-xs text-white">
              Save Review
            </button>
            <button
              type="button"
              onClick={() => setReviewTarget(null)}
              className="text-xs text-slate-500"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
            <tr>
              <th className="px-4 py-3">Student</th>
              <th className="px-4 py-3">Lesson</th>
              <th className="px-4 py-3">Score & Mistakes</th>
              <th className="px-4 py-3">Instructor Notes</th>
              <th className="px-4 py-3 text-right">Review</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {sessions.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No simulator sessions recorded yet.
                </td>
              </tr>
            ) : (
              sessions.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3 font-medium">{s.student_name}</td>
                  <td className="px-4 py-3 text-xs">{s.lesson_title}</td>
                  <td className="px-4 py-3 text-xs">
                    {s.performance ? `${s.performance.score}/100` : s.status} ·{" "}
                    {s.mistakes.length} mistake(s)
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {s.instructor_notes || "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setReviewTarget(s);
                        setNotes(s.instructor_notes || "");
                        setRecommended(s.recommended_practice || "");
                      }}
                      className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-xs dark:border-slate-700"
                    >
                      <MessageSquarePlus className="h-3.5 w-3.5" />
                      Review
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
