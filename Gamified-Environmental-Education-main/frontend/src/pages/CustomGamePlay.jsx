import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL, authFetch } from "../auth/api";

export default function CustomGamePlay() {
  const { gameId } = useParams();
  const [game, setGame] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    authFetch(`${API_URL}/custom-games/${gameId}`)
      .then(async (res) => {
        const body = await res.json();
        if (!res.ok) throw new Error(body.error || "Custom game not found.");
        return body.game;
      })
      .then((loaded) => {
        if (!cancelled) setGame(loaded);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [gameId]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const res = await authFetch(`${API_URL}/custom-games/${gameId}/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ answers }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Could not submit game.");
      setResult(body);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-3xl px-4 pb-12">
        <AccountHeader user={{ name: game?.title || "Custom Game", ecoPoints: result?.totalXp || 0 }} />
        <div className="mt-4">
          <Link to="/games" className="rounded-xl px-4 py-2 text-sm font-semibold" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
            ← Back to Games Hub
          </Link>
        </div>

        <main className="mt-6 rounded-3xl p-6 sm:p-8 shadow-lg" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
          {loading && <p>Loading custom game…</p>}
          {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}

          {!loading && game && !result && (
            <form onSubmit={handleSubmit} className="space-y-6">
              <div>
                <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold uppercase text-emerald-800">
                  {game.gameType.replace("_", " ")} · +{game.xpReward} XP
                </span>
                <h1 className="mt-2 text-2xl font-extrabold">{game.title}</h1>
                {game.description && <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>{game.description}</p>}
              </div>

              {game.gameType === "quiz" && (
                <div className="space-y-4">
                  {(game.config?.questions || []).map((q, qIdx) => (
                    <div key={qIdx} className="rounded-2xl border border-stone-200 p-4 space-y-2">
                      <p className="font-semibold">{qIdx + 1}. {q.prompt}</p>
                      <div className="space-y-1.5">
                        {(q.options || []).map((opt, oIdx) => (
                          <label key={oIdx} className="flex items-center gap-2 text-sm cursor-pointer">
                            <input
                              type="radio"
                              name={`q-${qIdx}`}
                              checked={answers[String(qIdx)] === oIdx}
                              onChange={() => setAnswers((prev) => ({ ...prev, [String(qIdx)]: oIdx }))}
                              required
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {game.gameType === "word_puzzle" && (
                <div className="space-y-4">
                  {(game.config?.words || []).map((w, idx) => (
                    <div key={idx} className="rounded-2xl border border-stone-200 p-4 space-y-2">
                      <p className="text-sm font-semibold">Clue {idx + 1}: {w.clue} ({w.length} letters)</p>
                      <input
                        type="text"
                        placeholder="Type the matching eco term…"
                        value={answers[String(idx)] || ""}
                        onChange={(e) => setAnswers((prev) => ({ ...prev, [String(idx)]: e.target.value }))}
                        className="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm uppercase"
                        required
                      />
                    </div>
                  ))}
                </div>
              )}

              {game.gameType === "drag_and_drop" && (
                <div className="space-y-4">
                  {(game.config?.items || []).map((item, idx) => (
                    <div key={idx} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-200 p-4">
                      <span className="font-semibold">{item.name}</span>
                      <select
                        value={answers[item.name] || ""}
                        onChange={(e) => setAnswers((prev) => ({ ...prev, [item.name]: e.target.value }))}
                        className="rounded-xl border border-stone-300 px-3 py-2 text-sm"
                        required
                      >
                        <option value="">Choose bin…</option>
                        {(game.config?.bins || []).map((bin) => (
                          <option key={bin} value={bin}>{bin}</option>
                        ))}
                      </select>
                    </div>
                  ))}
                </div>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="rounded-xl bg-emerald-700 px-6 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
              >
                {submitting ? "Scoring…" : "Submit Answers"}
              </button>
            </form>
          )}

          {result && (
            <div className="space-y-4">
              <h2 className="text-2xl font-extrabold">
                Score: {result.correct} / {result.total} ({result.scorePercentage}%)
              </h2>
              <p className="text-sm" style={{ color: "var(--muted)" }}>
                Earned +{result.xpEarned} XP and +{result.coinsEarned} Eco Coins!
              </p>
              <div className="flex gap-3">
                <button
                  type="button"
                  onClick={() => { setResult(null); setAnswers({}); }}
                  className="rounded-xl bg-emerald-700 px-5 py-2 text-sm font-semibold text-white"
                >
                  Play Again
                </button>
                <Link to="/games" className="rounded-xl border border-stone-300 px-5 py-2 text-sm font-semibold">
                  Back to Games Hub
                </Link>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
