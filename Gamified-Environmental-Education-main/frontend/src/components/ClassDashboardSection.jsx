import React, { useCallback, useEffect, useState } from "react";
import { API_URL, authFetch } from "../auth/api";

export default function ClassDashboardSection({ onStatus }) {
  const [selectedClass, setSelectedClass] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editingStudent, setEditingStudent] = useState(null);
  const [classDraft, setClassDraft] = useState("");
  const [schoolDraft, setSchoolDraft] = useState("");

  const loadClassData = useCallback(async () => {
    setLoading(true);
    try {
      const qs = selectedClass ? `?className=${encodeURIComponent(selectedClass)}` : "";
      const res = await authFetch(`${API_URL}/admin/class-dashboard${qs}`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Unable to load class dashboard.");
      setData(body);
    } catch (err) {
      onStatus?.({ error: err.message });
    } finally {
      setLoading(false);
    }
  }, [selectedClass, onStatus]);

  useEffect(() => {
    loadClassData();
  }, [loadClassData]);

  const saveStudentClass = async (e) => {
    e.preventDefault();
    if (!editingStudent) return;
    onStatus?.({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}/admin/students/${editingStudent.id}/class`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ className: classDraft, school: schoolDraft }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Unable to update student class.");
      setEditingStudent(null);
      onStatus?.({ message: `Updated class assignment for ${body.student.name}.` });
      await loadClassData();
    } catch (err) {
      onStatus?.({ error: err.message });
    }
  };

  if (loading) {
    return <p className="rounded-xl bg-slate-800 p-4 text-sm">Loading Class Dashboard…</p>;
  }

  const ov = data?.overview || {};
  const classes = data?.classes || [];
  const students = data?.students || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-sky-300">Class Dashboard</h2>
          <p className="text-xs text-slate-400">
            Monitor student progress by class, compare quiz pass rates, and assign students to classes.
          </p>
        </div>
        <select
          aria-label="Filter by class"
          value={selectedClass}
          onChange={(e) => setSelectedClass(e.target.value)}
          className="rounded-lg bg-slate-800 px-3 py-2 text-sm text-white"
        >
          <option value="">All Classes ({classes.length})</option>
          {classes.map((cls) => (
            <option key={cls.className} value={cls.className}>
              {cls.className} ({cls.studentCount} students)
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          ["Students", ov.totalStudents ?? 0],
          ["Quiz Attempts", ov.totalQuizAttempts ?? 0],
          ["Quiz Pass Rate", `${ov.quizPassRate ?? 0}%`],
          ["Avg Quiz Score", `${ov.overallAvgScore ?? 0}%`],
        ].map(([label, val]) => (
          <div key={label} className="rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-center">
            <div className="text-2xl font-bold text-sky-400">{val}</div>
            <div className="text-xs text-slate-400">{label}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {classes.map((cls) => (
          <button
            key={cls.className}
            type="button"
            onClick={() => setSelectedClass(selectedClass === cls.className ? "" : cls.className)}
            className={`rounded-xl border p-4 text-left transition ${
              selectedClass === cls.className
                ? "border-sky-500 bg-sky-950/40"
                : "border-slate-700 bg-slate-900/80 hover:border-slate-500"
            }`}
          >
            <div className="flex items-center justify-between">
              <strong className="text-base">{cls.className}</strong>
              <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
                {cls.studentCount} students
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-400">
              Avg XP: {cls.avgXp} · Avg Score: {cls.avgQuizScore}% · Pass Rate: {cls.quizPassRate}%
            </p>
            <p className="mt-1 text-xs text-emerald-300">
              Missions: {cls.missionsCompleted} · Approved Challenges: {cls.challengesApproved}
            </p>
          </button>
        ))}
      </div>

      {editingStudent && (
        <form
          onSubmit={saveStudentClass}
          className="flex flex-wrap items-end gap-3 rounded-xl border border-sky-700 bg-slate-900 p-4"
        >
          <div className="text-sm font-semibold text-sky-300">Assign Class for {editingStudent.name}</div>
          <input
            type="text"
            placeholder="Class (e.g. Grade 8-A)"
            value={classDraft}
            onChange={(e) => setClassDraft(e.target.value)}
            className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
          />
          <input
            type="text"
            placeholder="School (optional)"
            value={schoolDraft}
            onChange={(e) => setSchoolDraft(e.target.value)}
            className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
          />
          <button type="submit" className="rounded bg-emerald-600 px-3 py-1.5 text-sm font-semibold text-white">
            Save
          </button>
          <button
            type="button"
            onClick={() => setEditingStudent(null)}
            className="rounded bg-slate-700 px-3 py-1.5 text-sm text-white"
          >
            Cancel
          </button>
        </form>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-700 bg-slate-900/80">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-800 text-slate-200">
            <tr>
              <th className="p-3">Student</th>
              <th className="p-3">Class / School</th>
              <th className="p-3">XP / Coins</th>
              <th className="p-3">Levels Passed</th>
              <th className="p-3">Avg Quiz</th>
              <th className="p-3">Missions &amp; Challenges</th>
              <th className="p-3">Action</th>
            </tr>
          </thead>
          <tbody>
            {students.map((stu) => (
              <tr key={stu.id} className="border-t border-slate-700">
                <td className="p-3">
                  <div className="font-semibold">{stu.name}</div>
                  <div className="text-xs text-slate-400">{stu.email}</div>
                </td>
                <td className="p-3">
                  <div>{stu.className}</div>
                  {stu.school && <div className="text-xs text-slate-400">{stu.school}</div>}
                </td>
                <td className="p-3">{stu.xp} XP · {stu.ecoCoins} 🪙</td>
                <td className="p-3">{stu.levelsPassed}</td>
                <td className="p-3">
                  {stu.quizAttempts > 0 ? `${stu.avgScore}% (${stu.quizAttempts})` : "—"}
                </td>
                <td className="p-3">
                  {stu.missionsCompleted} missions · {stu.challengesApproved} challenges
                </td>
                <td className="p-3">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingStudent(stu);
                      setClassDraft(stu.className === "Unassigned" ? "" : stu.className);
                      setSchoolDraft(stu.school || "");
                    }}
                    className="rounded bg-sky-700 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    Assign Class
                  </button>
                </td>
              </tr>
            ))}
            {students.length === 0 && (
              <tr>
                <td colSpan={7} className="p-4 text-center text-slate-400">No students match this class filter.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
