import {
  AuthResponse,
  ElectricalPlanOption,
  FurniturePlanOption,
  ProjectInput,
  SavedDesignSummary,
  StudioWorkspaceState,
  UserProfile,
  WallPlanOption,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");

function authHeaders(token?: string | null): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function parseError(res: Response): Promise<string> {
  const text = await res.text();
  try {
    const parsed = JSON.parse(text);
    if (parsed?.detail) return String(parsed.detail);
  } catch {
    // ignore JSON parse error
  }
  return text || `HTTP ${res.status}`;
}

async function postJson<T>(url: string, body: unknown, token?: string | null): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  return res.json() as Promise<T>;
}

export async function signupApi(
  fullName: string,
  email: string,
  password: string
): Promise<AuthResponse> {
  return postJson<AuthResponse>("/api/auth/signup", {
    full_name: fullName,
    email,
    password,
  });
}

export async function loginApi(email: string, password: string): Promise<AuthResponse> {
  return postJson<AuthResponse>("/api/auth/login", { email, password });
}

export async function fetchMeApi(token: string): Promise<UserProfile> {
  const res = await fetch(`${API_BASE}/api/auth/me`, {
    headers: authHeaders(token),
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  return res.json() as Promise<UserProfile>;
}

export async function logoutApi(token: string): Promise<void> {
  await fetch(`${API_BASE}/api/auth/logout`, {
    method: "POST",
    headers: authHeaders(token),
  });
}

export async function generateWallOptions(
  project: ProjectInput,
  token: string
): Promise<WallPlanOption[]> {
  const data = await postJson<{ options: WallPlanOption[] }>(
    "/api/generate-wall-options",
    project,
    token
  );
  return data.options;
}

export async function generateFurnitureOptions(
  project: ProjectInput,
  wallPlan: WallPlanOption,
  token: string
): Promise<FurniturePlanOption[]> {
  const data = await postJson<{ options: FurniturePlanOption[] }>(
    "/api/generate-furniture-options",
    { project, wall_plan: wallPlan },
    token
  );
  return data.options;
}

export async function generateElectricalOptions(
  project: ProjectInput,
  wallPlan: WallPlanOption,
  furniturePlan: FurniturePlanOption,
  token: string
): Promise<ElectricalPlanOption[]> {
  const data = await postJson<{ options: ElectricalPlanOption[] }>(
    "/api/generate-electrical-options",
    { project, wall_plan: wallPlan, furniture_plan: furniturePlan },
    token
  );
  return data.options;
}

export async function listDesignsApi(token: string): Promise<SavedDesignSummary[]> {
  const res = await fetch(`${API_BASE}/api/designs`, {
    headers: authHeaders(token),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<SavedDesignSummary[]>;
}

export async function saveDesignApi(
  token: string,
  payload: {
    id: string | null;
    title: string;
    target_sqft: number;
    bhk: number;
    facing: string;
    client_name: string;
    architect_name: string;
    step: number;
    state: StudioWorkspaceState;
  }
): Promise<SavedDesignSummary> {
  return postJson<SavedDesignSummary>("/api/designs", payload, token);
}

export async function loadDesignApi(
  token: string,
  designId: string
): Promise<{ id: string; title: string; step: number; updated_at: string; state: StudioWorkspaceState }> {
  const res = await fetch(`${API_BASE}/api/designs/${encodeURIComponent(designId)}`, {
    headers: authHeaders(token),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json();
}

export async function deleteDesignApi(token: string, designId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/designs/${encodeURIComponent(designId)}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (!res.ok) throw new Error(await parseError(res));
}

export async function downloadBlobPost(
  url: string,
  payload: unknown,
  fallbackFilename: string,
  token: string
): Promise<string> {
  const res = await fetch(`${API_BASE}${url}`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  const cd = res.headers.get("Content-Disposition") || "";
  const match = cd.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
  return filename;
}
