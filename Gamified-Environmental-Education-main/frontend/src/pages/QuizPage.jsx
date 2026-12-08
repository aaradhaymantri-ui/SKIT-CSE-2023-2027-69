// NEW FILE: Gamified-Environmental-Education-main/src/pages/QuizPage.jsx
// A complete quiz screen. It is a NEW file, so your old Quiz.jsx is not touched.
// To use it: point your quiz route to <QuizPage /> instead of <Quiz />.
import { useState } from "react";
import { useQuiz } from "../hooks/useQuiz";

export default function QuizPage() {
  const { questions, answers, select, finish, restart, result, loading, error } = useQuiz("", 10);
  const [index, setIndex] = useState(0);

  const current = questions[index];
  const isLast = index === questions.length - 1;
  const chosen = current ? answers[current.id] : undefined;

  if (loading) {
    return <p className="p-8 text-center text-stone-600">Loading questions…</p>;
  }

  if (result) {
    return (
      <main className="mx-auto max-w-xl p-6">
        <h1 className="text-3xl font-bold text-emerald-900">
          You got {result.correct} of {result.total} right
        </h1>
        <p className="mt-2 text-stone-700">You earned {result.points} Eco-Points.</p>
        <button
          onClick={() => { setIndex(0); restart(); }}
          className="mt-6 rounded-md bg-emerald-800 px-5 py-2 font-medium text-white hover:bg-emerald-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
        >
          Play again
        </button>
      </main>
    );
  }

  if (!current) {
    return (
      <p className="p-8 text-center text-stone-600">
        {error || "No questions yet. Run seed_quiz.py to add some."}
      </p>
    );
  }

  return (
    <main className="mx-auto max-w-xl p-6">
      <p className="text-sm text-stone-600">
        Question {index + 1} of {questions.length}
      </p>
      <div className="mt-1 h-1.5 w-full rounded bg-stone-200">
        <div
          className="h-1.5 rounded bg-emerald-700 transition-all"
          style={{ width: `${((index + 1) / questions.length) * 100}%` }}
        />
      </div>

      <h1 className="mt-6 text-2xl font-semibold text-stone-900">{current.question}</h1>

      <div className="mt-5 space-y-3" role="radiogroup" aria-label="Answer options">
        {Object.entries(current.options).map(([letter, text]) => (
          <button
            key={letter}
            role="radio"
            aria-checked={chosen === letter}
            onClick={() => select(current.id, letter)}
            className={
              "block w-full rounded-md border px-4 py-3 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 " +
              (chosen === letter
                ? "border-emerald-800 bg-emerald-50 text-emerald-950"
                : "border-stone-300 bg-white text-stone-800 hover:border-emerald-700")
            }
          >
            {text}
          </button>
        ))}
      </div>

      {error && <p className="mt-4 text-sm text-red-700">{error}</p>}

      <div className="mt-6 flex justify-between">
        <button
          onClick={() => setIndex(index - 1)}
          disabled={index === 0}
          className="rounded-md px-4 py-2 text-stone-700 disabled:opacity-40"
        >
          Back
        </button>
        {isLast ? (
          <button
            onClick={finish}
            disabled={!chosen}
            className="rounded-md bg-emerald-800 px-5 py-2 font-medium text-white hover:bg-emerald-900 disabled:opacity-40"
          >
            Finish quiz
          </button>
        ) : (
          <button
            onClick={() => setIndex(index + 1)}
            disabled={!chosen}
            className="rounded-md bg-emerald-800 px-5 py-2 font-medium text-white hover:bg-emerald-900 disabled:opacity-40"
          >
            Next question
          </button>
        )}
      </div>
    </main>
  );
}
