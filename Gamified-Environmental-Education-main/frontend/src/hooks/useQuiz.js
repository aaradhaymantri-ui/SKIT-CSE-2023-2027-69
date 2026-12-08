import { useEffect, useState } from "react";
import { fetchQuestions, submitQuiz } from "../quizApi";

export function useQuiz(category = "", limit = 10) {
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({}); // { questionId: "a" }
  const [result, setResult] = useState(null); // { correct, total, points }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    fetchQuestions(category, limit)
      .then((data) => {
        if (!cancelled) setQuestions(data);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [category, limit]);

  const select = (questionId, letter) =>
    setAnswers((prev) => ({ ...prev, [questionId]: letter }));

  const finish = async () => {
    try {
      setError("");
      setResult(await submitQuiz(answers, category || "general"));
    } catch (e) {
      setError(e.message);
    }
  };

  const restart = () => {
    setAnswers({});
    setResult(null);
    setError("");
    setLoading(true);
    fetchQuestions(category, limit)
      .then(setQuestions)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  return { questions, answers, select, finish, restart, result, loading, error };
}
