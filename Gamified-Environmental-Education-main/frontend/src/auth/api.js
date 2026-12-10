export const API_URL = import.meta.env.VITE_API_URL
  || `${window.location.protocol}//${window.location.hostname}:5000`;

let accessToken = null;
let refreshInFlight = null;

function saveUser(user) {
  localStorage.removeItem("authToken");
  localStorage.removeItem("ecoquest-demo-mode");
  localStorage.setItem("currentUser", JSON.stringify(user));
  localStorage.setItem("userName", user.name);
}

function clearSavedUser() {
  accessToken = null;
  localStorage.removeItem("currentUser");
  localStorage.removeItem("userName");
  localStorage.removeItem("authToken");
  localStorage.removeItem("ecoquest-demo-mode");
  window.dispatchEvent(new Event("ecoquest:session-expired"));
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

export async function signIn(email, password, portal) {
  return authenticate("/signin", email, password, portal);
}

async function authenticate(path, email, password, portal) {
  let response;
  const payload = portal ? { email, password, portal } : { email, password };
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch (err) {
    if (/failed to fetch|network/i.test(err?.message || "")) {
      throw new Error(
        `Could not reach the EcoQuest backend server at ${API_URL}. Make sure the Flask backend is running on port 5000.`
      );
    }
    throw err;
  }
  const data = await response.json().catch(() => ({}));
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
  localStorage.removeItem("ecoquest-demo-mode");
  try {
    const data = await rotateRefreshToken();
    return data.user;
  } catch {
    clearSavedUser();
    return null;
  }
}

export async function authFetch(url, options = {}) {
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
