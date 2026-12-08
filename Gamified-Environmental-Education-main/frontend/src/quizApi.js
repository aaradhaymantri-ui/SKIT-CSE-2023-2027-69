import { API_URL, authFetch } from "./auth/api";

export async function fetchQuestions(category = "", limit = 10) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (category) params.set("category", category);
  const res = await fetch(`${API_URL}/quiz/questions?${params}`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error("Could not load questions. Please try again.");
  return res.json();
}

export async function submitQuiz(answers, category = "general") {
  const res = await authFetch(`${API_URL}/quiz/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answers, category }),
  });
  if (res.status === 401) throw new Error("Please sign in to save your score.");
  if (!res.ok) throw new Error("Could not submit the quiz. Please try again.");
  return res.json();
}
