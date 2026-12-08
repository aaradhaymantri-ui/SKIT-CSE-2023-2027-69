import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL, authFetch } from "../auth/api";

const PERIODS = [
  { value: "weekly", label: "This Week" },
  { value: "monthly", label: "This Month" },
  { value: "allTime", label: "All Time" },
];

export default function Leaderboard() {
  const [period, setPeriod] = useState("allTime");
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadLeaderboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await authFetch(`${API_URL}/leaderboard?period=${period}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to load leaderboard.");
      setEntries(data.entries || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [period]);

  useEffect(() => {
    loadLeaderboard();
  }, [loadLeaderboard]);

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-5xl px-4 pb-12">
        <AccountHeader user={{ name: "Leaderboard", ecoPoints: 0 }} />
        <nav className="mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
          <Link to="/quiz/history" className="nav-link">Quiz History</Link>
          <Link to="/badges" className="nav-link">Badges</Link>
          <Link to="/challenges" className="nav-link">Challenges</Link>
          <span className="nav-link active" aria-current="page">Leaderboard</span>
          <Link to="/reports" className="nav-link">Reports</Link>
          <Link to="/profile" className="nav-link">Profile</Link>
        </nav>

        <main className="mt-6 space-y-6">
          <section className="flex flex-wrap items-center justify-between gap-4 rounded-3xl p-6" style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))" }}>
            <div>
              <h1 className="text-3xl font-extrabold">Eco Leaderboard 🏆</h1>
              <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>Ranked by verified XP earned from quizzes, missions, and approved challenges.</p>
            </div>
            <div className="flex gap-2">
              {PERIODS.map((p) => (
                <button
                  key={p.value}
                  type="button"
                  onClick={() => setPeriod(p.value)}
                  className={`rounded-full px-4 py-2 text-sm font-semibold ${period === p.value ? "bg-emerald-700 text-white" : "bg-white text-stone-700"}`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </section>

          {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}

          {loading ? (
            <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading rankings…</p>
          ) : (
            <div className="overflow-x-auto rounded-2xl border border-stone-200 bg-white shadow-sm">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-stone-100 text-stone-700">
                  <tr>
                    <th className="p-3">Rank</th>
                    <th className="p-3">Learner</th>
                    <th className="p-3">XP</th>
                    <th className="p-3">Eco Coins</th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map((row) => (
                    <tr key={row.id} className={`border-t border-stone-100 ${row.isCurrentUser ? "bg-emerald-50 font-semibold" : ""}`}>
                      <td className="p-3">#{row.rank}</td>
                      <td className="p-3">{row.name} {row.isCurrentUser ? "(You)" : ""}</td>
                      <td className="p-3">{row.xp}</td>
                      <td className="p-3">{row.ecoCoins} 🪙</td>
                    </tr>
                  ))}
                  {entries.length === 0 && (
                    <tr><td colSpan={4} className="p-6 text-center text-stone-500">No leaderboard entries yet.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
