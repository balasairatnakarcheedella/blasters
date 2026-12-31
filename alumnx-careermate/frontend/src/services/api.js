const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const AUTH_TOKEN_KEY = "careermate.accessToken";
const AUTH_USER_KEY = "careermate.user";

function authHeaders(headers = {}) {
  const token = sessionStorage.getItem(AUTH_TOKEN_KEY);
  return token ? { ...headers, Authorization: `Bearer ${token}` } : headers;
}

async function responseJson(response, message) {
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const failure = new Error(error.detail || message);
    failure.status = response.status;
    throw failure;
  }
  return response.json();
}

export function getStoredAuth() {
  const token = sessionStorage.getItem(AUTH_TOKEN_KEY);
  const rawUser = sessionStorage.getItem(AUTH_USER_KEY);
  if (!token || !rawUser) return null;
  try {
    return { access_token: token, user: JSON.parse(rawUser) };
  } catch {
    sessionStorage.removeItem(AUTH_TOKEN_KEY);
    sessionStorage.removeItem(AUTH_USER_KEY);
    return null;
  }
}

export function storeAuth(auth) {
  sessionStorage.setItem(AUTH_TOKEN_KEY, auth.access_token);
  sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(auth.user));
}

export function clearAuth() {
  sessionStorage.removeItem(AUTH_TOKEN_KEY);
  sessionStorage.removeItem(AUTH_USER_KEY);
}

export async function checkHealth() {
  const response = await fetch(`${API_BASE}/api/health`);
  if (!response.ok) throw new Error("Backend health check failed");
  return response.json();
}

export async function sendChatMessage(message, conversationId = null) {
  const response = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ message, conversation_id: conversationId }),
  });
  return responseJson(response, "Chat request failed");
}

export async function getConversations() {
  const response = await fetch(`${API_BASE}/api/chat/conversations`, { headers: authHeaders() });
  return responseJson(response, "Could not load conversations");
}

export async function registerAccount(payload) {
  const response = await fetch(`${API_BASE}/api/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return responseJson(response, "Account creation failed");
}

export async function loginAccount(payload) {
  const response = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return responseJson(response, "Sign in failed");
}

export async function analyzeResume(file, useAi = false) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("use_ai", String(useAi));
  const response = await fetch(`${API_BASE}/api/resume/analyze`, {
    method: "POST",
    headers: authHeaders(),
    body: formData,
  });
  return responseJson(response, "Resume analysis failed");
}

export async function searchJobs(keyword) {
  const response = await fetch(`${API_BASE}/api/jobs/search?keyword=${encodeURIComponent(keyword)}`, {
    headers: authHeaders(),
  });
  return responseJson(response, "Job search failed");
}

export async function searchJobsByResume(skills, roles) {
  const response = await fetch(`${API_BASE}/api/jobs/search-by-resume`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ skills, roles }),
  });
  return responseJson(response, "Job search failed");
}

export async function submitFeedback(conversationId, rating, comment = "") {
  const response = await fetch(`${API_BASE}/api/analytics/feedback`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ conversation_id: conversationId, rating, comment }),
  });
  return responseJson(response, "Feedback could not be submitted");
}

export async function getAnalytics() {
  const response = await fetch(`${API_BASE}/api/analytics/dashboard`, { headers: authHeaders() });
  return responseJson(response, "Analytics could not be loaded");
}
