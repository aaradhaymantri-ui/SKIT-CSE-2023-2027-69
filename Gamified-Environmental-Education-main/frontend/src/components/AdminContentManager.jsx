import React, { useCallback, useEffect, useState } from "react";
import { API_URL, authFetch } from "../auth/api";

const SUBTABS = [
  ["questions", "Questions"],
  ["levels", "Levels"],
  ["categories", "Categories"],
  ["badges", "Badges"],
  ["challenges", "Challenge Definitions"],
  ["factsTips", "Facts & Tips"],
];

export default function AdminContentManager({ onStatus }) {
  const [subTab, setSubTab] = useState("questions");
  const [categories, setCategories] = useState([]);
  const [levels, setLevels] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [badges, setBadges] = useState([]);
  const [challengeDefs, setChallengeDefs] = useState([]);
  const [factsTips, setFactsTips] = useState([]);
  const [questionSearch, setQuestionSearch] = useState("");
  const [loading, setLoading] = useState(false);

  const [catForm, setCatForm] = useState({ slug: "", name: "", description: "", icon: "🌱" });
  const [levelForm, setLevelForm] = useState({
    categoryId: "",
    levelNumber: "",
    title: "",
    difficultyWeight: 10,
    passPercentage: 60,
    xpReward: 50,
    coinReward: 15,
  });
  const [questionForm, setQuestionForm] = useState({
    category: "waste-management",
    levelId: "",
    question: "",
    optionA: "",
    optionB: "",
    optionC: "",
    optionD: "",
    correctOption: "a",
    difficultyWeight: 10,
    explanation: "",
  });
  const [badgeForm, setBadgeForm] = useState({
    code: "",
    name: "",
    description: "",
    icon: "🏅",
    criteriaType: "xp_total",
    threshold: 100,
  });
  const [challengeForm, setChallengeForm] = useState({
    code: "",
    title: "",
    description: "",
    categorySlug: "sustainable-lifestyle",
    xpReward: 50,
    coinReward: 20,
  });
  const [factTipForm, setFactTipForm] = useState({
    kind: "fact",
    category: "waste-management",
    title: "",
    content: "",
  });

  const loadContent = useCallback(async () => {
    setLoading(true);
    try {
      const qParams = new URLSearchParams({ limit: "50" });
      if (questionSearch.trim()) qParams.set("search", questionSearch.trim());
      const [catR, lvlR, qR, bdgR, chR, ftR] = await Promise.all([
        authFetch(`${API_URL}/admin/categories`),
        authFetch(`${API_URL}/admin/levels`),
        authFetch(`${API_URL}/admin/questions?${qParams}`),
        authFetch(`${API_URL}/admin/badges`),
        authFetch(`${API_URL}/admin/challenge-definitions`),
        authFetch(`${API_URL}/admin/facts-tips`),
      ]);
      const [catD, lvlD, qD, bdgD, chD, ftD] = await Promise.all([
        catR.json(),
        lvlR.json(),
        qR.json(),
        bdgR.json(),
        chR.json(),
        ftR.json(),
      ]);
      if (catR.ok) setCategories(catD.categories || []);
      if (lvlR.ok) setLevels(lvlD.levels || []);
      if (qR.ok) setQuestions(qD.questions || []);
      if (bdgR.ok) setBadges(bdgD.badges || []);
      if (chR.ok) setChallengeDefs(chD.challenges || []);
      if (ftR.ok) setFactsTips(ftD.items || []);
    } catch (err) {
      onStatus({ error: err.message || "Unable to load content items." });
    } finally {
      setLoading(false);
    }
  }, [questionSearch, onStatus]);

  useEffect(() => {
    loadContent();
  }, [loadContent]);

  const submitCreate = async (url, payload, resetFn, label) => {
    onStatus({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}${url}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `Could not create ${label}.`);
      resetFn();
      onStatus({ message: `${label} created.` });
      await loadContent();
    } catch (err) {
      onStatus({ error: err.message });
    }
  };

  const deleteItem = async (url, label) => {
    onStatus({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}${url}`, { method: "DELETE" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `Could not delete ${label}.`);
      onStatus({ message: `${label} deleted.` });
      await loadContent();
    } catch (err) {
      onStatus({ error: err.message });
    }
  };

  const toggleActive = async (url, currentActive, label) => {
    onStatus({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}${url}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active: !currentActive }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `Could not update ${label}.`);
      onStatus({ message: `${label} updated.` });
      await loadContent();
    } catch (err) {
      onStatus({ error: err.message });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2">
        {SUBTABS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setSubTab(key)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
              subTab === key ? "bg-sky-600 text-white" : "bg-slate-800 text-slate-300"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {loading && <p className="text-sm text-slate-400">Refreshing content…</p>}

      {subTab === "questions" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitCreate(
                "/admin/questions",
                {
                  ...questionForm,
                  levelId: questionForm.levelId ? Number(questionForm.levelId) : null,
                  difficultyWeight: Number(questionForm.difficultyWeight || 10),
                },
                () =>
                  setQuestionForm((prev) => ({
                    ...prev,
                    question: "",
                    optionA: "",
                    optionB: "",
                    optionC: "",
                    optionD: "",
                    explanation: "",
                  })),
                "Question"
              );
            }}
            className="grid gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-4 sm:grid-cols-2"
          >
            <h3 className="sm:col-span-2 text-sm font-bold text-emerald-300">Add Quiz Question</h3>
            <input
              type="text"
              placeholder="Category slug (e.g. waste-management)"
              value={questionForm.category}
              onChange={(e) => setQuestionForm({ ...questionForm, category: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <select
              value={questionForm.levelId}
              onChange={(e) => setQuestionForm({ ...questionForm, levelId: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            >
              <option value="">Optional Level</option>
              {levels.map((lv) => (
                <option key={lv.id} value={lv.id}>
                  Level {lv.levelNumber}: {lv.title}
                </option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Question prompt"
              value={questionForm.question}
              onChange={(e) => setQuestionForm({ ...questionForm, question: e.target.value })}
              className="sm:col-span-2 rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            {["A", "B", "C", "D"].map((letter) => (
              <input
                key={letter}
                type="text"
                placeholder={`Option ${letter}`}
                value={questionForm[`option${letter}`]}
                onChange={(e) =>
                  setQuestionForm({ ...questionForm, [`option${letter}`]: e.target.value })
                }
                className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
                required
              />
            ))}
            <select
              value={questionForm.correctOption}
              onChange={(e) => setQuestionForm({ ...questionForm, correctOption: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            >
              <option value="a">Correct: A</option>
              <option value="b">Correct: B</option>
              <option value="c">Correct: C</option>
              <option value="d">Correct: D</option>
            </select>
            <input
              type="text"
              placeholder="Explanation (optional)"
              value={questionForm.explanation}
              onChange={(e) => setQuestionForm({ ...questionForm, explanation: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            />
            <button
              type="submit"
              className="sm:col-span-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white"
            >
              Create Question
            </button>
          </form>

          <div className="flex gap-2">
            <input
              type="search"
              placeholder="Search questions…"
              value={questionSearch}
              onChange={(e) => setQuestionSearch(e.target.value)}
              className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
          </div>

          <div className="space-y-2">
            {questions.map((q) => (
              <div
                key={q.id}
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-sm"
              >
                <div>
                  <p className="font-semibold">{q.question}</p>
                  <p className="text-xs text-slate-400">
                    {q.category} · Correct: {String(q.correctOption || "").toUpperCase()}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => deleteItem(`/admin/questions/${q.id}`, "Question")}
                  className="shrink-0 rounded bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "categories" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitCreate(
                "/admin/categories",
                catForm,
                () => setCatForm({ slug: "", name: "", description: "", icon: "🌱" }),
                "Category"
              );
            }}
            className="grid gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-4 sm:grid-cols-4"
          >
            <input
              type="text"
              placeholder="Slug (e.g. solar-tech)"
              value={catForm.slug}
              onChange={(e) => setCatForm({ ...catForm, slug: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Display Name"
              value={catForm.name}
              onChange={(e) => setCatForm({ ...catForm, name: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Description"
              value={catForm.description}
              onChange={(e) => setCatForm({ ...catForm, description: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            />
            <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-semibold text-white">
              Add Category
            </button>
          </form>
          <div className="grid gap-2 sm:grid-cols-2">
            {categories.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-sm">
                <div>
                  <strong>{c.icon} {c.name}</strong>
                  <p className="text-xs text-slate-400">{c.slug} · {c.levelCount} levels · {c.questionCount} questions</p>
                </div>
                <button
                  type="button"
                  onClick={() => deleteItem(`/admin/categories/${c.id}`, "Category")}
                  className="rounded bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "levels" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitCreate(
                "/admin/levels",
                {
                  ...levelForm,
                  categoryId: Number(levelForm.categoryId),
                  levelNumber: Number(levelForm.levelNumber),
                  difficultyWeight: Number(levelForm.difficultyWeight),
                  passPercentage: Number(levelForm.passPercentage),
                  xpReward: Number(levelForm.xpReward),
                  coinReward: Number(levelForm.coinReward),
                },
                () => setLevelForm((p) => ({ ...p, levelNumber: "", title: "" })),
                "Level"
              );
            }}
            className="grid gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-4 sm:grid-cols-4"
          >
            <select
              value={levelForm.categoryId}
              onChange={(e) => setLevelForm({ ...levelForm, categoryId: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            >
              <option value="">Select Category</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
            <input
              type="number"
              placeholder="Level #"
              value={levelForm.levelNumber}
              onChange={(e) => setLevelForm({ ...levelForm, levelNumber: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Level Title"
              value={levelForm.title}
              onChange={(e) => setLevelForm({ ...levelForm, title: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-semibold text-white">
              Add Level
            </button>
          </form>
          <div className="max-h-96 space-y-2 overflow-y-auto">
            {levels.map((lv) => (
              <div key={lv.id} className="flex items-center justify-between rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-sm">
                <div>
                  <strong>Level {lv.levelNumber}: {lv.title}</strong>
                  <p className="text-xs text-slate-400">
                    {lv.categoryName} · {lv.questionCount} questions · Pass {lv.passPercentage}% · +{lv.xpReward} XP
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => deleteItem(`/admin/levels/${lv.id}`, "Level")}
                  className="rounded bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "badges" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitCreate(
                "/admin/badges",
                { ...badgeForm, threshold: Number(badgeForm.threshold || 1) },
                () => setBadgeForm({ code: "", name: "", description: "", icon: "🏅", criteriaType: "xp_total", threshold: 100 }),
                "Badge"
              );
            }}
            className="grid gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-4 sm:grid-cols-3"
          >
            <input
              type="text"
              placeholder="Code (e.g. B21)"
              value={badgeForm.code}
              onChange={(e) => setBadgeForm({ ...badgeForm, code: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Badge Name"
              value={badgeForm.name}
              onChange={(e) => setBadgeForm({ ...badgeForm, name: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Description"
              value={badgeForm.description}
              onChange={(e) => setBadgeForm({ ...badgeForm, description: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Criteria type (e.g. xp_total)"
              value={badgeForm.criteriaType}
              onChange={(e) => setBadgeForm({ ...badgeForm, criteriaType: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            />
            <input
              type="number"
              placeholder="Threshold"
              value={badgeForm.threshold}
              onChange={(e) => setBadgeForm({ ...badgeForm, threshold: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            />
            <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-semibold text-white">
              Add Badge
            </button>
          </form>
          <div className="grid gap-2 sm:grid-cols-2">
            {badges.map((b) => (
              <div key={b.id} className="flex items-center justify-between rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-sm">
                <div>
                  <strong>{b.icon} {b.code}: {b.name}</strong>
                  <p className="text-xs text-slate-400">{b.description} ({b.criteriaType} ≥ {b.threshold})</p>
                </div>
                <button
                  type="button"
                  onClick={() => deleteItem(`/admin/badges/${b.id}`, "Badge")}
                  className="rounded bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "challenges" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitCreate(
                "/admin/challenge-definitions",
                {
                  ...challengeForm,
                  xpReward: Number(challengeForm.xpReward || 50),
                  coinReward: Number(challengeForm.coinReward || 20),
                },
                () => setChallengeForm({ code: "", title: "", description: "", categorySlug: "sustainable-lifestyle", xpReward: 50, coinReward: 20 }),
                "Challenge"
              );
            }}
            className="grid gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-4 sm:grid-cols-3"
          >
            <input
              type="text"
              placeholder="Code (e.g. C21)"
              value={challengeForm.code}
              onChange={(e) => setChallengeForm({ ...challengeForm, code: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Title"
              value={challengeForm.title}
              onChange={(e) => setChallengeForm({ ...challengeForm, title: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Category slug"
              value={challengeForm.categorySlug}
              onChange={(e) => setChallengeForm({ ...challengeForm, categorySlug: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              placeholder="Description"
              value={challengeForm.description}
              onChange={(e) => setChallengeForm({ ...challengeForm, description: e.target.value })}
              className="sm:col-span-2 rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-semibold text-white">
              Add Challenge
            </button>
          </form>
          <div className="space-y-2">
            {challengeDefs.map((ch) => (
              <div key={ch.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-sm">
                <div>
                  <strong>{ch.code}: {ch.title}</strong>
                  <p className="text-xs text-slate-400">{ch.description} · +{ch.xpReward} XP · {ch.active ? "Active" : "Inactive"}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => toggleActive(`/admin/challenge-definitions/${ch.id}`, ch.active, "Challenge")}
                    className="rounded bg-amber-600 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    {ch.active ? "Disable" : "Enable"}
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteItem(`/admin/challenge-definitions/${ch.id}`, "Challenge")}
                    className="rounded bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "factsTips" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitCreate(
                "/admin/facts-tips",
                factTipForm,
                () => setFactTipForm({ kind: "fact", category: "waste-management", title: "", content: "" }),
                factTipForm.kind === "tip" ? "Eco-Tip" : "Eco-Fact"
              );
            }}
            className="grid gap-3 rounded-xl border border-slate-700 bg-slate-900/80 p-4 sm:grid-cols-3"
          >
            <select
              value={factTipForm.kind}
              onChange={(e) => setFactTipForm({ ...factTipForm, kind: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            >
              <option value="fact">Eco-Fact</option>
              <option value="tip">Eco-Tip</option>
            </select>
            <input
              type="text"
              placeholder="Category slug"
              value={factTipForm.category}
              onChange={(e) => setFactTipForm({ ...factTipForm, category: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              placeholder="Title"
              value={factTipForm.title}
              onChange={(e) => setFactTipForm({ ...factTipForm, title: e.target.value })}
              className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <input
              type="text"
              placeholder="Fact or tip content…"
              value={factTipForm.content}
              onChange={(e) => setFactTipForm({ ...factTipForm, content: e.target.value })}
              className="sm:col-span-2 rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            <button type="submit" className="rounded bg-emerald-600 px-4 py-2 text-sm font-semibold text-white">
              Add Fact / Tip
            </button>
          </form>
          <div className="space-y-2">
            {factsTips.map((item) => (
              <div key={item.id} className="flex items-start justify-between gap-2 rounded-xl border border-slate-700 bg-slate-900/80 p-3 text-sm">
                <div>
                  <span className="mr-2 rounded bg-slate-800 px-2 py-0.5 text-xs uppercase text-emerald-300">{item.kind}</span>
                  <strong>{item.title}</strong>
                  <p className="mt-1 text-xs text-slate-300">{item.content}</p>
                  <p className="text-xs text-slate-500">{item.category} · {item.active ? "Active" : "Hidden"}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => toggleActive(`/admin/facts-tips/${item.id}`, item.active, "Fact/Tip")}
                    className="rounded bg-amber-600 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    {item.active ? "Hide" : "Show"}
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteItem(`/admin/facts-tips/${item.id}`, "Fact/Tip")}
                    className="rounded bg-rose-600 px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
