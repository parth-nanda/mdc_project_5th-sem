export const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

/** fetch wrapper: adds the login token, parses JSON, throws readable errors */
export async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = localStorage.getItem("carebridge_token");
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${API}${path}`, { ...options, headers });
  } catch {
    throw new ApiError("network", 0);
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    /* non-JSON response */
  }

  if (!response.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : "";
    throw new ApiError(detail || "generic", response.status);
  }

  return data;
}

export function initials(name) {
  if (!name) return "PT";
  return name
    .trim()
    .split(/\s+/)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export function greetingKey() {
  const hour = new Date().getHours();
  if (hour < 12) return "greeting.morning";
  if (hour < 17) return "greeting.afternoon";
  return "greeting.evening";
}

/** "2026-09-25" -> "25 Sept 2026" / "25 सित॰ 2026" using the browser's own locale data */
export function formatDate(value, lang) {
  if (!value) return "";
  const parsed = new Date(`${String(value).slice(0, 10)}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return parsed.toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/**
 * Build one consistent view of the three agents + overall care from the
 * backend (patient route and caregiver route return different shapes).
 * Only status CODES are used, so every message can be translated.
 */
export function normalizeCoordinator(raw, source) {
  let recovery = "no_data";
  let medication = "no_data";
  let followups = "no_data";
  let workflow = ["Recovery Agent", "Medication Agent", "Follow-up Agent", "Care Coordinator"];

  if (source === "caregiver") {
    recovery = raw?.recovery?.analysis?.status || "no_data";
    medication = raw?.medication?.analysis?.status || "no_data";
    followups = raw?.followups?.analysis?.status || "no_data";
    workflow = raw?.agent_workflow || workflow;
  } else {
    recovery = raw?.agents?.recovery?.status || "no_data";
    medication = raw?.agents?.medication?.status || "no_data";
    const fu = raw?.agents?.followup?.status;
    followups = fu === "good" ? "complete" : fu || "no_data";
  }

  const alerts = [];
  if (recovery === "attention") alerts.push("recovery");
  if (medication === "attention") alerts.push("medication");
  if (followups === "attention") alerts.push("followups");

  return {
    recovery,
    medication,
    followups,
    alerts,
    overall: alerts.length ? "attention" : "stable",
    workflow,
  };
}
