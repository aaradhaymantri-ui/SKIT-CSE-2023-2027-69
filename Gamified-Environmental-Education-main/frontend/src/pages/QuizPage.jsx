import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AccountHeader from "../components/AccountHeader";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import {
  fetchCategories,
  fetchLevels,
  getActiveQuizSession,
  saveQuizProgress,
  startDailyQuiz,
  startLevelQuiz,
  submitQuizSession,
} from "../quizApi";

export default function QuizPage() {
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState("");
  const [levels, setLevels] = useState([]);
  const [selectedLevel, setSelectedLevel] = useState(null);
  const [activeSession, setActiveSession] = useState(null);
  const [resumeCandidate, setResumeCandidate] = useState(null);
  const [answers, setAnswers] = useState({});
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState(null);
  const [dailyStatus, setDailyStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadLobby = useCallback(async (categorySlug = selectedCategory) => {
    setLoading(true);
    setError("");
    try {
      const [cats, lvls, pending] = await Promise.all([
        fetchCategories(),
        fetchLevels(categorySlug),
        getActiveQuizSession(),
      ]);
      setCategories(cats);
      setLevels(lvls);
      setResumeCandidate(pending);
    } catch (err) {
      setError(err.message || "Unable to load quiz levels.");
    } finally {
      setLoading(false);
    }
  }, [selectedCategory]);

  useEffect(() => {
    loadLobby(selectedCategory);
  }, [loadLobby, selectedCategory]);

  const enterSession = (sessionData) => {
    setActiveSession(sessionData);
    setAnswers(sessionData.answers || {});
    setIndex(sessionData.currentIndex || 0);
    setResult(null);
    setDailyStatus(null);
    setError("");
  };

  const handleStartLevel = async (levelId) => {
    setBusy(true);
    setError("");
    try {
      const data = await startLevelQuiz(levelId);
      setSelectedLevel(null);
      enterSession(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleStartDaily = async () => {
    setBusy(true);
    setError("");
    try {
      const data = await startDailyQuiz();
      if (data.alreadyCompleted) {
        setDailyStatus(data);
      } else {
        enterSession(data);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSelect = async (questionId, letter) => {
    const nextAnswers = { ...answers, [String(questionId)]: letter };
    setAnswers(nextAnswers);
    if (activeSession?.sessionId) {
      try {
        await saveQuizProgress(activeSession.sessionId, index, nextAnswers);
      } catch {
        // Non-blocking save; final submit still carries all answers.
      }
    }
  };

  const handleNavigate = async (nextIdx) => {
    setIndex(nextIdx);
    if (activeSession?.sessionId) {
      try {
        await saveQuizProgress(activeSession.sessionId, nextIdx, answers);
      } catch {
        // Non-blocking save
      }
    }
  };

  const handleSubmit = async () => {
    if (!activeSession?.sessionId) return;
    setBusy(true);
    setError("");
    try {
      const res = await submitQuizSession(activeSession.sessionId, answers);
      setResult(res);
      setActiveSession(null);
      await loadLobby(selectedCategory);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const passedCount = levels.filter((lv) => lv.passed).length;
  const currentUser = (() => {
    try {
      const parsed = JSON.parse(localStorage.getItem("currentUser") || "null");
      return { name: parsed?.name || "Eco Learner", ecoPoints: parsed?.xp || 0 };
    } catch {
      return { name: "Eco Learner", ecoPoints: 0 };
    }
  })();

  if (result) {
    return (
      <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
        <AnimatedBackground />
        <div className="relative z-10 mx-auto max-w-3xl px-4 pb-12">
          <AccountHeader user={currentUser} />
          <main className="mt-6 rounded-3xl p-6 sm:p-8 shadow-lg" style={{ background: "var(--panel)" }}>
            <span className={`inline-block rounded-full px-3 py-1 text-xs font-bold uppercase ${result.passed ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
              {result.passed ? "Level Passed" : "Try Again (60% needed to pass)"}
            </span>
            <h1 className="mt-3 text-3xl font-extrabold">
              {result.correct} / {result.total} Correct ({result.scorePercentage}%)
            </h1>
            <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl bg-emerald-50 p-3 text-center">
                <div className="text-xl font-bold text-emerald-700">+{result.xpEarned}</div>
                <div className="text-xs text-stone-600">XP Earned</div>
              </div>
              <div className="rounded-xl bg-amber-50 p-3 text-center">
                <div className="text-xl font-bold text-amber-700">+{result.coinsEarned}</div>
                <div className="text-xs text-stone-600">Eco Coins</div>
              </div>
              <div className="rounded-xl bg-sky-50 p-3 text-center">
                <div className="text-xl font-bold text-sky-700">{result.totalXp}</div>
                <div className="text-xs text-stone-600">Total XP</div>
              </div>
              <div className="rounded-xl bg-rose-50 p-3 text-center">
                <div className="text-xl font-bold text-rose-700">{result.streak} 🔥</div>
                <div className="text-xs text-stone-600">Day Streak</div>
              </div>
            </div>

            {result.unlockedNextLevel && (
              <p className="mt-4 rounded-xl bg-emerald-50 p-3 text-sm font-semibold text-emerald-800">
                🔓 Level {result.unlockedNextLevel} is now unlocked!
              </p>
            )}

            {result.ecoFact && (
              <div className="mt-4 rounded-xl border border-teal-200 bg-teal-50/70 p-4 text-sm text-teal-950">
                <strong>🌿 Eco-Fact:</strong> {result.ecoFact}
              </div>
            )}

            {result.newBadges?.length > 0 && (
              <div className="mt-4 rounded-xl bg-indigo-50 p-4">
                <p className="text-sm font-bold text-indigo-900">New Badges Unlocked</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {result.newBadges.map((b) => (
                    <span key={b.code} className="rounded-full bg-white px-3 py-1 text-sm font-medium shadow-sm">
                      {b.icon} {b.name}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {(result.ecoFact || result.ecoFacts?.length > 0) && (
              <div className="mt-4 rounded-xl border border-teal-200 bg-teal-50 p-4">
                <p className="text-sm font-bold text-teal-900">🌍 Eco-Fact Takeaway</p>
                <p className="mt-1 text-sm text-teal-800">{result.ecoFact || result.ecoFacts[0]}</p>
              </div>
            )}

            <div className="mt-6 space-y-3">
              <h2 className="text-lg font-bold">Answer Review</h2>
              {result.breakdown?.map((item, idx) => (
                <div key={item.questionId} className={`rounded-xl border p-3 text-sm ${item.isCorrect ? "border-emerald-200 bg-emerald-50/50" : "border-rose-200 bg-rose-50/50"}`}>
                  <p className="font-semibold">{idx + 1}. {item.question}</p>
                  <p className="mt-1 text-xs">
                    Your answer: <strong>{item.selected?.toUpperCase() || "—"}</strong> · Correct: <strong>{item.correctOption.toUpperCase()}</strong>
                  </p>
                  {item.explanation && <p className="mt-1 text-xs text-stone-600">💡 {item.explanation}</p>}
                </div>
              ))}
            </div>

            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => setResult(null)}
                className="rounded-xl bg-emerald-700 px-6 py-2.5 font-semibold text-white hover:bg-emerald-800"
              >
                Back to Levels
              </button>
              {result.attemptId && (
                <Link
                  to={`/quiz/attempts/${result.attemptId}`}
                  className="rounded-xl border border-emerald-700 px-6 py-2.5 font-semibold text-emerald-700 hover:bg-emerald-50"
                >
                  Open Attempt Detail
                </Link>
              )}
              <Link
                to="/quiz/history"
                className="rounded-xl border border-stone-300 px-6 py-2.5 font-semibold hover:bg-stone-100"
              >
                View Quiz History
              </Link>
            </div>
          </main>
        </div>
      </div>
    );
  }

  if (activeSession) {
    const questions = activeSession.questions || [];
    const current = questions[index];
    const chosen = current ? answers[String(current.id)] : undefined;
    const isLast = index === questions.length - 1;

    return (
      <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
        <AnimatedBackground />
        <div className="relative z-10 mx-auto max-w-2xl px-4 pb-12">
          <AccountHeader user={currentUser} />
          <main className="mt-6 rounded-3xl p-6 sm:p-8 shadow-lg" style={{ background: "var(--panel)" }}>
            <div className="flex items-center justify-between gap-3">
              <span className="text-xs font-bold uppercase tracking-wider text-emerald-700">
                {activeSession.isDaily ? "Daily Eco Quiz" : `Level ${activeSession.level?.levelNumber} · ${activeSession.level?.title}`}
              </span>
              <button
                type="button"
                onClick={() => { setActiveSession(null); loadLobby(selectedCategory); }}
                className="text-xs font-semibold text-stone-600 hover:underline"
              >
                Save & Exit
              </button>
            </div>

            {current ? (
              <>
                <p className="mt-3 text-sm text-stone-600">Question {index + 1} of {questions.length}</p>
                <div className="mt-1 h-2 w-full rounded bg-stone-200">
                  <div className="h-2 rounded bg-emerald-600 transition-all" style={{ width: `${((index + 1) / questions.length) * 100}%` }} />
                </div>
                <h1 className="mt-5 text-xl font-bold">{current.question}</h1>
                <div className="mt-4 space-y-2.5" role="radiogroup" aria-label="Answer options">
                  {Object.entries(current.options || {}).map(([letter, text]) => (
                    <button
                      key={letter}
                      type="button"
                      role="radio"
                      aria-checked={chosen === letter}
                      onClick={() => handleSelect(current.id, letter)}
                      className={`block w-full rounded-xl border px-4 py-3 text-left text-sm font-medium transition ${
                        chosen === letter
                          ? "border-emerald-700 bg-emerald-50 text-emerald-950"
                          : "border-stone-200 bg-white hover:border-emerald-500"
                      }`}
                    >
                      <span className="mr-2 font-bold uppercase">{letter}.</span>{text}
                    </button>
                  ))}
                </div>
                {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
                <div className="mt-6 flex justify-between">
                  <button
                    type="button"
                    onClick={() => handleNavigate(index - 1)}
                    disabled={index === 0 || busy}
                    className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold disabled:opacity-40"
                  >
                    Previous
                  </button>
                  {isLast ? (
                    <button
                      type="button"
                      onClick={handleSubmit}
                      disabled={!chosen || busy}
                      className="rounded-xl bg-emerald-700 px-6 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-40"
                    >
                      {busy ? "Scoring…" : "Submit Quiz"}
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleNavigate(index + 1)}
                      disabled={!chosen || busy}
                      className="rounded-xl bg-emerald-700 px-6 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-40"
                    >
                      Next
                    </button>
                  )}
                </div>
              </>
            ) : (
              <p className="mt-4 text-sm text-stone-600">No questions available for this session.</p>
            )}
          </main>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen" style={{ background: "var(--bg)", color: "var(--text)" }}>
      <AnimatedBackground />
      <div className="relative z-10 mx-auto max-w-6xl px-4 pb-12">
        <AccountHeader user={currentUser} />
        <nav className="mt-4 flex flex-wrap gap-4 sm:gap-6 rounded-2xl p-4 shadow-lg" style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}>
          <Link to="/dashboard" className="nav-link">Dashboard</Link>
          <span className="nav-link active" aria-current="page">Quiz &amp; Levels</span>
          <Link to="/quiz/history" className="nav-link">Quiz History</Link>
          <Link to="/badges" className="nav-link">Badges</Link>
          <Link to="/challenges" className="nav-link">Challenges</Link>
          <Link to="/leaderboard" className="nav-link">Leaderboard</Link>
          <Link to="/reports" className="nav-link">Reports</Link>
          <Link to="/profile" className="nav-link">Profile</Link>
        </nav>

        <main className="mt-6 space-y-6">
          <section className="flex flex-col justify-between gap-4 rounded-3xl p-6 sm:flex-row sm:items-center" style={{ background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(6,182,212,0.18))", border: "1px solid rgba(0,0,0,0.06)" }}>
            <div>
              <h1 className="text-3xl font-extrabold">Quiz & 100-Level Engine 🧠</h1>
              <p className="mt-1 text-sm" style={{ color: "var(--muted)" }}>
                Score 60%+ on each level to unlock the next, or take your unique Daily Quiz to keep your streak alive. ({passedCount} passed)
              </p>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={handleStartDaily}
              className="shrink-0 rounded-full bg-emerald-700 px-6 py-3 font-semibold text-white shadow hover:bg-emerald-800 disabled:opacity-50"
            >
              📅 Play Daily Quiz
            </button>
          </section>

          {dailyStatus?.alreadyCompleted && (
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
              Today&apos;s Daily Quiz ({dailyStatus.today}) is already completed: {dailyStatus.attempt.correct}/{dailyStatus.attempt.total} ({dailyStatus.attempt.scorePercentage}% · +{dailyStatus.attempt.xpEarned} XP). Come back tomorrow!
            </div>
          )}

          {resumeCandidate && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4">
              <div className="text-sm text-amber-900">
                <strong>In-progress quiz saved:</strong>{" "}
                {resumeCandidate.isDaily ? "Daily Quiz" : `Level ${resumeCandidate.level?.levelNumber}`} (Question {resumeCandidate.currentIndex + 1} of {resumeCandidate.questions?.length || 0})
              </div>
              <button
                type="button"
                onClick={() => enterSession(resumeCandidate)}
                className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-700"
              >
                Resume Quiz
              </button>
            </div>
          )}

          {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSelectedCategory("")}
              className={`rounded-full px-4 py-1.5 text-sm font-medium ${selectedCategory === "" ? "bg-emerald-700 text-white" : "bg-white text-stone-700"}`}
            >
              All 100 Levels
            </button>
            {categories.map((cat) => (
              <button
                key={cat.slug}
                type="button"
                onClick={() => setSelectedCategory(cat.slug)}
                className={`rounded-full px-4 py-1.5 text-sm font-medium ${selectedCategory === cat.slug ? "bg-emerald-700 text-white" : "bg-white text-stone-700"}`}
              >
                {cat.icon} {cat.name}
              </button>
            ))}
          </div>

          {loading ? (
            <p className="rounded-2xl p-6" style={{ background: "var(--panel)" }}>Loading levels…</p>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {levels.map((lv) => (
                <article
                  key={lv.id}
                  className={`rounded-2xl border p-4 shadow-sm ${lv.unlocked ? "bg-white border-stone-200" : "bg-stone-100/80 border-stone-200 opacity-75"}`}
                >
                  <div className="flex items-center justify-between text-xs font-bold uppercase">
                    <span className="text-emerald-700">Level {lv.levelNumber}</span>
                    <span>{lv.passed ? "✅ Passed" : lv.unlocked ? "🔓 Open" : "🔒 Locked"}</span>
                  </div>
                  <h2 className="mt-1 font-bold text-stone-900">{lv.title}</h2>
                  <p className="mt-1 text-xs text-stone-500">
                    +{lv.xpReward} XP · +{lv.coinReward} Coins · Best: {lv.bestScore}%
                  </p>
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedLevel(lv)}
                      className="rounded-xl border border-stone-300 px-3 py-2 text-xs font-semibold hover:bg-stone-100"
                    >
                      Details
                    </button>
                    <button
                      type="button"
                      disabled={!lv.unlocked || busy}
                      onClick={() => handleStartLevel(lv.id)}
                      className="flex-1 rounded-xl bg-emerald-700 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:bg-stone-300"
                    >
                      {lv.passed ? "Replay Level" : lv.unlocked ? "Start Level" : "Locked"}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}

          {selectedLevel && (
            <div
              role="dialog"
              aria-modal="true"
              aria-labelledby="level-detail-title"
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
            >
              <div
                className="w-full max-w-md rounded-3xl p-6 shadow-2xl space-y-4"
                style={{ background: "var(--panel)", border: "1px solid var(--border-subtle)" }}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-bold uppercase tracking-wider text-emerald-600">
                      Level {selectedLevel.levelNumber} · {selectedLevel.categoryName || selectedLevel.categorySlug}
                    </span>
                    <h2 id="level-detail-title" className="mt-1 text-2xl font-extrabold">
                      {selectedLevel.title}
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedLevel(null)}
                    aria-label="Close level details"
                    className="rounded-lg px-2.5 py-1 text-sm font-bold hover:bg-stone-100"
                  >
                    ✕
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div className="rounded-xl p-3" style={{ background: "rgba(16,185,129,0.08)" }}>
                    <div className="text-xs" style={{ color: "var(--muted)" }}>Pass Threshold</div>
                    <div className="font-bold">{selectedLevel.passPercentage}%</div>
                  </div>
                  <div className="rounded-xl p-3" style={{ background: "rgba(245,158,11,0.1)" }}>
                    <div className="text-xs" style={{ color: "var(--muted)" }}>Completion Bonus</div>
                    <div className="font-bold">+{selectedLevel.xpReward} XP · +{selectedLevel.coinReward} 🪙</div>
                  </div>
                  <div className="rounded-xl p-3" style={{ background: "rgba(6,182,212,0.08)" }}>
                    <div className="text-xs" style={{ color: "var(--muted)" }}>Best Score</div>
                    <div className="font-bold">{selectedLevel.bestScore}%</div>
                  </div>
                  <div className="rounded-xl p-3" style={{ background: "rgba(99,102,241,0.08)" }}>
                    <div className="text-xs" style={{ color: "var(--muted)" }}>Attempts</div>
                    <div className="font-bold">{selectedLevel.attemptsCount || 0}</div>
                  </div>
                </div>

                <p className="text-xs" style={{ color: "var(--muted)" }}>
                  {selectedLevel.unlocked
                    ? "Answer 10 questions and score at least the pass threshold to unlock the next level."
                    : "Locked — pass the preceding level with at least 60% to unlock this stage."}
                </p>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setSelectedLevel(null)}
                    className="rounded-xl border border-stone-300 px-4 py-2 text-sm font-semibold"
                  >
                    Close
                  </button>
                  <button
                    type="button"
                    disabled={!selectedLevel.unlocked || busy}
                    onClick={() => handleStartLevel(selectedLevel.id)}
                    className="rounded-xl bg-emerald-700 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-40"
                  >
                    {selectedLevel.passed ? "Replay Level" : selectedLevel.unlocked ? "Start Quiz" : "Locked"}
                  </button>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
