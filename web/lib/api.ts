import type { ApiError } from "./types";

// En production, le navigateur appelle le proxy same-origin `/api/v1` de Next.
// `NEXT_PUBLIC_API_URL` reste disponible pour un déploiement API séparé.
export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";
export const API_INTERNAL = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

export class ApiRequestError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(status: number, error: ApiError) {
    super(error.message || "Erreur inattendue.");
    this.status = status;
    this.code = error.code || "http_error";
    this.details = error.details;
  }
}

type FetchOptions = RequestInit & { json?: unknown };

export async function apiFetch<T>(
  path: string,
  options: FetchOptions = {},
  base = API_BASE,
): Promise<T> {
  const { json, headers, ...rest } = options;
  const response = await fetch(`${base}/api/v1${path}`, {
    ...rest,
    credentials: "include",
    headers: {
      ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(headers ?? {}),
    },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });

  if (response.status === 204) return undefined as T;

  const data = (await response.json().catch(() => null)) as unknown;
  if (!response.ok) {
    const err = (data && typeof data === "object" ? data : null) as ApiError | null;
    throw new ApiRequestError(
      response.status,
      err ?? { code: "http_error", message: "Erreur de communication.", details: null },
    );
  }
  return data as T;
}

export function coverUrl(coverPath: string): string {
  if (coverPath.startsWith("http")) return coverPath;
  return API_BASE ? `${API_BASE}${coverPath}` : coverPath;
}

export function levelLabel(level: string): string {
  return { debutant: "Débutant", intermediaire: "Intermédiaire", avance: "Avancé" }[level] ?? level;
}

export function languageLabel(language: string): string {
  return language === "en" ? "Anglais" : "Français";
}

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (!hours) return `${rest} min`;
  if (!rest) return `${hours} h`;
  return `${hours} h ${rest} min`;
}

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" }).format(new Date(value));
}
