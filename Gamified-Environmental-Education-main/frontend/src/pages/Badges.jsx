import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL, authFetch } from "../auth/api";

function getBadgeProgress(badge, summary) {
  const t = Math.max(1, Number(badge.threshold || 1));
  let current = 0;
  switch (badge.criteriaType) {
    case "xp_total":
      current = summary.xp || 0;
      break;
    case "eco_coins":
      current = summary.ecoCoins || 0;
      break;
    case "levels_passed":
    case "levels_passed_80":
      current = summary.levelsPassed || 0;
      break;
    case "streak_days":
      current = summary.streak || 0;
      break;
    case "challenges_approved":
    case "water_challenges":
    case "waste_challenges":
    case "energy_challenges":
      current = summary.challengesApproved || 0;
      break;
    default:
      current = badge.unlocked ? t : 0;
  }
  const pct = badge.unlocked ? 100 : Math.min(100, Math.round((current / t) * 100));
  return { current: Math.min(current, t), target: t, pct };
}

export default function Badges() {
  const [summary, setSummary] = useState({
    xp: 0,
    ecoCoins: 0,
    streak: 0,
    levelsPassed: 0,
    challengesApproved: 0,
    unlockedBadgesCount: 0,
    badges: [],
  });
  const [filter, setFilter] = useState("all"); // 'all' | 'unlocked' | 'locked'
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    authFetch(`${API_URL}/gamification/summary`)
      .then(async (res) => {
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Unable to load badges.");
        return data;
      })
      .then((data) => {
        if (!cancelled) setSummary(data);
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
  }, []);

  const visibleBadges = (summary.badges || []).filter((b) => {
    if (filter === "unlocked") return b.unlocked;
    if (filter === "locked") return !b.unlocked;
    return true;
  });

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl px-4 pb-12">
        <AccountHeader user={{ name: "Badges & Achievements", ecoPoints: summary.xp, badges: summary.unlockedBadgesCount }} />
        <nav
          className="mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg"
          style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
        >
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
          <span className="nav-link active" aria-current="page">Badges</span>
          <Link to="/challenges" className="nav-link">Challenges</Link>
          <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
          <Link to="/reports" className="nav-link">Reports</Link>
          <Link to="/profile" className="nav-link">Profile</Link>
        </nav>

        <main className="mt-6 space-y-6">
          <section
            className="rounded-3xl p-6 sm:p-8"
            style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))", border: "1px solid var(--border-subtle)" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h1 className="text-3xl font-extrabold">Badges &amp; Achievements 🏅</h1>
                <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
                  Unlock achievements by passing quiz levels, maintaining your daily streak, and completing eco challenges.
                </p>
              </div>
              <div className="flex gap-2">
                {[
                  ["all", `All (${summary.badges?.length || 0})`],
                  ["unlocked", `Unlocked (${summary.unlockedBadgesCount})`],
                  ["locked", `Locked (${Math.max(0, (summary.badges?.length || 0) - summary.unlockedBadgesCount)})`],
                ].map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setFilter(key)}
                    className={`rounded-full px-4 py-1.5 text-sm font-semibold ${filter === key ? "bg-emerald-700 text-white" : "bg-white text-stone-700"}`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Total XP", summary.xp, "🌱"],
                ["Eco Coins", summary.ecoCoins, "🪙"],
                ["Day Streak", `${summary.streak} 🔥`, "📅"],
                ["Badges Earned", `${summary.unlockedBadgesCount}/${summary.badges?.length || 0}`, "🏆"],
              ].map(([label, val, icon]) => (
                <div key={label} className="rounded-2xl p-4 text-center" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
                  <div className="text-2xl">{icon}</div>
                  <div className="mt-1 text-xl font-bold" style={{ color: "var(--primary)" }}>{val}</div>
                  <div className="text-xs" style={{ color: "var(--muted)" }}>{label}</div>
                </div>
              ))}
            </div>
          </section>

          {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}

          {loading ? (
            <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading achievement badges…</p>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {visibleBadges.map((b) => {
                const prog = getBadgeProgress(b, summary);
                return (
                  <article
                    key={b.code}
                    className={`rounded-2xl border p-4 shadow-sm transition hover:-translate-y-0.5 ${
                      b.unlocked ? "border-emerald-300 bg-emerald-50/70" : "border-stone-200 bg-white opacity-90"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-3xl">{b.icon}</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-bold uppercase ${
                          b.unlocked ? "bg-emerald-700 text-white" : "bg-stone-200 text-stone-700"
                        }`}
                      >
                        {b.unlocked ? "Unlocked" : "Locked"}
                      </span>
                    </div>
                    <h2 className="mt-2 font-bold text-base">{b.name}</h2>
                    <p className="mt-1 text-xs" style={{ color: "var(--muted)" }}>{b.description}</p>

                    <div className="mt-3">
                      <div className="flex justify-between text-xs font-semibold mb-1">
                        <span>Progress</span>
                        <span>{prog.pct}%</span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-stone-200 overflow-hidden">
                        <div
                          className="h-2 rounded-full bg-emerald-600 transition-all"
                          style={{ width: `${prog.pct}%` }}
                        />
                      </div>
                    </div>

                    {b.unlocked && b.awardedAt && (
                      <p className="mt-2 text-[11px]" style={{ color: "var(--muted)" }}>
                        Earned: {new Date(b.awardedAt).toLocaleDateString()}
                      </p>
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
