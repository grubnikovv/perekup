/**
 * Design preview mode (GitHub Pages build, NEXT_PUBLIC_PREVIEW=1).
 * There is no backend on static hosting, so API calls are answered in memory with an obviously
 * fake demo account. The whole UI shows a "Предпросмотр дизайна" banner. Never enabled in real builds.
 */
import type { Entitlements, Invite, Member, Organization, Plan, Session, User } from "./client";

const now = new Date().toISOString();

let user: User = {
  id: "00000000-0000-7000-8000-000000000001",
  public_id: 4829137,
  email: "demo@preview.local",
  full_name: "Демо-пользователь",
  role: "admin", // preview shows the owner view, including the admin page
  status: "active",
  email_verified_at: now,
  telegram_linked: false,
  allow_ml_training: false,
  settings: { theme: "system", timezone: "Europe/Moscow", quiet_hours: { enabled: false, start: "23:00", end: "08:00" } },
  created_at: now,
};

// Same plan set as backend migration 0003.
const PAID = { platform_deals: true, deals_teaser: true, price_history: true, auctions_calculator: true, alerts: true, instant_alerts: true };
const PLANS: Plan[] = [
  { code: "FREE", name: "Бесплатный", price_month: "0.00", price_month_yearly: "0.00",
    description: "Попробуйте анализ на своих машинах. Найденные платформой выгодные варианты — на платных тарифах.",
    features: { platform_deals: false, deals_teaser: true, price_history: false, auctions_calculator: false, alerts: false, instant_alerts: false, auto_deep_analysis: false, export: false, teams: false },
    limits: { own_cars_per_month: 5, saved_searches: 0, photo_ai_per_month: 1, vehicle_checks_per_month: 0, favorites: 0, deals: 3, cost_profiles: 1, seats: 1 } },
  { code: "START", name: "Старт", price_month: "1490.00", price_month_yearly: "1190.00",
    description: "Все найденные выгодные машины с прибылью и ссылкой на продавца, мгновенные уведомления.",
    features: { ...PAID, auto_deep_analysis: false, export: false, teams: false },
    limits: { own_cars_per_month: 30, saved_searches: 5, photo_ai_per_month: 20, vehicle_checks_per_month: 0, favorites: 300, deals: null, cost_profiles: 3, seats: 1 } },
  { code: "PRO", name: "Про", price_month: "3990.00", price_month_yearly: "3190.00",
    description: "Для профессионалов: автоматический глубокий анализ лучших вариантов и проверки истории.",
    features: { ...PAID, auto_deep_analysis: true, export: true, teams: false },
    limits: { own_cars_per_month: null, saved_searches: 20, photo_ai_per_month: 100, vehicle_checks_per_month: 10, favorites: null, deals: null, cost_profiles: 10, seats: 1 } },
  { code: "BUSINESS", name: "Бизнес", price_month: "9990.00", price_month_yearly: "7990.00",
    description: "Для команд и дилеров: сотрудники, роли, общие списки и сделки.",
    features: { ...PAID, auto_deep_analysis: true, export: true, teams: true },
    limits: { own_cars_per_month: null, saved_searches: 60, photo_ai_per_month: 300, vehicle_checks_per_month: 40, favorites: null, deals: null, cost_profiles: null, seats: 5 } },
];
let planCode = "FREE";
let grantedUntil: string | null = null;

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
    return {
      plan,
      status: planCode === "FREE" ? "default" : "active",
      period_end: grantedUntil,
      billing_available: false,
    } satisfies Entitlements;
  }
  if (path.startsWith("/admin/users/lookup") || path === "/admin/users/plan") {
    const q = path === "/admin/users/plan" ? String(b.user) : decodeURIComponent(path.split("q=")[1] ?? "");
    const isMe = q.includes(String(user.public_id)) || q === user.email;
    if (!isMe) throw new (await import("./client")).ApiError({ type: "", title: "Не найдено", status: 404, code: "not_found", detail: "В предпросмотре есть только демо-пользователь ID 4829137", errors: [] });
    if (path === "/admin/users/plan") {
      planCode = String(b.plan);
      grantedUntil = b.days ? new Date(Date.now() + Number(b.days) * 86_400_000).toISOString() : null;
      if (planCode === "BUSINESS" && !orgs.length) orgs = [DEMO_ORG];
    }
    const plan = PLANS.find((p) => p.code === planCode)!;
    return { public_id: user.public_id, email: user.email, full_name: user.full_name, status: "active",
      plan_code: plan.code, plan_name: plan.name, plan_status: planCode === "FREE" ? "default" : "active", plan_until: grantedUntil };
  }
  if (path === "/__preview/plan") {
    planCode = String(b.code);
    grantedUntil = null;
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
  // ---- stage 2: catalog, search, listings, import, sources
  const market = await import("./preview-market");
  const locked = planCode === "FREE";
  if (path === "/catalog/makes") return market.MAKES;
  const mk = path.match(/^\/catalog\/makes\/([^/]+)\/models$/);
  if (mk) return market.MODELS_BY_MAKE[mk[1]] ?? [];
  if (path === "/catalog/regions") return market.REGION_LIST;
  if (path.startsWith("/catalog/cities")) {
    const q = decodeURIComponent(path.split("q=")[1]?.split("&")[0] ?? "").toLowerCase();
    return market.CITY_LIST.filter((c) => c.name.toLowerCase().startsWith(q));
  }
  if (path === "/search") return market.previewSearch(b as never, locked);
  if (path === "/listings/quota") {
    const limit = (PLANS.find((p) => p.code === planCode)!.limits.own_cars_per_month as number | null) ?? null;
    return { own_cars_left: limit === null ? null : Math.max(0, limit - market.ownCount()), own_cars_limit: limit };
  }
  if (path === "/listings" && method === "POST") {
    const limit = PLANS.find((p) => p.code === planCode)!.limits.own_cars_per_month as number | null;
    if (limit !== null && market.ownCount() >= limit) {
      throw new (await import("./client")).ApiError({ type: "", title: "Лимит", status: 402, code: "limit_reached", detail: `На тарифе можно разобрать ${limit} своих машин в месяц`, errors: [] });
    }
    return market.addOwnCar(b);
  }
  if (path === "/listings/import" && method === "POST") {
    return {
      id: crypto.randomUUID(), filename: String(b.filename ?? "file"), status: "done", total_rows: 0, created_count: 0,
      updated_count: 0, failed_count: 0, skipped_quota: 0, created_at: now, finished_at: now,
      errors: [{ row: 0, message: "В предпросмотре файлы не обрабатываются — сервер не подключён" }],
    };
  }
  const lst = path.match(/^\/listings\/([^/]+)$/);
  if (lst && method === "GET") {
    const found = market.previewListing(lst[1], locked);
    if (!found) throw new (await import("./client")).ApiError({ type: "", title: "Не найдено", status: 404, code: "not_found", detail: "Объявление не найдено", errors: [] });
    return found;
  }
  if (path === "/admin/sources") {
    const job = { id: "j1", status: "succeeded", triggered_by: "schedule", started_at: now, finished_at: now, duration_ms: 5900,
      received_count: 400, created_count: 0, updated_count: 3, unchanged_count: 397, dropped_count: 0, error_count: 0, errors: [] };
    const base = { is_platform: true, last_error: null, sync_interval_sec: null, jobs: [], last_sync_at: null, last_success_at: null };
    return [
      { ...base, key: "demo", name: "Демо-данные (ненастоящие объявления)", source_type: "demo", status: "active", is_demo: true, sync_interval_sec: 86400, last_sync_at: now, last_success_at: now, jobs: [job] },
      { ...base, key: "torgi_gov", name: "ГИС Торги (torgi.gov.ru)", source_type: "gov_registry", status: "not_configured", is_demo: false, sync_interval_sec: 10800 },
      { ...base, key: "import", name: "Импорт CSV / Excel", source_type: "import", status: "active", is_demo: false, is_platform: false },
      { ...base, key: "manual", name: "Добавлено вручную", source_type: "manual", status: "active", is_demo: false, is_platform: false },
    ];
  }
  if (path.startsWith("/admin/sources/")) return { status: "succeeded" };
  if (path === "/users/me/export") return { note: "Предпросмотр дизайна: настоящих данных нет", user };
  return undefined; // other mutations: accepted silently in preview
}
