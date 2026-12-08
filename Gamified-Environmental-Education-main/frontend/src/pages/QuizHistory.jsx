import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { fetchQuizHistory } from "../quizApi";

export default function QuizHistory() {
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetchQuizHistory()
      .then((rows) => {
        if (!cancelled) setAttempts(rows);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Unable to load quiz history.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl px-4 pb-12">
        <AccountHeader user={{ name: "Quiz History", ecoPoints: 0 }} />
        <nav
          className="mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg"
          style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
        >
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
          <span className="nav-link active" aria-current="page">Quiz History</span>
          <Link to="/badges" className="nav-link">Badges</Link>
          <Link to="/challenges" className="nav-link">Challenges</Link>
          <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
          <Link to="/reports" className="nav-link">Reports</Link>
          <Link to="/profile" className="nav-link">Profile</Link>
        </nav>

        <main className="mt-6 space-y-6">
          <section
            className="flex flex-wrap items-center justify-between gap-4 rounded-3xl p-6"
            style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))", border: "1px solid var(--border-subtle)" }}
          >
            <div>
              <h1 className="text-3xl font-extrabold">Quiz History &amp; Attempts 📜</h1>
              <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
                Review every completed level or daily quiz and inspect your question-by-question answers.
              </p>
            </div>
            <Link to="/quiz" className="rounded-full bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800">
              Back to Quiz &amp; Levels
            </Link>
          </section>

          {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}

          {loading ? (
            <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading attempt history…</p>
          ) : attempts.length === 0 ? (
            <div className="rounded-2xl p-8 text-center shadow-sm" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
              <p className="text-base font-semibold">No quiz attempts recorded yet.</p>
              <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
                Start Level 1 or today&apos;s Daily Quiz to record your first attempt.
              </p>
              <Link to="/quiz" className="mt-4 inline-block rounded-xl bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white">
                Take a Quiz
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto rounded-2xl border border-stone-200 bg-white shadow-sm">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-stone-100 text-stone-700">
                  <tr>
                    <th className="p-3">Quiz / Level</th>
                    <th className="p-3">Topic</th>
                    <th className="p-3">Score</th>
                    <th className="p-3">Rewards</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">Date</th>
                    <th className="p-3">Details</th>
                  </tr>
                </thead>
                <tbody>
                  {attempts.map((a) => (
                    <tr key={a.attemptId} className="border-t border-stone-100">
                      <td className="p-3 font-semibold">
                        {a.levelNumber ? `Level ${a.levelNumber}: ${a.levelTitle}` : a.levelTitle}
                      </td>
                      <td className="p-3">{a.categoryName}</td>
                      <td className="p-3">{a.correct}/{a.total} ({a.scorePercentage}%)</td>
                      <td className="p-3">+{a.xpEarned} XP · +{a.coinsEarned} 🪙</td>
                      <td className="p-3">
                        <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${a.passed ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                          {a.passed ? "Passed" : "Needs Retry"}
                        </span>
                      </td>
                      <td className="p-3 text-xs" style={{ color: "var(--muted)" }}>
                        {a.createdAt ? new Date(a.createdAt).toLocaleString() : "—"}
                      </td>
                      <td className="p-3">
                        <Link
                          to={`/quiz/attempts/${a.attemptId}`}
                          className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                        >
                          View Attempt
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
