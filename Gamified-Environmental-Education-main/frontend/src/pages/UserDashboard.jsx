import React, { useCallback, useEffect, useState } from "react";
import AccountHeader from '../components/AccountHeader';
import { Link, useNavigate } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import CanvasAnalyticsCharts from "../components/CanvasAnalyticsCharts";
import MissionBoard from "./MissionBoard";
import { API_URL, authFetch } from "../auth/api";
import { fetchQuizHistory } from "../quizApi";

function getDashboardUser() {
  try {
    const currentUser = JSON.parse(localStorage.getItem("currentUser") || "null");
    return {
      name: currentUser?.name || localStorage.getItem("userName") || "Eco Champion",
      ecoPoints: 0,
      email: currentUser?.email || "",
    };
  } catch (error) {
    console.error("Could not read the signed-in user.", error);
    return { name: "Eco Champion", ecoPoints: 0, email: "" };
  }
}

// Dashboard Cards
function DashboardCards({ user }) {
  return (
    <div>
      <h2 className="font-bold text-2xl mb-4 text-center lg:text-left" style={{ color: 'var(--text)' }}>Your Eco-Progress</h2>
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
        <div className="p-4 rounded-xl text-center" style={{ background: 'rgba(22,163,74,0.08)', border: '1px solid var(--border-subtle)' }}>
          <p className="text-3xl font-bold" style={{ color: 'var(--primary)' }}>{user.ecoPoints}</p>
          <p className="text-sm" style={{ color: 'var(--muted)' }}>Total XP 🌱</p>
        </div>
        <div className="p-4 rounded-xl text-center" style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid var(--border-subtle)' }}>
          <p className="text-3xl font-bold" style={{ color: '#d97706' }}>{user.ecoCoins || 0}</p>
          <p className="text-sm" style={{ color: 'var(--muted)' }}>Eco Coins 🪙</p>
        </div>
        <div className="p-4 rounded-xl text-center" style={{ background: 'rgba(6,182,212,0.08)', border: '1px solid var(--border-subtle)' }}>
          <p className="text-3xl font-bold" style={{ color: '#0284c7' }}>{user.challengesDone}</p>
          <p className="text-sm" style={{ color: 'var(--muted)' }}>Missions Done ✅</p>
        </div>
        <div className="p-4 rounded-xl text-center" style={{ background: 'rgba(245,158,11,0.10)', border: '1px solid var(--border-subtle)' }}>
          <p className="text-3xl font-bold" style={{ color: '#ca8a04' }}>{user.badges}</p>
          <p className="text-sm" style={{ color: 'var(--muted)' }}>Badges 🏅</p>
        </div>
        <div className="p-4 rounded-xl text-center col-span-2 sm:col-span-1" style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid var(--border-subtle)' }}>
          <p className="text-3xl font-bold" style={{ color: '#ef4444' }}>{user.streak}</p>
          <p className="text-sm" style={{ color: 'var(--muted)' }}>Day Streak 🔥</p>
        </div>
      </div>
    </div>
  );
}

// Quick Start Panel (backed by real database challenges & analytics)
function QuickStart({ nextChallenge, topRecommendation, levelsPassed }) {
  return (
    <div>
      <h2 className="font-bold text-2xl mb-4">Quick Start</h2>
      <div className="space-y-4">
        {nextChallenge ? (
          <Link to="/challenges" className="block bg-gray-50 p-4 rounded-lg hover:bg-emerald-50/70 transition">
            <h3 className="font-semibold text-gray-800">Next Challenge: {nextChallenge.title}</h3>
            <p className="text-sm text-gray-600 mt-1">
              {nextChallenge.description} (+{nextChallenge.xpReward} XP · +{nextChallenge.coinReward} Coins)
            </p>
          </Link>
        ) : (
          <Link to="/challenges" className="block bg-gray-50 p-4 rounded-lg hover:bg-emerald-50/70 transition">
            <h3 className="font-semibold text-gray-800">Eco Challenges</h3>
            <p className="text-sm text-gray-600 mt-1">Review your submitted challenges or check approved rewards.</p>
          </Link>
        )}

        {topRecommendation ? (
          <Link to="/quiz" className="block bg-amber-50/80 p-4 rounded-lg hover:bg-amber-100/70 transition">
            <h3 className="font-semibold text-amber-950">Focus Topic: {topRecommendation.categoryName} ({topRecommendation.accuracy}%)</h3>
            <p className="text-sm text-amber-900 mt-1">{topRecommendation.recommendedAction}</p>
          </Link>
        ) : (
          <Link to="/quiz" className="block bg-gray-50 p-4 rounded-lg hover:bg-emerald-50/70 transition">
            <h3 className="font-semibold text-gray-800">100-Level Quiz Engine</h3>
            <p className="text-sm text-gray-600 mt-1">
              {levelsPassed > 0
                ? `${levelsPassed}/100 levels passed — keep climbing or take today's Daily Quiz!`
                : "Start Level 1 or take today's Daily Quiz to earn XP, Eco Coins, and badges!"}
            </p>
          </Link>
        )}
      </div>
    </div>
  );
}

