import React, { useCallback, useEffect, useState } from "react";
import { API_URL, authFetch } from "../auth/api";

const GAME_TYPES = [
  ["quiz", "Custom Quiz"],
  ["word_puzzle", "Word Puzzle"],
  ["drag_and_drop", "Drag & Drop Sorting"],
];

export default function CustomGameCreatorSection({ onStatus }) {
  const [games, setGames] = useState([]);
  const [loading, setLoading] = useState(true);
  const [gameType, setGameType] = useState("quiz");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("waste-management");
  const [description, setDescription] = useState("");
  const [xpReward, setXpReward] = useState(30);

  const [quizQuestions, setQuizQuestions] = useState([
    { prompt: "", options: ["", "", "", ""], correctIndex: 0 },
  ]);
  const [puzzleWords, setPuzzleWords] = useState([
    { word: "", clue: "", fact: "" },
  ]);
  const [binsText, setBinsText] = useState("Recyclable, Organic, Electronic, Hazardous");
  const [dragItems, setDragItems] = useState([
    { name: "", bin: "Recyclable" },
  ]);

  const loadGames = useCallback(async () => {
    setLoading(true);
    try {
      const res = await authFetch(`${API_URL}/admin/custom-games`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Unable to load custom games.");
      setGames(body.games || []);
    } catch (err) {
      onStatus?.({ error: err.message });
    } finally {
      setLoading(false);
    }
  }, [onStatus]);

  useEffect(() => {
    loadGames();
  }, [loadGames]);

  const handleCreateGame = async (e) => {
    e.preventDefault();
    onStatus?.({ error: "", message: "" });

    let config;
    if (gameType === "quiz") {
      config = { questions: quizQuestions };
    } else if (gameType === "word_puzzle") {
      config = { words: puzzleWords };
    } else {
      const bins = binsText
        .split(",")
        .map((b) => b.trim())
        .filter(Boolean);
      config = { bins, items: dragItems };
    }

    try {
      const res = await authFetch(`${API_URL}/admin/custom-games`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          gameType,
          category,
          description,
          xpReward: Number(xpReward || 30),
          config,
        }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Could not create custom game.");

      setTitle("");
      setDescription("");
      setQuizQuestions([{ prompt: "", options: ["", "", "", ""], correctIndex: 0 }]);
      setPuzzleWords([{ word: "", clue: "", fact: "" }]);
      setDragItems([{ name: "", bin: "Recyclable" }]);
      onStatus?.({ message: `Created custom ${gameType.replace("_", " ")}: ${body.game.title}` });
      await loadGames();
    } catch (err) {
      onStatus?.({ error: err.message });
    }
  };

  const toggleActive = async (game) => {
    onStatus?.({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}/admin/custom-games/${game.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active: !game.active }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Unable to update custom game.");
      onStatus?.({ message: `${body.game.title} is now ${body.game.active ? "published" : "hidden"}.` });
      await loadGames();
    } catch (err) {
      onStatus?.({ error: err.message });
    }
  };

  const deleteGame = async (gameId) => {
    onStatus?.({ error: "", message: "" });
    try {
      const res = await authFetch(`${API_URL}/admin/custom-games/${gameId}`, { method: "DELETE" });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || "Unable to delete custom game.");
      onStatus?.({ message: "Custom game deleted." });
      await loadGames();
    } catch (err) {
      onStatus?.({ error: err.message });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-emerald-300">Custom Game Creator</h2>
        <p className="text-xs text-slate-400">
          Build custom quizzes, word puzzles, and drag-and-drop sorting activities that students can play in the Games Hub.
        </p>
      </div>

      <form onSubmit={handleCreateGame} className="space-y-4 rounded-xl border border-slate-700 bg-slate-900/80 p-5">
        <div className="flex flex-wrap gap-2">
          {GAME_TYPES.map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setGameType(key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                gameType === key ? "bg-emerald-600 text-white" : "bg-slate-800 text-slate-300"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <input
            type="text"
            placeholder="Game Title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
            required
          />
          <input
            type="text"
            placeholder="Topic / Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
          <input
            type="number"
            min={5}
            max={200}
            placeholder="XP Reward"
            value={xpReward}
            onChange={(e) => setXpReward(e.target.value)}
            className="rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
          <input
            type="text"
            placeholder="Short description for students…"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="sm:col-span-3 rounded bg-slate-800 px-3 py-2 text-sm text-white"
          />
        </div>

        {gameType === "quiz" && (
          <div className="space-y-3">
            {quizQuestions.map((q, qIdx) => (
              <div key={qIdx} className="space-y-2 rounded-lg border border-slate-800 bg-slate-950/50 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-emerald-300">Question {qIdx + 1}</span>
                  {quizQuestions.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setQuizQuestions(quizQuestions.filter((_, i) => i !== qIdx))}
                      className="text-xs text-rose-400"
                    >
                      Remove
                    </button>
                  )}
                </div>
                <input
                  type="text"
                  placeholder="Question prompt"
                  value={q.prompt}
                  onChange={(e) => {
                    const next = [...quizQuestions];
                    next[qIdx] = { ...next[qIdx], prompt: e.target.value };
                    setQuizQuestions(next);
                  }}
                  className="w-full rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                  required
                />
                <div className="grid gap-2 sm:grid-cols-2">
                  {q.options.map((opt, oIdx) => (
                    <input
                      key={oIdx}
                      type="text"
                      placeholder={`Option ${oIdx + 1}`}
                      value={opt}
                      onChange={(e) => {
                        const next = [...quizQuestions];
                        const opts = [...next[qIdx].options];
                        opts[oIdx] = e.target.value;
                        next[qIdx] = { ...next[qIdx], options: opts };
                        setQuizQuestions(next);
                      }}
                      className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                      required
                    />
                  ))}
                </div>
                <select
                  value={q.correctIndex}
                  onChange={(e) => {
                    const next = [...quizQuestions];
                    next[qIdx] = { ...next[qIdx], correctIndex: Number(e.target.value) };
                    setQuizQuestions(next);
                  }}
                  className="rounded bg-slate-800 px-3 py-1.5 text-xs text-white"
                >
                  {q.options.map((_, oIdx) => (
                    <option key={oIdx} value={oIdx}>Correct Option: #{oIdx + 1}</option>
                  ))}
                </select>
              </div>
            ))}
            <button
              type="button"
              onClick={() => setQuizQuestions([...quizQuestions, { prompt: "", options: ["", "", "", ""], correctIndex: 0 }])}
              className="rounded bg-slate-700 px-3 py-1.5 text-xs font-semibold text-white"
            >
              + Add Question
            </button>
          </div>
        )}

        {gameType === "word_puzzle" && (
          <div className="space-y-3">
            {puzzleWords.map((w, wIdx) => (
              <div key={wIdx} className="grid gap-2 rounded-lg border border-slate-800 bg-slate-950/50 p-3 sm:grid-cols-3">
                <input
                  type="text"
                  placeholder="Word (e.g. COMPOST)"
                  value={w.word}
                  onChange={(e) => {
                    const next = [...puzzleWords];
                    next[wIdx] = { ...next[wIdx], word: e.target.value };
                    setPuzzleWords(next);
                  }}
                  className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                  required
                />
                <input
                  type="text"
                  placeholder="Clue"
                  value={w.clue}
                  onChange={(e) => {
                    const next = [...puzzleWords];
                    next[wIdx] = { ...next[wIdx], clue: e.target.value };
                    setPuzzleWords(next);
                  }}
                  className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                  required
                />
                <input
                  type="text"
                  placeholder="Eco-Fact (optional)"
                  value={w.fact}
                  onChange={(e) => {
                    const next = [...puzzleWords];
                    next[wIdx] = { ...next[wIdx], fact: e.target.value };
                    setPuzzleWords(next);
                  }}
                  className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                />
              </div>
            ))}
            <button
              type="button"
              onClick={() => setPuzzleWords([...puzzleWords, { word: "", clue: "", fact: "" }])}
              className="rounded bg-slate-700 px-3 py-1.5 text-xs font-semibold text-white"
            >
              + Add Word
            </button>
          </div>
        )}

        {gameType === "drag_and_drop" && (
          <div className="space-y-3">
            <input
              type="text"
              placeholder="Comma-separated bins (e.g. Recyclable, Organic, Electronic, Hazardous)"
              value={binsText}
              onChange={(e) => setBinsText(e.target.value)}
              className="w-full rounded bg-slate-800 px-3 py-2 text-sm text-white"
              required
            />
            {dragItems.map((item, idx) => (
              <div key={idx} className="grid gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="Item name (e.g. Banana Peel)"
                  value={item.name}
                  onChange={(e) => {
                    const next = [...dragItems];
                    next[idx] = { ...next[idx], name: e.target.value };
                    setDragItems(next);
                  }}
                  className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                  required
                />
                <input
                  type="text"
                  placeholder="Target Bin (must match a bin above)"
                  value={item.bin}
                  onChange={(e) => {
                    const next = [...dragItems];
                    next[idx] = { ...next[idx], bin: e.target.value };
                    setDragItems(next);
                  }}
                  className="rounded bg-slate-800 px-3 py-1.5 text-sm text-white"
                  required
                />
              </div>
            ))}
            <button
              type="button"
              onClick={() => setDragItems([...dragItems, { name: "", bin: "Recyclable" }])}
              className="rounded bg-slate-700 px-3 py-1.5 text-xs font-semibold text-white"
            >
              + Add Sorting Item
            </button>
          </div>
        )}

        <button type="submit" className="rounded-lg bg-emerald-600 px-5 py-2 text-sm font-semibold text-white">
          Publish Custom Game
        </button>
      </form>

      <div className="space-y-2">
        <h3 className="text-base font-bold text-slate-200">Created Custom Games ({games.length})</h3>
        {loading ? (
          <p className="text-sm text-slate-400">Loading custom games…</p>
        ) : games.length === 0 ? (
          <p className="rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-sm text-slate-400">
            No custom games created yet.
          </p>
        ) : (
          games.map((g) => (
            <div key={g.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-700 bg-slate-900/80 p-4 text-sm">
              <div>
                <span className="mr-2 rounded bg-slate-800 px-2 py-0.5 text-xs uppercase text-sky-300">{g.gameType}</span>
                <strong>{g.title}</strong>
                <p className="mt-1 text-xs text-slate-400">
                  {g.category} · +{g.xpReward} XP · {g.active ? "Published" : "Hidden"}
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => toggleActive(g)}
                  className="rounded bg-amber-600 px-3 py-1 text-xs font-semibold text-white"
                >
                  {g.active ? "Hide" : "Publish"}
                </button>
                <button
                  type="button"
                  onClick={() => deleteGame(g.id)}
                  className="rounded bg-rose-600 px-3 py-1 text-xs font-semibold text-white"
                >
                  Delete
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
