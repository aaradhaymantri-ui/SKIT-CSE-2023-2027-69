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

export async function fetchCategories() {
  const res = await fetch(`${API_URL}/quiz/categories`, { credentials: "include" });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not load quiz categories.");
  return data.categories || [];
}

export async function fetchLevels(category = "") {
  const params = category ? `?category=${encodeURIComponent(category)}` : "";
  const res = await authFetch(`${API_URL}/quiz/levels${params}`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not load quiz levels.");
  return data.levels || [];
}

export async function startLevelQuiz(levelId) {
  const res = await authFetch(`${API_URL}/quiz/levels/${levelId}/start`, {
    method: "POST",
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not start level quiz.");
  return data;
}

export async function startDailyQuiz() {
  const res = await authFetch(`${API_URL}/quiz/daily/start`, {
    method: "POST",
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not load daily quiz.");
  return data;
}

export async function getActiveQuizSession() {
  const res = await authFetch(`${API_URL}/quiz/sessions/active`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not check active quiz session.");
  return data.session || null;
}

export async function saveQuizProgress(sessionId, currentIndex, answers) {
  const res = await authFetch(`${API_URL}/quiz/sessions/${sessionId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ currentIndex, answers }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not save quiz progress.");
  return data;
}

export async function submitQuizSession(sessionId, answers) {
  const res = await authFetch(`${API_URL}/quiz/sessions/${sessionId}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answers }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not submit quiz.");
  return data;
}

export async function fetchQuizHistory() {
  const res = await authFetch(`${API_URL}/quiz/history`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not load quiz history.");
  return data.attempts || [];
}

export async function fetchQuizAttemptDetail(attemptId) {
  const res = await authFetch(`${API_URL}/quiz/attempts/${attemptId}`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Could not load attempt details.");
  return data;
}
