import React, { useCallback, useEffect, useState } from "react";
import { Megaphone, Plus, Power, Trash2 } from "lucide-react";
import {
  ecosystemApi,
  type AnnouncementItem,
  type ManagedCourse,
} from "../api/ecosystem";

export function CoursesAdminPanel() {
  const [courses, setCourses] = useState<ManagedCourse[]>([]);
  const [announcements, setAnnouncements] = useState<AnnouncementItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // New Course Form
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [vehicleType, setVehicleType] = useState<"car" | "two_wheeler">("car");
  const [fee, setFee] = useState(5000);
  const [lessons, setLessons] = useState(15);
  const [duration, setDuration] = useState(45);
  const [validity, setValidity] = useState(90);
  const [includesRto, setIncludesRto] = useState(false);

  // New Announcement Form
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [annAudience, setAnnAudience] = useState<"all" | "student" | "instructor">("all");

  const loadAll = useCallback(async () => {
    try {
      const [cList, aList] = await Promise.all([
        ecosystemApi.manageCourses(),
        ecosystemApi.listAnnouncements(undefined, true),
      ]);
      setCourses(cList);
      setAnnouncements(aList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load courses & announcements.");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await ecosystemApi.createCourse({
        code,
        name,
        vehicle_type: vehicleType,
        base_fee_inr: fee,
        lessons_count: lessons,
        lesson_duration_minutes: duration,
        includes_rto: includesRto,
        validity_days: validity,
      });
      setCode("");
      setName("");
      setNotice("Course created.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create course.");
    }
  };

  const handleToggleCourse = async (c: ManagedCourse) => {
    setError(null);
    try {
      await ecosystemApi.updateCourse(c.id, { is_active: !c.is_active });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update course.");
    }
  };

  const handleDeleteCourse = async (c: ManagedCourse) => {
    setError(null);
    try {
      const res = await ecosystemApi.deleteOrDeactivateCourse(c.id);
      setNotice(`Course ${c.name} ${res.result}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete course.");
    }
  };

  const handleCreateAnnouncement = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await ecosystemApi.createAnnouncement({
        title: annTitle,
        body: annBody,
        audience: annAudience,
      });
      setAnnTitle("");
      setAnnBody("");
      setNotice("Announcement published.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not publish announcement.");
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {/* Course Management */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-base font-semibold">Course Catalog & Pricing Management</h2>
        <form onSubmit={handleCreateCourse} className="mt-4 grid gap-3 sm:grid-cols-4">
          <input
            required
            placeholder="Code (e.g. SUV_PRO)"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            required
            placeholder="Course Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <select
            value={vehicleType}
            onChange={(e) => setVehicleType(e.target.value as "car" | "two_wheeler")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="car">Car</option>
            <option value="two_wheeler">Two-Wheeler</option>
          </select>
          <input
            type="number"
            min={100}
            value={fee}
            onChange={(e) => setFee(Number(e.target.value))}
            placeholder="Fee (INR)"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="number"
            min={1}
            value={lessons}
            onChange={(e) => setLessons(Number(e.target.value))}
            placeholder="Lessons"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="number"
            min={15}
            value={duration}
            onChange={(e) => setDuration(Number(e.target.value))}
            placeholder="Minutes/lesson"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            type="number"
            min={7}
            value={validity}
            onChange={(e) => setValidity(Number(e.target.value))}
            placeholder="Validity (days)"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="flex items-center justify-between gap-2">
            <label className="flex items-center gap-1.5 text-xs">
              <input
                type="checkbox"
                checked={includesRto}
                onChange={(e) => setIncludesRto(e.target.checked)}
              />
              RTO Help
            </label>
            <button
              type="submit"
              className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Course
            </button>
          </div>
        </form>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                <th className="py-2">Course</th>
                <th>Fee</th>
                <th>Lessons</th>
                <th>Validity</th>
                <th>Status</th>
                <th className="text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {courses.map((c) => (
                <tr key={c.id} className="border-b border-slate-100 dark:border-slate-800/60">
                  <td className="py-2 font-medium">
                    {c.name} <span className="text-slate-400">({c.code})</span>
                  </td>
                  <td>₹{c.base_fee_inr.toLocaleString("en-IN")}</td>
                  <td>
                    {c.lessons_count} × {c.lesson_duration_minutes}m
                  </td>
                  <td>{c.validity_days} days</td>
                  <td>{c.is_active ? "Active" : "Inactive"}</td>
                  <td className="py-2 text-right">
                    <button
                      type="button"
                      onClick={() => void handleToggleCourse(c)}
                      className="mr-2 inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-50 dark:border-slate-700"
                    >
                      <Power className="h-3 w-3" />
                      {c.is_active ? "Deactivate" : "Activate"}
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDeleteCourse(c)}
                      className="inline-flex items-center gap-1 rounded border border-red-200 px-2 py-1 text-red-600 hover:bg-red-50 dark:border-red-900"
                    >
                      <Trash2 className="h-3 w-3" />
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Announcements & Website Content */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <Megaphone className="h-4 w-4 text-blue-600" />
          Website Content & Announcements
        </h2>
        <form onSubmit={handleCreateAnnouncement} className="mt-4 grid gap-3 sm:grid-cols-4">
          <input
            required
            placeholder="Announcement title"
            value={annTitle}
            onChange={(e) => setAnnTitle(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <input
            required
            placeholder="Message body"
            value={annBody}
            onChange={(e) => setAnnBody(e.target.value)}
            className="sm:col-span-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <div className="flex gap-2">
            <select
              value={annAudience}
              onChange={(e) => setAnnAudience(e.target.value as "all" | "student" | "instructor")}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="all">All</option>
              <option value="student">Students</option>
              <option value="instructor">Instructors</option>
            </select>
            <button
              type="submit"
              className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              Publish
            </button>
          </div>
        </form>
        <div className="mt-4 space-y-2">
          {announcements.map((a) => (
            <div
              key={a.id}
              className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
            >
              <div>
                <span className="font-semibold">{a.title}</span>{" "}
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase dark:bg-slate-800">
                  {a.audience}
                </span>
                <p className="text-slate-500">{a.body}</p>
              </div>
              <button
                type="button"
                onClick={async () => {
                  await ecosystemApi.deleteAnnouncement(a.id);
                  await loadAll();
                }}
                className="text-red-600 hover:underline"
              >
                Delete
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
