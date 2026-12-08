import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import AccountHeader from "../components/AccountHeader";
import CanvasAnalyticsCharts from "../components/CanvasAnalyticsCharts";
import { API_URL, authFetch } from "../auth/api";
import { fetchQuizHistory } from "../quizApi";

const emptySummary = { xp: 0, ecoCoins: 0, streak: 0, levelsPassed: 0, unlockedBadgesCount: 0, badges: [], recentTransactions: [] };

export default function Profile() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [summary, setSummary] = useState(emptySummary);
  const [analytics, setAnalytics] = useState({ topics: [], weakTopics: [] });
  const [attempts, setAttempts] = useState([]);
  const [analytics, setAnalytics] = useState({ topics: [], weakTopics: [], revisionRecommendations: [] });
  const [recoveryQuestion, setRecoveryQuestion] = useState("");
  const [recoveryAnswer, setRecoveryAnswer] = useState("");
  const [backupCode, setBackupCode] = useState("");
  const [recoveryMsg, setRecoveryMsg] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadProfile() {
      try {
        const response = await authFetch(`${API_URL}/profile`);
        const data = await response.json();
        if (response.status === 401) {
          localStorage.removeItem("currentUser");
          localStorage.removeItem("userName");
          navigate("/signin", { replace: true });
          return;
        }
        if (!response.ok) throw new Error(data.error || "Could not load your profile.");
        if (cancelled) return;
        setProfile(data.user);

        const [sumRes, anaRes, histRows] = await Promise.all([
          authFetch(`${API_URL}/gamification/summary`),
          authFetch(`${API_URL}/analytics/me`),
          fetchQuizHistory().catch(() => []),
        ]);
        const [sumData, anaData] = await Promise.all([sumRes.json(), anaRes.json()]);
        if (!cancelled && sumRes.ok) setSummary(sumData);
        if (!cancelled && anaRes.ok) setAnalytics(anaData);
        if (!cancelled) setAttempts(histRows || []);
      } catch (loadError) {
        console.error("Could not load signed-in profile.", loadError);
        if (!cancelled) setError(loadError.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadProfile();
    return () => { cancelled = true; };
  }, [navigate]);

  const handleSaveRecovery = async (e) => {
    e.preventDefault();
    setRecoveryMsg("");
    setError("");
    try {
      const res = await authFetch(`${API_URL}/auth/recovery/setup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ recoveryQuestion, recoveryAnswer }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to save recovery settings.");
      setBackupCode(data.backupCode);
      setRecoveryMsg("Recovery question saved. Store your one-time backup code safely.");
      setRecoveryAnswer("");
    } catch (err) {
      setError(err.message);
    }
  };

  const downloadReport = async (format) => {
    try {
      const res = await authFetch(`${API_URL}/analytics/export?format=${format}`);
      if (!res.ok) throw new Error("Unable to export report.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ecoquest_progress.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  };

  const headerUser = profile
    ? { name: profile.name, ecoPoints: summary.xp, badges: summary.unlockedBadgesCount }
    : { name: "Your profile", ecoPoints: 0 };

  return (
    <div className="min-h-screen font-sans relative" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl px-4 pb-10">
        <AccountHeader user={headerUser} activeTab="profile" />
        <nav className="mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
          <Link to="/quiz/history" className="nav-link">Quiz History</Link>
          <Link to="/badges" className="nav-link">Badges</Link>
          <Link to="/challenges" className="nav-link">Challenges</Link>
          <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
          <Link to="/reports" className="nav-link">Reports</Link>
          <span className="nav-link active" aria-current="page">Profile</span>
        </nav>

        <main className="mt-6 space-y-6">
          <section className="rounded-3xl p-6 sm:p-8" style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))", border: "1px solid rgba(0,0,0,0.06)" }}>
            <p className="text-sm font-semibold uppercase tracking-wider" style={{ color: "var(--primary)" }}>Personal account</p>
            <h1 className="mt-2 text-3xl font-extrabold">Your profile & progress</h1>
            <p className="mt-2" style={{ color: "var(--muted)" }}>Manage account recovery, badges, and topic-wise analytics.</p>
          </section>

          {loading && <p role="status" className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading your profile…</p>}
          {error && <p role="alert" className="rounded-2xl bg-red-50 p-4 text-red-700">{error}</p>}

          {!loading && profile && (
            <>
              <section className="rounded-3xl p-6 sm:p-8" style={{ background: "var(--panel)", border: "1px solid rgba(0,0,0,0.06)" }}>
                <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex items-center gap-4">
                    <div className="flex h-16 w-16 items-center justify-center rounded-full text-2xl font-bold text-white" style={{ background: "var(--primary)" }}>
                      {profile.name?.charAt(0)?.toUpperCase() || "U"}
                    </div>
                    <div>
                      <h2 className="text-2xl font-bold">{profile.name}</h2>
                      <p style={{ color: "var(--muted)" }}>{profile.email} · {profile.phone || "No phone"}</p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" onClick={() => downloadReport("csv")} className="rounded-xl bg-emerald-700 px-3.5 py-2 text-xs font-semibold text-white">Export CSV</button>
                    <button type="button" onClick={() => downloadReport("xlsx")} className="rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white">Export Excel</button>
                    <button type="button" onClick={() => downloadReport("pdf")} className="rounded-xl bg-rose-700 px-3.5 py-2 text-xs font-semibold text-white">Export PDF</button>
                    <button type="button" onClick={() => downloadReport("json")} className="rounded-xl bg-slate-700 px-3.5 py-2 text-xs font-semibold text-white">Export JSON</button>
                  </div>
                </div>

                <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
                  {[
                    ["Total XP", summary.xp, "🌱"],
                    ["Eco Coins", summary.ecoCoins, "🪙"],
                    ["Levels Passed", `${summary.levelsPassed}/100`, "🎯"],
                    ["Day Streak", `${summary.streak} 🔥`, "📅"],
                  ].map(([label, value, icon]) => (
                    <div key={label} className="rounded-2xl p-4 text-center" style={{ background: "rgba(22,163,74,0.07)" }}>
                      <div className="text-2xl">{icon}</div>
                      <div className="mt-1 text-xl font-bold" style={{ color: "var(--primary)" }}>{value}</div>
                      <div className="text-xs" style={{ color: "var(--muted)" }}>{label}</div>
                    </div>
                  ))}
                </div>
              </section>

              <section className="rounded-3xl p-6 sm:p-8 space-y-5" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-xl font-bold">Topic-Wise Quiz Analytics</h2>
                  <Link to="/reports" className="text-xs font-semibold" style={{ color: "var(--primary)" }}>
                    Open Full Reports Page →
                  </Link>
                </div>
                <CanvasAnalyticsCharts topics={analytics.topics || []} attempts={attempts} />
                {analytics.topics?.length === 0 ? (
                  <p className="mt-2 text-sm text-stone-600">Complete a quiz level to see topic-wise progress and weak-topic highlights.</p>
                ) : (
                  <div className="mt-4 overflow-x-auto">
                    <table className="min-w-full text-left text-sm">
                      <thead className="border-b border-stone-200 text-stone-600">
                        <tr>
                          <th className="py-2 pr-4">Topic</th>
                          <th className="py-2 pr-4">Attempts</th>
                          <th className="py-2 pr-4">Accuracy</th>
                          <th className="py-2 pr-4">Best Score</th>
                        </tr>
                      </thead>
                      <tbody>
                        {analytics.topics.map((t) => (
                          <tr key={t.category} className="border-b border-stone-100">
                            <td className="py-2 pr-4 font-medium">{t.categoryName}</td>
                            <td className="py-2 pr-4">{t.attempts}</td>
                            <td className="py-2 pr-4">{t.accuracy}% {t.accuracy < 70 ? "⚠️ Focus" : ""}</td>
                            <td className="py-2 pr-4">{t.bestScore}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {analytics.revisionRecommendations?.length > 0 && (
                  <div className="mt-6 space-y-3">
                    <h3 className="text-base font-bold text-amber-900">Revision Recommendations</h3>
                    <div className="grid gap-3 md:grid-cols-2">
                      {analytics.revisionRecommendations.map((rec) => (
                        <div key={rec.category} className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 text-sm">
                          <div className="flex items-center justify-between gap-2">
                            <strong className="text-amber-950">{rec.categoryName} ({rec.accuracy}%)</strong>
                            <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold uppercase ${rec.priority === "high" ? "bg-rose-100 text-rose-800" : "bg-amber-200 text-amber-900"}`}>
                              {rec.priority} priority
                            </span>
                          </div>
                          <p className="mt-1.5 text-xs text-stone-700">{rec.recommendedAction}</p>
                          <div className="mt-2.5 flex flex-wrap gap-2 text-xs font-semibold">
                            <Link to="/learntopics" className="rounded-lg bg-white px-2.5 py-1 text-emerald-800 shadow-sm">
                              📚 Flashcards: {rec.flashcardTopic}
                            </Link>
                            <Link to="/quiz" className="rounded-lg bg-emerald-700 px-2.5 py-1 text-white">
                              🧠 {rec.nextLevelNumber ? `Practice Level ${rec.nextLevelNumber}` : "Practice Quiz"}
                            </Link>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </section>

              <section className="rounded-3xl p-6 sm:p-8" style={{ background: "var(--panel)", border: "1px solid rgba(0,0,0,0.06)" }}>
                <h2 className="text-xl font-bold">Recent XP &amp; Eco Coin Transactions</h2>
                {(!summary.recentTransactions || summary.recentTransactions.length === 0) ? (
                  <p className="mt-2 text-sm text-stone-600">Complete quizzes, missions, or challenges to build your reward ledger.</p>
                ) : (
                  <div className="mt-4 overflow-x-auto">
                    <table className="min-w-full text-left text-sm">
                      <thead className="border-b border-stone-200 text-stone-600">
                        <tr>
                          <th className="py-2 pr-4">Activity</th>
                          <th className="py-2 pr-4">Type</th>
                          <th className="py-2 pr-4">XP</th>
                          <th className="py-2 pr-4">Eco Coins</th>
                          <th className="py-2 pr-4">Balance</th>
                        </tr>
                      </thead>
                      <tbody>
                        {summary.recentTransactions.map((tx) => (
                          <tr key={tx.id} className="border-b border-stone-100">
                            <td className="py-2 pr-4 font-medium">{tx.description}</td>
                            <td className="py-2 pr-4 capitalize">{tx.sourceType.replace("_", " ")}</td>
                            <td className="py-2 pr-4 text-emerald-700 font-semibold">+{tx.xpDelta}</td>
                            <td className="py-2 pr-4 text-amber-700 font-semibold">+{tx.coinDelta}</td>
                            <td className="py-2 pr-4 text-xs text-stone-600">{tx.balanceXp} XP · {tx.balanceCoins} 🪙</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              <section className="rounded-3xl p-6 sm:p-8" style={{ background: "var(--panel)", border: "1px solid rgba(0,0,0,0.06)" }}>
                <h2 className="text-xl font-bold">Achievement Badges ({summary.unlockedBadgesCount}/{summary.badges?.length || 0})</h2>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {(summary.badges || []).map((b) => (
                    <div key={b.code} className={`rounded-2xl border p-3 ${b.unlocked ? "border-emerald-300 bg-emerald-50/70" : "border-stone-200 bg-white/60 opacity-60"}`}>
                      <div className="text-2xl">{b.icon}</div>
                      <div className="mt-1 font-bold text-sm">{b.name}</div>
                      <div className="text-xs text-stone-600">{b.description}</div>
                    </div>
                  ))}
                </div>
              </section>

              <section className="rounded-3xl p-6 sm:p-8" style={{ background: "var(--panel)", border: "1px solid rgba(0,0,0,0.06)" }}>
                <h2 className="text-xl font-bold">Account Recovery & Backup Code</h2>
                <p className="mt-1 text-sm text-stone-600">
                  {profile.has_recovery ? "Recovery is configured. You can update your question or rotate your backup code below." : "Set a recovery question and generate a one-time backup code to reset your password offline."}
                </p>
                {recoveryMsg && <p className="mt-3 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-900">{recoveryMsg}</p>}
                {backupCode && (
                  <p className="mt-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-mono font-bold text-amber-950">
                    One-time Backup Code: {backupCode}
                  </p>
                )}
                <form onSubmit={handleSaveRecovery} className="mt-4 grid gap-3 sm:grid-cols-2">
                  <input
                    type="text"
                    value={recoveryQuestion}
                    onChange={(e) => setRecoveryQuestion(e.target.value)}
                    placeholder="Recovery question (e.g. Name of your first school?)"
                    minLength={5}
                    maxLength={200}
                    required
                    className="rounded-xl border border-stone-300 p-3 text-sm"
                  />
                  <input
                    type="text"
                    value={recoveryAnswer}
                    onChange={(e) => setRecoveryAnswer(e.target.value)}
                    placeholder="Your secret answer"
                    minLength={2}
                    maxLength={120}
                    required
                    className="rounded-xl border border-stone-300 p-3 text-sm"
                  />
                  <button type="submit" className="rounded-xl bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 sm:col-span-2">
                    Save Recovery Question & Generate Backup Code
                  </button>
                </form>
              </section>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
