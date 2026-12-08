import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import CanvasAnalyticsCharts from "../components/CanvasAnalyticsCharts";
import { API_URL, authFetch } from "../auth/api";
import { fetchQuizHistory } from "../quizApi";

export default function Reports() {
  const [profile, setProfile] = useState(null);
  const [summary, setSummary] = useState({ xp: 0, ecoCoins: 0, streak: 0, levelsPassed: 0, unlockedBadgesCount: 0 });
  const [analytics, setAnalytics] = useState({ topics: [], weakTopics: [], missionsCompleted: 0, challengesApproved: 0 });
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      authFetch(`${API_URL}/profile`).then((r) => r.json().then((d) => ({ ok: r.ok, d }))),
      authFetch(`${API_URL}/gamification/summary`).then((r) => r.json().then((d) => ({ ok: r.ok, d }))),
      authFetch(`${API_URL}/analytics/me`).then((r) => r.json().then((d) => ({ ok: r.ok, d }))),
      fetchQuizHistory().catch(() => []),
    ])
      .then(([profRes, sumRes, anaRes, histRows]) => {
        if (cancelled) return;
        if (profRes.ok) setProfile(profRes.d.user);
        if (sumRes.ok) setSummary(sumRes.d);
        if (anaRes.ok) setAnalytics(anaRes.d);
        setAttempts(histRows || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Unable to load report data.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const downloadReport = async (format) => {
    setError("");
    try {
      const res = await authFetch(`${API_URL}/analytics/export?format=${format}`);
      const text = await res.text();
      if (!res.ok) throw new Error("Unable to export report.");
      const blob = new Blob([text], { type: format === "csv" ? "text/csv" : "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ecoquest_progress_report.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl px-4 pb-12">
        <AccountHeader user={{ name: profile?.name || "Reports", ecoPoints: summary.xp, badges: summary.unlockedBadgesCount }} />

        <nav
          className="no-print mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg"
          style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
        >
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
          <Link to="/quiz/history" className="nav-link">Quiz History</Link>
          <Link to="/badges" className="nav-link">Badges</Link>
          <Link to="/challenges" className="nav-link">Challenges</Link>
          <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
          <span className="nav-link active" aria-current="page">Reports</span>
          <Link to="/profile" className="nav-link">Profile</Link>
        </nav>

        <main className="mt-6 space-y-6">
          <section
            className="flex flex-wrap items-center justify-between gap-4 rounded-3xl p-6 sm:p-8"
            style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))", border: "1px solid var(--border-subtle)" }}
          >
            <div>
              <h1 className="text-3xl font-extrabold">Progress Reports &amp; Exports 📊</h1>
              <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
                Download your verified EcoQuest analytics as CSV, JSON, or a printable PDF summary.
              </p>
            </div>
            <div className="no-print flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => downloadReport("csv")}
                className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800"
              >
                ⬇ Download CSV
              </button>
              <button
                type="button"
                onClick={() => downloadReport("json")}
                className="rounded-xl bg-slate-700 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
              >
                ⬇ Download JSON
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="rounded-xl bg-cyan-700 px-4 py-2 text-sm font-semibold text-white hover:bg-cyan-800"
              >
                🖨 Print / Save PDF
              </button>
            </div>
          </section>

          {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}

          {loading ? (
            <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Generating report preview…</p>
          ) : (
            <>
              <section
                className="rounded-3xl p-6 sm:p-8 space-y-6"
                style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-4" style={{ borderColor: "var(--border-subtle)" }}>
                  <div>
                    <h2 className="text-xl font-bold">Student Progress Summary</h2>
                    {profile && (
                      <p className="text-sm" style={{ color: "var(--muted)" }}>
                        {profile.name} ({profile.email})
                      </p>
                    )}
                  </div>
                  <span className="text-xs" style={{ color: "var(--muted)" }}>
                    Generated: {new Date().toLocaleDateString()}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
                  {[
                    ["Total XP", summary.xp, "🌱"],
                    ["Eco Coins", summary.ecoCoins, "🪙"],
                    ["Levels Passed", `${summary.levelsPassed}/100`, "🎯"],
                    ["Day Streak", `${summary.streak} 🔥`, "📅"],
                    ["Badges", summary.unlockedBadgesCount, "🏅"],
                  ].map(([label, val, icon]) => (
                    <div key={label} className="rounded-2xl p-4 text-center" style={{ background: "rgba(22,163,74,0.08)" }}>
                      <div className="text-xl">{icon}</div>
                      <div className="mt-1 text-lg font-bold" style={{ color: "var(--primary)" }}>{val}</div>
                      <div className="text-xs" style={{ color: "var(--muted)" }}>{label}</div>
                    </div>
                  ))}
                </div>

                <CanvasAnalyticsCharts topics={analytics.topics || []} attempts={attempts} />
              </section>

              <section
                className="rounded-3xl p-6 sm:p-8 space-y-4"
                style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
              >
                <h2 className="text-xl font-bold">Topic-Wise Breakdown</h2>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-left text-sm">
                    <thead className="border-b border-stone-200 text-stone-600">
                      <tr>
                        <th className="py-2 pr-4">Topic</th>
                        <th className="py-2 pr-4">Attempts</th>
                        <th className="py-2 pr-4">Accuracy</th>
                        <th className="py-2 pr-4">Avg Score</th>
                        <th className="py-2 pr-4">Best Score</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(analytics.topics || []).map((t) => (
                        <tr key={t.category} className="border-b border-stone-100">
                          <td className="py-2 pr-4 font-medium">{t.categoryName}</td>
                          <td className="py-2 pr-4">{t.attempts}</td>
                          <td className="py-2 pr-4">{t.accuracy}% {t.accuracy < 70 ? "⚠️" : "✅"}</td>
                          <td className="py-2 pr-4">{t.avgScore}%</td>
                          <td className="py-2 pr-4">{t.bestScore}%</td>
                        </tr>
                      ))}
                      {(!analytics.topics || analytics.topics.length === 0) && (
                        <tr>
                          <td colSpan={5} className="py-4 text-center text-stone-500">
                            No topic analytics yet. Complete a quiz to populate your report.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
