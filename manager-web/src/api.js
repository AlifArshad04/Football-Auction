function inferApiBase() {
  if (import.meta.env.VITE_API_BASE) return import.meta.env.VITE_API_BASE;
  if (typeof window !== "undefined") {
    const { protocol, hostname } = window.location;
    const scheme = protocol.startsWith("https") ? "https" : "http";
    return `${scheme}://${hostname}:8000`;
  }
  return "http://localhost:8000";
}

const API_BASE = inferApiBase();

export async function apiFetch(path, { method = "GET", body, token } = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data?.detail || data?.errors || res.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

export function connectSocket(onMessage) {
  const ws = new WebSocket(`${API_BASE.replace(/^http/, "ws")}/ws/auction`);
  ws.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data);
      onMessage(msg);
    } catch (e) {
      console.error("WS parse error", e);
    }
  };
  return ws;
}
