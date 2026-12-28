const API_BASE = "/api/v1";
const TOKEN_KEY = "nss_auth_token";

export function setAuthToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

function getCookie(name: string): string {
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : "";
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const token = getAuthToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = getCookie("csrftoken");
    if (csrf) {
      headers.set("X-CSRFToken", csrf);
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    let msg = errBody.detail;
    if (!msg && typeof errBody === "object" && errBody !== null) {
      const parts = Object.entries(errBody).map(([k, v]) =>
        `${k}: ${Array.isArray(v) ? v.join(", ") : String(v)}`
      );
      if (parts.length > 0) msg = parts.join(" | ");
    }
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export interface UserInfo {
  id: number;
  name: string;
  roll_no: string;
  phone: string;
  role: "volunteer" | "group_leader" | "officer" | "admin";
  must_change_password: boolean;
  token?: string;
}

export interface CampInfo {
  id: number;
  name: string;
  village: string;
  start_date: string;
  end_date: string;
  status: string;
  officer: number;
  officer_name: string;
}

export interface SessionInfo {
  id: number;
  camp: number;
  title: string;
  starts_at: string;
  ends_at: string;
  qr_secret?: string;
}

export interface AttendanceRecord {
  id: number;
  session: number;
  session_title: string;
  user: number;
  user_name: string;
  roll_no: string;
  scanned_at: string;
  synced_at: string;
  method: "qr" | "manual";
  status: "synced" | "approved" | "rejected";
  client_uuid: string;
  note: string;
}

export interface CertificateInfo {
  id: number;
  camp: number;
  camp_name: string;
  user: number;
  user_name: string;
  roll_no: string;
  code: string;
  hours: number;
  issued_at: string;
  revoked_at: string | null;
  valid: boolean;
}

export function formatIST(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}

export function sessionDurationHours(startsAt: string, endsAt: string): number {
  const diffMs = new Date(endsAt).getTime() - new Date(startsAt).getTime();
  if (Number.isNaN(diffMs) || diffMs <= 0) return 0;
  return Math.max(1, Math.ceil(diffMs / 3600000));
}
