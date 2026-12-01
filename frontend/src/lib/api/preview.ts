/**
 * Design preview mode (GitHub Pages build, NEXT_PUBLIC_PREVIEW=1).
 * There is no backend on static hosting, so API calls are answered in memory with an obviously
 * fake demo account. The whole UI shows a "Предпросмотр дизайна" banner. Never enabled in real builds.
 */
import type { Entitlements, Invite, Member, Organization, Plan, Session, User } from "./client";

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

// Same plan set as the backend migration 0002.
const F = (teams: boolean, instant: boolean, deep: boolean, exp: boolean) => ({
  full_analytics: true, price_history: true, auctions_calculator: true, telegram_alerts: true,
  instant_alerts: instant, auto_deep_analysis: deep, export: exp, teams,
});
const PLANS: Plan[] = [
  { code: "FREE", name: "Бесплатный", price_month: null, description: "Вся аналитика по каждой машине: оценка рынка, прибыль, индекс и риски. Без оплаты.",
    features: F(false, false, false, false),
    limits: { saved_searches: 1, alert_delay_min: 30, photo_ai_per_month: 3, vehicle_checks_per_month: 0, favorites: 30, deals: 5, cost_profiles: 1, seats: 1 } },
  { code: "START", name: "Старт", price_month: null, description: "Для регулярной работы: мгновенные уведомления и больше сохранённых поисков.",
    features: F(false, true, false, false),
    limits: { saved_searches: 5, alert_delay_min: 0, photo_ai_per_month: 20, vehicle_checks_per_month: 0, favorites: 300, deals: null, cost_profiles: 3, seats: 1 } },
  { code: "PRO", name: "Про", price_month: null, description: "Для профессионалов: автоматический глубокий анализ лучших вариантов и проверки истории.",
    features: F(false, true, true, true),
    limits: { saved_searches: 20, alert_delay_min: 0, photo_ai_per_month: 100, vehicle_checks_per_month: 10, favorites: null, deals: null, cost_profiles: 10, seats: 1 } },
  { code: "BUSINESS", name: "Бизнес", price_month: null, description: "Для команд и дилеров: сотрудники, роли, общие списки и сделки.",
    features: F(true, true, true, true),
    limits: { saved_searches: 60, alert_delay_min: 0, photo_ai_per_month: 300, vehicle_checks_per_month: 40, favorites: null, deals: null, cost_profiles: null, seats: 5 } },
];
let planCode = "FREE";

const DEMO_ORG: Organization = {
  id: "00000000-0000-7000-8000-0000000000a1", name: "Автоподбор Север (демо)", owner_id: user.id, my_role: "owner",
  created_at: now, plan_active: true, seats_limit: 5, seats_used: 2,
};
let orgs: Organization[] = [];
const members: Record<string, Member[]> = {
  [DEMO_ORG.id]: [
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
  if (path === "/plans") return PLANS;
  if (path === "/subscriptions/me") {
    const plan = PLANS.find((p) => p.code === planCode)!;
    return { plan, status: planCode === "FREE" ? "default" : "active", billing_available: false } satisfies Entitlements;
  }
  if (path === "/__preview/plan") {
    planCode = String(b.code);
    if (planCode === "BUSINESS" && !orgs.length) orgs = [DEMO_ORG];
    return undefined;
  }
  if (path === "/organizations" && method === "POST") {
    const org: Organization = {
      id: crypto.randomUUID(), name: String(b.name), owner_id: user.id, my_role: "owner", created_at: now,
      plan_active: true, seats_limit: 5, seats_used: 1,
    };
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
