export const API_URL = import.meta.env.VITE_API_URL
  || `${window.location.protocol}//${window.location.hostname}:5000`;

export const DEMO_USER = {
  id: 1,
  name: "Demo User",
  email: "demo@ecoquest.local",
  role: "user",
};

let accessToken = null;
let refreshInFlight = null;

export function isDemoMode() {
  return localStorage.getItem("ecoquest-demo-mode") === "true";
}

export function setDemoMode(enabled) {
  if (enabled) {
    localStorage.setItem("ecoquest-demo-mode", "true");
    accessToken = "demo-token";
    saveUser(DEMO_USER);
    return;
  }

  localStorage.removeItem("ecoquest-demo-mode");
  clearSavedUser();
}

function saveUser(user) {
  localStorage.removeItem("authToken");
  localStorage.setItem("currentUser", JSON.stringify(user));
  localStorage.setItem("userName", user.name);
}

function clearSavedUser() {
  accessToken = null;
  localStorage.removeItem("currentUser");
  localStorage.removeItem("userName");
  localStorage.removeItem("authToken");
  window.dispatchEvent(new Event("ecoquest:session-expired"));
}

function mockJsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

async function requestCsrfToken() {
  const response = await fetch(`${API_URL}/auth/csrf`, {
    credentials: "include",
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Please sign in again.");
  }
  return data.csrfToken;
}

export async function signIn(email, password) {
  return authenticate("/signin", email, password);
}

async function authenticate(path, email, password) {
  const response = await fetch(`${API_URL}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Sign in failed.");
  }
  accessToken = data.accessToken;
  saveUser(data.user);
  return data.user;
}

async function rotateRefreshToken() {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const csrfToken = await requestCsrfToken();
    const response = await fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRF-Token": csrfToken },
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Your session has expired.");
    }
    accessToken = data.accessToken;
    saveUser(data.user);
    return data;
  })();
  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}

export async function restoreSession() {
  if (isDemoMode()) {
    saveUser(DEMO_USER);
    accessToken = "demo-token";
    return DEMO_USER;
  }

  try {
    const data = await rotateRefreshToken();
    return data.user;
  } catch {
    clearSavedUser();
    return null;
  }
}

export async function authFetch(url, options = {}) {
  if (isDemoMode()) {
    if (url.includes("/profile")) {
      return mockJsonResponse({ user: DEMO_USER });
    }
    if (url.includes("/missions")) {
      if (url.includes("/complete")) {
        return mockJsonResponse({ message: "Mission completed", stats: { points: 210, completedCount: 3, streak: 4 } }, 201);
      }
      return mockJsonResponse({
        missions: [
          { id: 1, title: "Carry a cloth bag", description: "Use a cloth bag for shopping this week.", frequency: "weekly", points: 50, completed: true, reflection: "Used my reusable bag for all shopping trips." },
          { id: 2, title: "Plant a sapling", description: "Plant and care for a native sapling.", frequency: "daily", points: 75, completed: false, reflection: "" },
          { id: 3, title: "Turn off unused lights", description: "Save electricity by switching off lights when not needed.", frequency: "daily", points: 40, completed: true, reflection: "Turned off extra lights at the hostel." },
        ],
        stats: { points: 210, completedCount: 3, streak: 4 },
      });
    }
    return mockJsonResponse({ ok: true });
  }

  if (!accessToken) {
    try {
      await rotateRefreshToken();
    } catch {
      // Let the protected API return its normal 401 response.
    }
  }

  const sendRequest = () => {
    const headers = new Headers(options.headers || {});
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    return fetch(url, {
      ...options,
      headers,
      credentials: "include",
    });
  };

  let response = await sendRequest();
  if (response.status === 401) {
    try {
      await rotateRefreshToken();
      response = await sendRequest();
    } catch {
      clearSavedUser();
    }
  }
  return response;
}

export async function signOut() {
  try {
    const csrfToken = await requestCsrfToken();
    await fetch(`${API_URL}/auth/logout`, {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRF-Token": csrfToken },
    });
  } finally {
    clearSavedUser();
  }
}
