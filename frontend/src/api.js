const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export function getDeviceId() {
  const key = "fintech_device_id";
  let id = localStorage.getItem(key);
  if (!id) {
    id = `web-${crypto.randomUUID()}`;
    localStorage.setItem(key, id);
  }
  return id;
}

export function getToken() {
  return localStorage.getItem("fintech_token") || "";
}

export function setSession(token, deviceId) {
  localStorage.setItem("fintech_token", token);
  if (deviceId) localStorage.setItem("fintech_device_id", deviceId);
}

export function clearSession() {
  localStorage.removeItem("fintech_token");
}

async function parseResponse(res) {
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const detail =
      (data && typeof data === "object" && data.detail) ||
      (typeof data === "string" && data) ||
      `Request failed (${res.status})`;
    const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export async function api(path, { method = "GET", body, token, idempotencyKey } = {}) {
  const headers = { "Content-Type": "application/json" };
  const deviceId = getDeviceId();
  headers["X-Device-ID"] = deviceId;
  if (token) headers.Authorization = `Bearer ${token}`;
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  return parseResponse(res);
}
