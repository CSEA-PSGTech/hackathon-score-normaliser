const BASE = import.meta.env.VITE_API_BASE || "http://localhost:5055";

export const getToken = () => localStorage.getItem("token") || "";
export const getUser = () => localStorage.getItem("user") || "";
export const isAuthed = () => !!getToken();
function setAuth(token, user) {
  if (token) { localStorage.setItem("token", token); localStorage.setItem("user", user || ""); }
  else { localStorage.removeItem("token"); localStorage.removeItem("user"); }
}
export function logout() { setAuth(null); }

function authHeaders() {
  const t = getToken();
  return t ? { Authorization: `Bearer ${t}` } : {};
}

async function jreq(path, opts = {}) {
  const res = await fetch(BASE + path, { ...opts, headers: { ...(opts.headers || {}), ...authHeaders() } });
  if (res.status === 401) { setAuth(null); }
  const isJson = (res.headers.get("content-type") || "").includes("application/json");
  const data = isJson ? await res.json() : null;
  if (!res.ok) throw new Error((data && data.error) || `Request failed (${res.status})`);
  return data;
}

export async function login(username, password) {
  const res = await fetch(BASE + "/api/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Login failed");
  setAuth(data.token, data.username);
  return data;
}

export const getDefaults = () => jreq("/api/defaults");
export const getEvents = () => jreq("/api/events");
export const getEvent = (id) => jreq("/api/events/" + id);
export const deleteEvent = (id) => jreq("/api/events/" + id, { method: "DELETE" });
export const normalize = (formData) => jreq("/api/normalize", { method: "POST", body: formData });

export async function exportEvent(id) {
  const res = await fetch(BASE + "/api/events/" + id + "/export", { headers: authHeaders() });
  if (!res.ok) throw new Error("Export failed");
  const blob = await res.blob();
  const cd = res.headers.get("Content-Disposition") || "";
  const m = cd.match(/filename=([^;]+)/);
  const name = m ? m[1].trim().replace(/"/g, "") : "results.xlsx";
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = name; a.click();
  URL.revokeObjectURL(url);
}
