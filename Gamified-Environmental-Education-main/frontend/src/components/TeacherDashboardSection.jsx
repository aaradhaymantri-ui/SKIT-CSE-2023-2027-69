import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { API_URL, authFetch } from "../auth/api";

export default function TeacherDashboardSection({ onStatus }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [missionForm, setMissionForm] = useState({
    title: "",
    description: "",
    frequency: "daily",
    points: 25,
    className: "All Classes",
  });

  const loadTeacherData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await authFetch(`${API_URL}/admin/teacher-dashboard`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Unable to load teacher dashboard.");
      setData(body);
    } catch (err) {
      onStatus?.({ error: err.message });
    } finally {
      setLoading(false);
    }
  }, [onStatus]);

  useEffect(() => {
    loadTeacherData();
  }, [loadTeacherData]);

  const createMission = async (e) => {
    e.preventDefault();
    onStatus?.({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}/admin/missions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...missionForm, points: Number(missionForm.points || 25) }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Could not create mission.");
      setMissionForm({ title: "", description: "", frequency: "daily", points: 25, className: "All Classes" });
      onStatus?.({ message: "Eco Action Mission created." });
      await loadTeacherData();
    } catch (err) {
      onStatus?.({ error: err.message });
    }
  };

  const toggleMission = async (mission) => {
    onStatus?.({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}/admin/missions/${mission.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active: !mission.active }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Could not update mission.");
      onStatus?.({ message: `Mission ${body.mission.active ? "enabled" : "paused"}.` });
      await loadTeacherData();
    } catch (err) {
      onStatus?.({ error: err.message });
    }
  };

  if (loading) {
    return <p className="rounded-xl bg-slate-800 p-4 text-sm">Loading Teacher Dashboard…</p>;
  }

  const ov = data?.overview || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-emerald-300">Teacher Dashboard</h2>
          <p className="text-xs text-slate-400">
            Monitor student progress, spot learners needing support, and assign Eco Action Missions.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/class-dashboard" className="rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white">
            Open Class Dashboard
          </Link>
          <Link to="/game-creator" className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white">
            Open Game Creator
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {[
          ["Students", ov.totalStudents ?? 0],
          ["Classes", ov.totalClasses ?? 0],
          ["Pass Rate", `${ov.passRate ?? 0}%`],
          ["Pending Reviews", ov.pendingReviews ?? 0],
          ["Active Missions", ov.activeMissions ?? 0],
          ["Custom Games", ov.customGamesCount ?? 0],
        ].map(([label, val]) => (
          <div key={label} className="rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-center">
            <div className="text-xl font-bold text-emerald-400">{val}</div>
            <div className="text-xs text-slate-400">{label}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4 space-y-3">
          <h3 className="text-base font-bold text-amber-300">Students Needing Support</h3>
          {(data?.needsSupport || []).length === 0 ? (
            <p className="text-sm text-slate-400">All active students are meeting quiz mastery targets.</p>
          ) : (
            <div className="space-y-2">
              {data.needsSupport.map((stu) => (
                <div key={stu.id} className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/50 p-2.5 text-sm">
                  <div>
                    <p className="font-semibold">{stu.name}</p>
                    <p className="text-xs text-slate-400">{stu.className} · {stu.email}</p>
                  </div>
                  <div className="text-right text-xs">
                    <span className="block font-bold text-rose-300">
                      {stu.quizAttempts === 0 ? "No quizzes yet" : `${stu.avgScore}% avg`}
                    </span>
                    <span className="text-slate-400">{stu.xp} XP</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4 space-y-3">
          <h3 className="text-base font-bold text-sky-300">Top Performing Students</h3>
          {(data?.topStudents || []).length === 0 ? (
            <p className="text-sm text-slate-400">No students enrolled yet.</p>
          ) : (
            <div className="space-y-2">
              {data.topStudents.map((stu, idx) => (
                <div key={stu.id} className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/50 p-2.5 text-sm">
                  <div>
                    <p className="font-semibold">#{idx + 1} {stu.name}</p>
                    <p className="text-xs text-slate-400">{stu.className} · {stu.levelsPassed} levels · {stu.challengesApproved} challenges</p>
                  </div>
                  <span className="rounded-full bg-emerald-900/70 px-2.5 py-0.5 text-xs font-bold text-emerald-300">
                    {stu.xp} XP
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-4 space-y-4">
        <h3 className="text-base font-bold text-emerald-300">Assign Eco Action Missions</h3>
        <form onSubmit={createMission} className="grid gap-3 sm:grid-cols-4">
          <input
            type="text"
            placeholder="Mission title"
            value={missionForm.title}
            onChange={(e) => setMissionForm({ ...missionForm, title: e.target.value })}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            required
          />
          <input
            type="text"
            placeholder="Class (e.g. Class 8A)"
            value={missionForm.className}
            onChange={(e) => setMissionForm({ ...missionForm, className: e.target.value })}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
          <select
            value={missionForm.frequency}
            onChange={(e) => setMissionForm({ ...missionForm, frequency: e.target.value })}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
          >
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
          </select>
          <input
            type="number"
            min={5}
            max={500}
            placeholder="Points"
            value={missionForm.points}
            onChange={(e) => setMissionForm({ ...missionForm, points: e.target.value })}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
          <input
            type="text"
            placeholder="Mission instructions for students…"
            value={missionForm.description}
            onChange={(e) => setMissionForm({ ...missionForm, description: e.target.value })}
            className="sm:col-span-3 rounded bg-slate-800 px-3 py-2 text-sm text-white"
            required
          />
          <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-semibold text-white">
            Create Mission
          </button>
        </form>

        <div className="space-y-2">
          {(data?.missions || []).map((m) => (
            <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/50 p-3 text-sm">
              <div>
                <strong>{m.title}</strong>
                <p className="text-xs text-slate-400">
                  {m.frequency} · {m.className} · +{m.points} pts · {m.active ? "Active" : "Paused"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => toggleMission(m)}
                className="rounded bg-amber-600 px-3 py-1 text-xs font-semibold text-white"
              >
                {m.active ? "Pause" : "Activate"}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
