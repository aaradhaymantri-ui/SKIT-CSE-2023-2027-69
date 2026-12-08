import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { fetchQuizAttemptDetail } from "../quizApi";

export default function QuizAttemptDetail() {
  const { attemptId } = useParams();
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetchQuizAttemptDetail(attemptId)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Unable to load attempt detail.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [attemptId]);

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-4xl px-4 pb-12">
        <AccountHeader user={{ name: "Attempt Review", ecoPoints: 0 }} />

        <div className="mt-4 flex flex-wrap gap-3">
          <Link to="/quiz/history" className="rounded-xl px-4 py-2 text-sm font-semibold" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
            ← Back to Quiz History
          </Link>
          <Link to="/quiz" className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white">
            Quiz &amp; Levels
          </Link>
        </div>

        <main className="mt-6">
          {loading && <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading attempt details…</p>}
          {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}

          {!loading && detail && (
            <section className="rounded-3xl p-6 sm:p-8 shadow-lg space-y-6" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <span className={`inline-block rounded-full px-3 py-1 text-xs font-bold uppercase ${detail.passed ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                    {detail.passed ? "Passed" : "Try Again"}
                  </span>
                  <h1 className="mt-2 text-2xl sm:text-3xl font-extrabold">
                    {detail.levelNumber ? `Level ${detail.levelNumber}: ${detail.levelTitle}` : detail.levelTitle}
                  </h1>
                  <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
                    {detail.categoryName} · {detail.createdAt ? new Date(detail.createdAt).toLocaleString() : ""}
                  </p>
                </div>
                <div className="grid grid-cols-3 gap-3 text-center">
                  <div className="rounded-xl bg-emerald-50 p-3">
                    <div className="text-lg font-bold text-emerald-700">{detail.scorePercentage}%</div>
                    <div className="text-xs text-stone-600">{detail.correct}/{detail.total}</div>
                  </div>
                  <div className="rounded-xl bg-sky-50 p-3">
                    <div className="text-lg font-bold text-sky-700">+{detail.xpEarned}</div>
                    <div className="text-xs text-stone-600">XP</div>
                  </div>
                  <div className="rounded-xl bg-amber-50 p-3">
                    <div className="text-lg font-bold text-amber-700">+{detail.coinsEarned}</div>
                    <div className="text-xs text-stone-600">Coins</div>
                  </div>
                </div>
              </div>

              {detail.ecoFact && (
                <div className="rounded-2xl border border-teal-200 bg-teal-50/70 p-4 text-sm text-teal-950">
                  <strong>🌿 Eco-Fact:</strong> {detail.ecoFact}
                </div>
              )}

              <div className="space-y-3">
                <h2 className="text-lg font-bold">Question-by-Question Review</h2>
                {detail.breakdown?.length > 0 ? (
                  detail.breakdown.map((item, idx) => (
                    <div
                      key={item.questionId}
                      className={`rounded-xl border p-4 text-sm ${item.isCorrect ? "border-emerald-200 bg-emerald-50/50" : "border-rose-200 bg-rose-50/50"}`}
                    >
                      <p className="font-semibold">{idx + 1}. {item.question}</p>
                      <p className="mt-1 text-xs">
                        Your answer: <strong>{item.selected?.toUpperCase() || "—"}</strong> · Correct: <strong>{item.correctOption.toUpperCase()}</strong>
                      </p>
                      {item.explanation && <p className="mt-1 text-xs text-stone-600">💡 {item.explanation}</p>}
                    </div>
                  ))
                ) : (
                  <p className="text-sm" style={{ color: "var(--muted)" }}>
                    Detailed question breakdown is available for session-backed attempts.
                  </p>
                )}
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
