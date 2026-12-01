import type { components } from "./schema";

export type Problem = {
  type: string;
  title: string;
  status: number;
  code: string;
  detail: string;
  errors: { loc: string[]; msg: string; type: string }[];
};

export class ApiError extends Error {
  constructor(public readonly problem: Problem) {
    super(problem.detail || problem.title);
  }
  get status() {
    return this.problem.status;
  }
  get code() {
    return this.problem.code;
  }
  /** First validation message for a field, e.g. fieldError("password"). */
  fieldError(field: string): string | undefined {
    const e = this.problem.errors.find((x) => x.loc[x.loc.length - 1] === field);
    return e?.msg.replace(/^Value error, /, "");
  }
}

export type User = components["schemas"]["UserOut"];
export type UserSettings = components["schemas"]["UserSettings"];
export type Organization = components["schemas"]["OrganizationOut"];
export type Member = components["schemas"]["MemberOut"];
export type Invite = components["schemas"]["InviteOut"];
export type Session = components["schemas"]["SessionOut"];
export type Plan = components["schemas"]["PlanOut"];
export type Entitlements = components["schemas"]["EntitlementsOut"];
export type ListingCardT = components["schemas"]["ListingCard"];
export type ListingDetailT = components["schemas"]["ListingDetail"];
export type SearchIn = components["schemas"]["SearchIn"];
export type SearchFiltersT = components["schemas"]["SearchFilters"];
export type SearchOut = components["schemas"]["SearchOut"];
export type ImportJob = components["schemas"]["ImportJobOut"];
export type MakeT = components["schemas"]["MakeOut"];
export type ModelT = components["schemas"]["ModelOut"];
export type RegionT = components["schemas"]["RegionOut"];
export type CityT = components["schemas"]["CityOut"];

const API_BASE = "/api/v1";
const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

function readCookie(name: string): string | undefined {
  if (typeof document === "undefined") return undefined;
  return document.cookie
    .split("; ")
    .find((c) => c.startsWith(`${name}=`))
    ?.split("=")[1];
}

let refreshing: Promise<boolean> | null = null;

/** Single-flight refresh: concurrent 401s share one /auth/refresh call. */
function refreshSession(): Promise<boolean> {
  refreshing ??= rawFetch("POST", "/auth/refresh")
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

function rawFetch(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const csrf = readCookie("csrf_token");
  if (csrf && !SAFE.has(method)) headers["X-CSRF-Token"] = csrf;
  return fetch(API_BASE + path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

const NO_REFRESH = new Set(["/auth/login", "/auth/refresh", "/auth/register", "/auth/logout"]);

export const IS_PREVIEW = process.env.NEXT_PUBLIC_PREVIEW === "1";

export async function api<T = unknown>(method: string, path: string, body?: unknown): Promise<T> {
  if (IS_PREVIEW) {
    const { previewApi } = await import("./preview");
    return (await previewApi(method, path, body)) as T;
  }
  let res: Response;
  try {
    res = await rawFetch(method, path, body);
    if (res.status === 401 && !NO_REFRESH.has(path) && (await refreshSession())) {
      res = await rawFetch(method, path, body);
    }
  } catch {
    throw new ApiError({
      type: "network",
      title: "Нет соединения",
      status: 0,
      code: "network_error",
      detail: "Не удалось связаться с сервером. Проверьте подключение.",
      errors: [],
    });
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(
      data && typeof data === "object" && "code" in data
        ? (data as Problem)
        : { type: "http", title: "Ошибка", status: res.status, code: "http_error", detail: res.statusText, errors: [] },
    );
  }
  return data as T;
}

export const apiGet = <T,>(path: string) => api<T>("GET", path);
export const apiPost = <T,>(path: string, body?: unknown) => api<T>("POST", path, body ?? {});
export const apiPatch = <T,>(path: string, body: unknown) => api<T>("PATCH", path, body);
export const apiDelete = <T,>(path: string, body?: unknown) => api<T>("DELETE", path, body);
