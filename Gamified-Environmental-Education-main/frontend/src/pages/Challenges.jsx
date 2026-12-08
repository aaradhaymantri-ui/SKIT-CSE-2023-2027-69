import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL, authFetch } from "../auth/api";

export default function Challenges() {
  const [challenges, setChallenges] = useState([]);
  const [reflections, setReflections] = useState({});
  const [files, setFiles] = useState({});
  const [loading, setLoading] = useState(true);
  const [submittingId, setSubmittingId] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadChallenges = useCallback(async () => {
    setError("");
    try {
      const res = await authFetch(`${API_URL}/challenges`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to load challenges.");
      setChallenges(data.challenges || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadChallenges();
  }, [loadChallenges]);

  const submitChallenge = async (challengeId) => {
    setError("");
    setMessage("");
    setSubmittingId(challengeId);
    try {
      const formData = new FormData();
      formData.append("reflection", reflections[challengeId] || "");
      if (files[challengeId]) {
        formData.append("evidence", files[challengeId]);
      }
      const res = await authFetch(`${API_URL}/challenges/${challengeId}/submit`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Could not submit challenge.");
      setMessage(data.message || "Submitted for review.");
      await loadChallenges();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmittingId(null);
    }
  };

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl px-4 pb-12">
        <AccountHeader user={{ name: "Eco Challenges", ecoPoints: 0 }} />
        <nav className="mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
          <Link to="/quiz/history" className="nav-link">Quiz History</Link>
          <Link to="/badges" className="nav-link">Badges</Link>
          <span className="nav-link active" aria-current="page">Challenges</span>
          <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
          <Link to="/reports" className="nav-link">Reports</Link>
          <Link to="/profile" className="nav-link">Profile</Link>
        </nav>

        <main className="mt-6 space-y-6">
          <section className="rounded-3xl p-6" style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))" }}>
            <h1 className="text-3xl font-extrabold">Eco-Action Challenges 🌍</h1>
            <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
              Complete real-world eco actions, optionally attach local photo/PDF evidence, and earn XP + Eco Coins once approved.
            </p>
          </section>

          {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          {message && <p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{message}</p>}

          {loading ? (
            <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading challenges…</p>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {challenges.map((ch) => {
                const sub = ch.submission;
                const locked = sub && (sub.status === "pending" || sub.status === "approved");
                return (
                  <article key={ch.id} className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-xs font-bold uppercase text-emerald-700">{ch.code} · {ch.categorySlug}</span>
                        <h2 className="mt-1 text-lg font-bold">{ch.title}</h2>
                      </div>
                      <span className="shrink-0 rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-900">
                        +{ch.xpReward} XP · +{ch.coinReward} Coins
                      </span>
                    </div>
                    <p className="mt-2 text-sm text-stone-600">{ch.description}</p>

                    {sub && (
                      <div className={`mt-3 rounded-xl p-3 text-xs ${sub.status === "approved" ? "bg-emerald-50 text-emerald-900" : sub.status === "rejected" ? "bg-rose-50 text-rose-900" : "bg-amber-50 text-amber-900"}`}>
                        <strong>Status: {sub.status.toUpperCase()}</strong>
                        {sub.evidenceName && <p className="mt-1">Evidence: {sub.evidenceName}</p>}
                        {sub.feedback && <p className="mt-1">Feedback: {sub.feedback}</p>}
                      </div>
                    )}

                    {!locked && (
                      <div className="mt-4 space-y-2">
                        <textarea
                          rows={2}
                          minLength={10}
                          maxLength={500}
                          placeholder="Describe what you did (at least 10 characters)…"
                          value={reflections[ch.id] || ""}
                          onChange={(e) => setReflections((prev) => ({ ...prev, [ch.id]: e.target.value }))}
                          className="w-full rounded-xl border border-stone-300 p-2.5 text-sm"
                        />
                        <input
                          type="file"
                          accept=".jpg,.jpeg,.png,.webp,.pdf"
                          onChange={(e) => setFiles((prev) => ({ ...prev, [ch.id]: e.target.files?.[0] || null }))}
                          className="block w-full text-xs text-stone-600"
                        />
                        <button
                          type="button"
                          disabled={submittingId === ch.id || (reflections[ch.id] || "").trim().length < 10}
                          onClick={() => submitChallenge(ch.id)}
                          className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                        >
                          {submittingId === ch.id ? "Submitting…" : "Submit Challenge"}
                        </button>
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
