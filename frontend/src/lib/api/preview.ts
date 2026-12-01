/**
 * Design preview mode (GitHub Pages build, NEXT_PUBLIC_PREVIEW=1).
 * There is no backend on static hosting, so API calls are answered in memory with an obviously
 * fake demo account. The whole UI shows a "Предпросмотр дизайна" banner. Never enabled in real builds.
 */
import type { Invite, Member, Organization, Session, User } from "./client";

const now = new Date().toISOString();

let user: User = {
  id: "00000000-0000-7000-8000-000000000001",
  email: "demo@preview.local",
  full_name: "Демо-пользователь",
  role: "user",
  status: "active",
  email_verified_at: now,
  telegram_linked: false,
  allow_ml_training: false,
  settings: { theme: "system", timezone: "Europe/Moscow", quiet_hours: { enabled: false, start: "23:00", end: "08:00" } },
  created_at: now,
};

let orgs: Organization[] = [
  { id: "00000000-0000-7000-8000-0000000000a1", name: "Автоподбор Север (демо)", owner_id: user.id, my_role: "owner", created_at: now },
];
const members: Record<string, Member[]> = {
  [orgs[0].id]: [
    { user_id: user.id, email: user.email, full_name: user.full_name, role: "owner", joined_at: now },
    { user_id: "00000000-0000-7000-8000-000000000002", email: "colleague@preview.local", full_name: "Коллега (демо)", role: "member", joined_at: now },
  ],
};
let invites: Invite[] = [];
const sessions: Session[] = [
  { id: "s1", user_agent: "Этот браузер (предпросмотр)", created_at: now, last_used_at: now, expires_at: now, current: true },
];

const wait = (ms = 250) => new Promise((r) => setTimeout(r, ms));

export async function previewApi(method: string, path: string, body?: unknown): Promise<unknown> {
  await wait();
  const b = (body ?? {}) as Record<string, unknown>;
  const orgMatch = path.match(/^\/organizations\/([^/]+)(\/.*)?$/);

  if (path === "/users/me" && method === "GET") return user;
  if (path === "/users/me" && method === "PATCH") return (user = { ...user, ...b } as User);
  if (path === "/users/me/settings") return (user = { ...user, settings: { ...user.settings, ...b } } as User);
  if (path === "/auth/login" || path === "/auth/refresh") return user;
  if (path === "/auth/register" || path === "/auth/verify-email") return user;
  if (path === "/auth/sessions") return sessions;
  if (path === "/organizations" && method === "GET") return orgs;
  if (path === "/organizations" && method === "POST") {
    const org: Organization = { id: crypto.randomUUID(), name: String(b.name), owner_id: user.id, my_role: "owner", created_at: now };
    orgs = [...orgs, org];
    members[org.id] = [{ user_id: user.id, email: user.email, full_name: user.full_name, role: "owner", joined_at: now }];
    return org;
  }
  if (orgMatch) {
    const [, id, rest = ""] = orgMatch;
    if (rest === "/members" && method === "GET") return members[id] ?? [];
    if (rest === "/invites" && method === "GET") return invites;
    if (rest === "/invites" && method === "POST") {
      const inv: Invite = { id: crypto.randomUUID(), email: String(b.email), role: String(b.role), expires_at: now, created_at: now };
      invites = [...invites, inv];
      return inv;
    }
    if (rest.startsWith("/invites/") && method === "DELETE") {
      invites = invites.filter((i) => !rest.endsWith(i.id));
      return undefined;
    }
    if (rest === "" && method === "DELETE") {
      orgs = orgs.filter((o) => o.id !== id);
      return undefined;
    }
    if (rest === "" && method === "PATCH") return (orgs = orgs.map((o) => (o.id === id ? { ...o, name: String(b.name) } : o))).find((o) => o.id === id);
    if (rest === "" ) return orgs.find((o) => o.id === id);
  }
  if (path === "/users/me/export") return { note: "Предпросмотр дизайна: настоящих данных нет", user };
  return undefined; // other mutations: accepted silently in preview
}