// Navigation Section
function NavigationSection() {
  return (
    <nav className="px-4 py-4 rounded-t-3xl mt-4 shadow-lg" style={{ background: 'var(--panel)', border: '1px solid rgba(0,0,0,0.06)' }}>
      <div className="max-w-6xl mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4 sm:gap-6">
            <Link to="/dashboard" className="nav-link active">Dashboard</Link>
            <Link to="/quiz" className="nav-link">Quiz &amp; Levels</Link>
            <Link to="/quiz/history" className="nav-link">Quiz History</Link>
            <Link to="/badges" className="nav-link">Badges</Link>
            <Link to="/challenges" className="nav-link">Challenges</Link>
            <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
            <Link to="/reports" className="nav-link">Reports</Link>
            <Link to="/profile" className="nav-link">Profile</Link>
          </div>
          <div className="flex items-center space-x-4">
            <div className="text-sm" style={{ color: 'var(--muted)' }}>Quick Actions</div>
            <Link to="/quiz" className="nav-btn">Play Quiz</Link>
          </div>
        </div>
      </div>
    </nav>
  );
}

// Dashboard Layout
function DashboardContent({ user, analyticsTopics, quizAttempts, onStatsChange }) {
function DashboardContent({ user, onStatsChange, nextChallenge, topRecommendation, levelsPassed }) {
  return (
    <div className="max-w-6xl mx-auto px-6 py-6 space-y-6">
      {/* Hero Banner */}
      <section className="rounded-3xl p-6 sm:p-8" style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))', border: '1px solid rgba(0,0,0,0.06)' }}>
        <div className="flex flex-col lg:flex-row items-center lg:items-start gap-6">
          <div className="flex-1 text-center lg:text-left">
            <h1 className="text-2xl sm:text-3xl font-extrabold" style={{ color: 'var(--text)' }}>Welcome back, {user.name}! 🌿</h1>
            <p className="mt-2" style={{ color: 'var(--muted)' }}>Keep your streak alive and earn Eco-Points with quick daily actions and games.</p>
            <div className="mt-4 flex flex-wrap gap-3 justify-center lg:justify-start">
              <Link to="/games" className="btn rounded-full px-6 py-2" style={{ background: 'linear-gradient(135deg, var(--primary), var(--secondary))', color: '#fff' }}>Play Games</Link>
              <Link to="/learntopics" className="btn rounded-full px-6 py-2" style={{ background: 'rgba(255,255,255,0.95)', border: '1px solid rgba(0,0,0,0.06)', color: 'var(--text)' }}>Learn Topics</Link>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 w-full lg:w-auto">
            <div className="rounded-2xl p-4 text-center" style={{ background: 'var(--panel)', border: '1px solid var(--border-subtle)' }}>
              <div className="text-3xl">🎯</div>
              <div className="text-sm mt-1" style={{ color: 'var(--muted)' }}>Daily Goal</div>
              <div className="font-bold">Complete 1 challenge</div>
            </div>
            <div className="rounded-2xl p-4 text-center" style={{ background: 'var(--panel)', border: '1px solid var(--border-subtle)' }}>
              <div className="text-3xl">🪙</div>
              <div className="text-sm mt-1" style={{ color: 'var(--muted)' }}>Eco Coins</div>
              <div className="font-bold">{user.ecoCoins || 0}</div>
            </div>
          </div>
        </div>
      </section>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="rounded-3xl p-6" style={{ background: 'var(--panel)', border: '1px solid rgba(0,0,0,0.06)', boxShadow: '0 8px 24px rgba(22,163,74,0.06)' }}>
            <DashboardCards user={user} />
          </div>

          <section className="rounded-3xl p-6 space-y-4" style={{ background: 'var(--panel)', border: '1px solid var(--border-subtle)' }}>
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-xl">Topic Accuracy &amp; Progress</h2>
              <Link to="/reports" className="text-sm font-semibold" style={{ color: 'var(--primary)' }}>Download Reports →</Link>
            </div>
            <CanvasAnalyticsCharts topics={analyticsTopics} attempts={quizAttempts} />
          </section>

          <MissionBoard onStatsChange={onStatsChange} />

          {/* Featured Games */}
          <section className="rounded-3xl p-6" style={{ background: 'var(--panel)', border: '1px solid var(--border-subtle)' }}>
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-bold text-xl">Featured Games</h2>
              <Link to="/games" className="text-sm" style={{ color: 'var(--primary)' }}>View all →</Link>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Link to="/draganddrop" className="rounded-2xl p-4" style={{ background: 'rgba(22,163,74,0.06)', border: '1px solid rgba(0,0,0,0.06)' }}>
                <div className="text-lg font-semibold">Recycle Sort</div>
                <p className="text-sm mt-1" style={{ color: 'var(--muted)' }}>Drag items into the right bin.</p>
              </Link>
              <Link to="/memorymatch" className="rounded-2xl p-4" style={{ background: 'rgba(6,182,212,0.08)', border: '1px solid rgba(0,0,0,0.06)' }}>
                <div className="text-lg font-semibold">Eco Memory</div>
                <p className="text-sm mt-1" style={{ color: 'var(--muted)' }}>Match eco pairs to win.</p>
              </Link>
              <Link to="/wordpuzzle" className="rounded-2xl p-4" style={{ background: 'rgba(245,158,11,0.10)', border: '1px solid rgba(0,0,0,0.06)' }}>
                <div className="text-lg font-semibold">Green Words</div>
                <p className="text-sm mt-1" style={{ color: 'var(--muted)' }}>Unscramble sustainability terms.</p>
              </Link>
            </div>
          </section>
        </div>

        {/* Right Column */}
        <div className="lg:col-span-1 space-y-6">
          <div className="rounded-3xl p-6" style={{ background: 'var(--panel)', border: '1px solid rgba(0,0,0,0.06)', boxShadow: '0 8px 24px rgba(22,163,74,0.06)' }}>
            <QuickStart
              nextChallenge={nextChallenge}
              topRecommendation={topRecommendation}
              levelsPassed={levelsPassed}
            />
          </div>
          <div className="rounded-3xl p-6" style={{ background: 'var(--panel)', border: '1px solid var(--border-subtle)' }}>
            <h2 className="font-bold text-xl mb-3">Learn Preview</h2>
            <div className="grid grid-cols-2 gap-3">
              <Link to="/learntopics" className="rounded-xl p-3 text-center" style={{ background: 'rgba(0,0,0,0.03)' }}>🌍 Climate</Link>
              <Link to="/learntopics" className="rounded-xl p-3 text-center" style={{ background: 'rgba(0,0,0,0.03)' }}>♻️ Recycling</Link>
              <Link to="/learntopics" className="rounded-xl p-3 text-center" style={{ background: 'rgba(0,0,0,0.03)' }}>💧 Water</Link>
              <Link to="/learntopics" className="rounded-xl p-3 text-center" style={{ background: 'rgba(0,0,0,0.03)' }}>🔆 Solar</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function UserDashboard() {
  const [user, setUser] = useState(() => ({
    ...getDashboardUser(),
    ecoCoins: 0,
    challengesDone: 0,
    badges: 0,
    streak: 0,
  }));
  const [analyticsTopics, setAnalyticsTopics] = useState([]);
  const [quizAttempts, setQuizAttempts] = useState([]);
  const [nextChallenge, setNextChallenge] = useState(null);
  const [topRecommendation, setTopRecommendation] = useState(null);
  const [levelsPassed, setLevelsPassed] = useState(0);
  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;
    authFetch(`${API_URL}/profile`)
      .then(async (response) => {
        const data = await response.json();
        if (response.status === 401) {
          localStorage.removeItem("currentUser");
          localStorage.removeItem("userName");
          navigate("/signin", { replace: true });
          return null;
        }
        if (!response.ok) throw new Error(data.error || "Could not load your account.");
        return data.user;
      })
      .then((account) => {
        if (cancelled || !account) return;
        setUser((current) => ({
          ...current,
          name: account.name,
          email: account.email,
          ecoPoints: account.xp ?? current.ecoPoints,
        }));
        localStorage.setItem("currentUser", JSON.stringify(account));
        localStorage.setItem("userName", account.name);
        return Promise.all([
          authFetch(`${API_URL}/gamification/summary`),
          authFetch(`${API_URL}/challenges`),
          authFetch(`${API_URL}/analytics/me`),
        ]);
      })
      .then(async (sumRes) => {
        if (!sumRes || !sumRes.ok || cancelled) return;
        const summary = await sumRes.json();
        if (cancelled) return;
        setUser((current) => ({
          ...current,
          ecoPoints: summary.xp ?? current.ecoPoints,
          ecoCoins: summary.ecoCoins ?? current.ecoCoins,
          badges: summary.unlockedBadgesCount ?? current.badges,
          streak: summary.streak ?? current.streak,
        }));
      .then(async (responses) => {
        if (!responses || cancelled) return;
        const [sumRes, chRes, anaRes] = responses;
        if (sumRes?.ok) {
          const summary = await sumRes.json();
          if (!cancelled) {
            setUser((current) => ({
              ...current,
              ecoPoints: summary.xp ?? current.ecoPoints,
              badges: summary.unlockedBadgesCount ?? current.badges,
              streak: summary.streak ?? current.streak,
            }));
            setLevelsPassed(summary.levelsPassed ?? 0);
          }
        }
        if (chRes?.ok) {
          const chData = await chRes.json();
          if (!cancelled) {
            const openChallenge = (chData.challenges || []).find(
              (c) => !c.submission || c.submission.status === "rejected"
            );
            setNextChallenge(openChallenge || null);
          }
        }
        if (anaRes?.ok) {
          const anaData = await anaRes.json();
          if (!cancelled) {
            setTopRecommendation((anaData.revisionRecommendations || [])[0] || null);
          }
        }
      })
      .catch((error) => {
        console.error("Could not verify the signed-in dashboard user.", error);
      });

    Promise.all([
      authFetch(`${API_URL}/analytics/me`).then((r) => (r.ok ? r.json() : null)),
      fetchQuizHistory().catch(() => []),
    ]).then(([anaData, histRows]) => {
      if (cancelled) return;
      if (anaData?.topics) setAnalyticsTopics(anaData.topics);
      if (Array.isArray(histRows)) setQuizAttempts(histRows);
    });

    return () => { cancelled = true; };
  }, [navigate]);

  const updateMissionStats = useCallback((stats) => {
    setUser((current) => ({
      ...current,
      ecoPoints: stats.points,
      challengesDone: stats.completedCount,
      streak: stats.streak,
    }));
  }, []);

  return (
    <div className="min-h-screen font-sans relative" style={{ background: 'var(--bg)', color: 'var(--text)' }}>
      <AnimatedBackground />
      <div className="flex flex-col overflow-hidden relative z-10">
        <AccountHeader user={user} />
        <NavigationSection />
        <main className="flex-1 overflow-x-hidden overflow-y-auto bg-transparent rounded-t-3xl -mt-4 pt-8" style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.02), rgba(6,182,212,0.02))' }}>
          <DashboardContent
            user={user}
            analyticsTopics={analyticsTopics}
            quizAttempts={quizAttempts}
            onStatsChange={updateMissionStats}
            onStatsChange={updateMissionStats}
            nextChallenge={nextChallenge}
            topRecommendation={topRecommendation}
            levelsPassed={levelsPassed}
          />
        </main>
      </div>
    </div>
  );
}
