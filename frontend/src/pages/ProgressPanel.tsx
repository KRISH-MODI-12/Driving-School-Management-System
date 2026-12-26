import React, { useEffect, useState } from "react";
import { Award, CheckCircle2, ClipboardCheck } from "lucide-react";
import { progressApi } from "../api/finance";
import { studentsApi } from "../api/students";
import type { SkillRating, StudentProgressSummary } from "../types/finance";
import type { Student } from "../types/student";

export function ProgressPanel() {
  const [students, setStudents] = useState<Student[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState<string>("");
  const [summary, setSummary] = useState<StudentProgressSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [skillForm, setSkillForm] = useState({
    skill_name: "Basic vehicle controls",
    rating: "learning" as SkillRating,
    notes: "",
    recommendation: "",
  });

  const [theoryForm, setTheoryForm] = useState({
    question_count: 30,
    correct_answers: 24,
    notes: "",
  });

  useEffect(() => {
    studentsApi
      .list({ page: 1, page_size: 100 })
      .then((res) => setStudents(res.items))
      .catch(() => {});
  }, []);

  async function loadProgress(studentId: number) {
    setError(null);
    try {
      setSummary(await progressApi.getStudentProgress(studentId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load student progress.");
    }
  }

  async function handleAddAssessment(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedStudentId) return;
    setError(null);
    try {
      await progressApi.recordAssessment({
        student_id: Number(selectedStudentId),
        skill_name: skillForm.skill_name,
        rating: skillForm.rating,
        notes: skillForm.notes || undefined,
        recommendation: skillForm.recommendation || undefined,
      });
      setSkillForm({ ...skillForm, notes: "", recommendation: "" });
      await loadProgress(Number(selectedStudentId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record assessment.");
    }
  }

  async function handleAddTheoryTest(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedStudentId) return;
    setError(null);
    try {
      await progressApi.recordTheoryTest({
        student_id: Number(selectedStudentId),
        question_count: theoryForm.question_count,
        correct_answers: theoryForm.correct_answers,
        notes: theoryForm.notes || undefined,
      });
      setTheoryForm({ ...theoryForm, notes: "" });
      await loadProgress(Number(selectedStudentId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record theory test.");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <select
          value={selectedStudentId}
          onChange={(e) => {
            setSelectedStudentId(e.target.value);
            if (e.target.value) void loadProgress(Number(e.target.value));
            else setSummary(null);
          }}
          className="min-w-[260px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">Select Student to View / Assess Progress...</option>
          {students.map((s) => (
            <option key={s.id} value={s.id}>
              {s.full_name} ({s.student_code})
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}

      {summary && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Skill Assessment Form */}
            <form
              onSubmit={(e) => void handleAddAssessment(e)}
              className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            >
              <h3 className="flex items-center gap-2 text-sm font-semibold">
                <ClipboardCheck className="h-4 w-4 text-brand-600" />
                Record Driving Skill Assessment
              </h3>
              <select
                value={skillForm.skill_name}
                onChange={(e) => setSkillForm({ ...skillForm, skill_name: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                {summary.standard_skills.map((sk) => (
                  <option key={sk} value={sk}>
                    {sk}
                  </option>
                ))}
              </select>
              <select
                value={skillForm.rating}
                onChange={(e) =>
                  setSkillForm({ ...skillForm, rating: e.target.value as SkillRating })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="not_started">Not Started</option>
                <option value="learning">Learning</option>
                <option value="needs_practice">Needs Practice</option>
                <option value="competent">Competent</option>
              </select>
              <input
                type="text"
                placeholder="Instructor observation notes"
                value={skillForm.notes}
                onChange={(e) => setSkillForm({ ...skillForm, notes: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                Save Assessment
              </button>
            </form>

            {/* Theory Test Form */}
            <form
              onSubmit={(e) => void handleAddTheoryTest(e)}
              className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            >
              <h3 className="flex items-center gap-2 text-sm font-semibold">
                <Award className="h-4 w-4 text-brand-600" />
                Record Theory Test Result
              </h3>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs text-slate-500">Questions</label>
                  <input
                    type="number"
                    min={1}
                    max={200}
                    required
                    value={theoryForm.question_count}
                    onChange={(e) =>
                      setTheoryForm({ ...theoryForm, question_count: Number(e.target.value) })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-500">Correct Answers</label>
                  <input
                    type="number"
                    min={0}
                    max={200}
                    required
                    value={theoryForm.correct_answers}
                    onChange={(e) =>
                      setTheoryForm({ ...theoryForm, correct_answers: Number(e.target.value) })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
              </div>
              <input
                type="text"
                placeholder="Notes"
                value={theoryForm.notes}
                onChange={(e) => setTheoryForm({ ...theoryForm, notes: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                Save Theory Test
              </button>
            </form>
          </div>

          {/* Skill Matrix */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="mb-3 text-sm font-semibold">Driving Skill Matrix</h3>
            <div className="grid gap-2 sm:grid-cols-3">
              {summary.standard_skills.map((sk) => {
                const latest = summary.latest_skills[sk];
                return (
                  <div
                    key={sk}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <span>{sk}</span>
                    <span className="font-semibold capitalize text-brand-600">
                      {latest ? latest.rating.replace("_", " ") : "not started"}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Theory Test History */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="mb-3 text-sm font-semibold">Theory Test Attempts</h3>
            {summary.theory_tests.length === 0 ? (
              <p className="text-xs text-slate-500">No theory tests recorded yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
                {summary.theory_tests.map((t) => (
                  <li key={t.id} className="flex items-center justify-between py-2">
                    <span>
                      Attempt #{t.attempt_number} · {t.test_date} · {t.correct_answers}/
                      {t.question_count} ({t.score_percent}%)
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 font-semibold ${
                        t.passed ? "text-emerald-600" : "text-red-600"
                      }`}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {t.passed ? "PASSED" : "FAILED"}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
