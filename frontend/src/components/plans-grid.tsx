"use client";

import {
  Bell,
  BadgeCheck,
  Building2,
  Camera,
  Car,
  Check,
  ChevronDown,
  Crown,
  EyeOff,
  FileSearch,
  Minus,
  Rocket,
  Search,
  Sparkles,
  Users,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useEntitlements, usePlans } from "@/hooks/use-entitlements";
import type { Plan } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type Period = "month" | "year";
type Perk = { icon: LucideIcon; text: string; muted?: boolean };

const lim = (p: Plan, key: string) => p.limits[key] as number | null | undefined;
const qty = (v: number | null | undefined, unit: string) => (v === null || v === undefined ? `Без лимита: ${unit}` : `${v} ${unit}`);

/** Look and pitch per plan. Numbers come from the plan data, so they follow any change in the admin. */
const STYLE: Record<
  string,
  { icon: LucideIcon; tagline: string; accent: string; ring: string; perks: (p: Plan) => Perk[]; badge?: string }
> = {
  FREE: {
    icon: Sparkles,
    tagline: "Попробовать, как работает анализ",
    accent: "from-slate-400/30 to-slate-300/10",
    ring: "",
    perks: (p) => [
      { icon: Sparkles, text: "Лента выгодных находок и сколько на них заработать" },
      { icon: Car, text: `Полный разбор своих машин: ${lim(p, "own_cars_per_month")} в месяц` },
      { icon: BadgeCheck, text: `Учёт до ${lim(p, "deals")} сделок` },
      { icon: EyeOff, text: "Продавец и ссылка на объявление скрыты", muted: true },
    ],
  },
  START: {
    icon: Rocket,
    tagline: "Для тех, кто перепродаёт регулярно",
    accent: "from-sky-500/35 to-blue-500/10",
    ring: "",
    perks: (p) => [
      { icon: Car, text: "Переход к объявлению и продавцу — можно покупать" },
      { icon: Bell, text: "Мгновенные уведомления в Telegram" },
      { icon: Search, text: `${lim(p, "saved_searches")} сохранённых поисков с мониторингом` },
      { icon: Camera, text: `${lim(p, "photo_ai_per_month")} ИИ-анализов фото в месяц` },
      { icon: Zap, text: "История цен и калькулятор торгов" },
    ],
  },
  PRO: {
    icon: Crown,
    tagline: "Для профессиональных перекупщиков",
    accent: "from-violet-500/40 to-fuchsia-500/10",
    ring: "ring-2 ring-violet-500/60",
    badge: "Выбор профи",
    perks: (p) => [
      { icon: Check, text: "Всё, что есть в «Старте»" },
      { icon: Zap, text: "Автоанализ лучших вариантов: фото и риски — сразу" },
      { icon: FileSearch, text: `${lim(p, "vehicle_checks_per_month")} проверок истории в месяц` },
      { icon: Camera, text: `${lim(p, "photo_ai_per_month")} ИИ-анализов фото в месяц` },
      { icon: Search, text: `${lim(p, "saved_searches")} поисков и выгрузка в Excel` },
    ],
  },
  BUSINESS: {
    icon: Building2,
    tagline: "Для автосалонов, дилеров и команд",
    accent: "from-amber-400/40 to-orange-500/10",
    ring: "",
    perks: (p) => [
      { icon: Check, text: "Всё, что есть в «Про»" },
      { icon: Users, text: `Команда до ${lim(p, "seats")} человек с ролями` },
      { icon: BadgeCheck, text: "Общие избранное, заметки и учёт сделок" },
      { icon: FileSearch, text: `${lim(p, "vehicle_checks_per_month")} проверок истории в месяц` },
      { icon: Camera, text: qty(lim(p, "photo_ai_per_month"), "ИИ-анализов фото в месяц") },
    ],
  },
};

const rub = (v: number) => `${v.toLocaleString("ru-RU")} ₽`;

function PeriodSwitch({ period, onChange }: { period: Period; onChange: (p: Period) => void }) {
  return (
    <div role="radiogroup" aria-label="Период оплаты" className="glass-subtle inline-flex rounded-full p-1">
      {(
        [
          ["month", "Помесячно"],
          ["year", "За год"],
        ] as const
      ).map(([value, label]) => (
        <button
          key={value}
          type="button"
          role="radio"
          aria-checked={period === value}
          onClick={() => onChange(value)}
          className={cn(
            "flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition-all duration-300",
            period === value
              ? "bg-white text-foreground shadow-[0_2px_8px_-2px_oklch(0_0_0/0.2)] dark:bg-[oklch(0.36_0.03_265)]"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {label}
          {value === "year" && <span className="rounded-full bg-success/15 px-2 py-0.5 text-xs text-success">−20%</span>}
        </button>
      ))}
    </div>
  );
}

function PlanCard({ plan, period, current, highlight }: { plan: Plan; period: Period; current: boolean; highlight: boolean }) {
  const style = STYLE[plan.code] ?? STYLE.START;
  const Icon = style.icon;
  const month = Number(plan.price_month ?? 0);
  const yearly = Number(plan.price_month_yearly ?? month);
  const price = period === "year" ? yearly : month;
  const free = month === 0;
  return (
    <div
      className={cn(
        "glass relative flex flex-col overflow-hidden rounded-3xl transition-transform duration-300 hover:-translate-y-1",
        style.ring,
        highlight && "ring-2 ring-primary/60",
      )}
    >
      <div className={cn("absolute inset-x-0 top-0 h-32 bg-gradient-to-b", style.accent)} aria-hidden />
      <div className="relative flex flex-1 flex-col p-5">
        <div className="mb-4 flex items-start justify-between gap-2">
          <span className="glass-strong grid size-11 place-items-center rounded-2xl">
            <Icon className="size-5" aria-hidden />
          </span>
          <div className="flex flex-col items-end gap-1">
            {style.badge && <Badge className="bg-violet-500/15 text-violet-600 ring-violet-500/30 dark:text-violet-300">{style.badge}</Badge>}
            {current && <Badge variant="success">ваш тариф</Badge>}
            {highlight && !current && <Badge>нужен этот</Badge>}
          </div>
        </div>
        <h3 className="text-xl font-bold tracking-tight">{plan.name}</h3>
        <p className="mb-4 text-sm text-muted-foreground">{style.tagline}</p>

        <div className="mb-1 flex items-baseline gap-1">
          <span className="text-4xl font-bold tracking-tight tabular-nums">{free ? "0 ₽" : rub(price)}</span>
          {!free && <span className="text-sm text-muted-foreground">/ мес</span>}
        </div>
        <p className="mb-5 min-h-5 text-xs text-muted-foreground">
          {free
            ? "Навсегда бесплатно"
            : period === "year"
              ? `${rub(yearly * 12)} за год · экономия ${rub((month - yearly) * 12)}`
              : "Окупается с первой удачной сделки"}
        </p>

        <ul className="mb-6 flex-1 space-y-2.5 text-sm">
          {style.perks(plan).map(({ icon: PerkIcon, text, muted }) => (
            <li key={text} className={cn("flex items-start gap-2.5", muted && "text-muted-foreground")}>
              <PerkIcon className={cn("mt-0.5 size-4 shrink-0", muted ? "text-muted-foreground" : "text-primary")} aria-hidden />
              <span>{text}</span>
            </li>
          ))}
        </ul>

        {current ? (
          <Button variant="outline" disabled>
            Подключён
          </Button>
        ) : free ? (
          <Button variant="ghost" disabled>
            Доступен всем
          </Button>
        ) : (
          <Button variant={plan.code === "PRO" ? "default" : "outline"} disabled title="Онлайн-оплата появится позже">
            Подключить — скоро
          </Button>
        )}
      </div>
    </div>
  );
}

type Row = { label: string; value: (p: Plan) => string | boolean };
const num = (v: unknown) => (v === null || v === undefined ? "∞" : String(v));
const ROWS: Row[] = [
  { label: "Лента находок и сумма заработка", value: (p) => !!p.features.deals_teaser },
  { label: "Цены и фото находок", value: () => true },
  { label: "Продавец, город, ссылка на объявление", value: (p) => !!p.features.platform_deals },
  { label: "Разбор своих машин в месяц", value: (p) => num(p.limits.own_cars_per_month) },
  { label: "Мгновенные уведомления в Telegram", value: (p) => !!p.features.instant_alerts },
  { label: "Сохранённые поиски", value: (p) => (p.limits.saved_searches ? num(p.limits.saved_searches) : false) },
  { label: "ИИ-анализ фото в месяц", value: (p) => num(p.limits.photo_ai_per_month) },
  { label: "Проверки истории в месяц", value: (p) => (p.limits.vehicle_checks_per_month ? num(p.limits.vehicle_checks_per_month) : "разово") },
  { label: "История цен и калькулятор торгов", value: (p) => !!p.features.price_history },
  { label: "Избранное", value: (p) => (p.limits.favorites === 0 ? false : num(p.limits.favorites)) },
  { label: "Учёт сделок", value: (p) => num(p.limits.deals) },
  { label: "Автоанализ лучших вариантов", value: (p) => !!p.features.auto_deep_analysis },
  { label: "Выгрузка в Excel", value: (p) => !!p.features.export },
  { label: "Команда", value: (p) => (p.features.teams ? `до ${p.limits.seats}` : false) },
];

function Cell({ v }: { v: string | boolean }) {
  if (v === true) return <Check className="mx-auto size-4 text-success" aria-label="есть" />;
  if (v === false) return <Minus className="mx-auto size-4 text-muted-foreground/50" aria-label="нет" />;
  return <span className="font-medium">{v}</span>;
}

function CompareTable({ plans }: { plans: Plan[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="glass mt-6 rounded-3xl">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-center justify-between px-5 py-4 text-left font-semibold"
      >
        Сравнить все возможности
        <ChevronDown className={cn("size-5 transition-transform duration-300", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div className="overflow-x-auto px-2 pb-4 sm:px-5">
          <table className="w-full min-w-[560px] text-sm">
            <thead>
              <tr className="text-left text-muted-foreground">
                <th className="py-2 pr-3 font-medium">Возможность</th>
                {plans.map((p) => (
                  <th key={p.code} className="px-2 py-2 text-center font-semibold text-foreground">
                    {p.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ROWS.map((r) => (
                <tr key={r.label} className="border-t border-border">
                  <td className="py-2.5 pr-3 text-muted-foreground">{r.label}</td>
                  {plans.map((p) => (
                    <td key={p.code} className="px-2 py-2.5 text-center">
                      <Cell v={r.value(p)} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function PlansGrid({ highlight }: { highlight?: string }) {
  const { data: plans } = usePlans();
  const { data: ent } = useEntitlements();
  const [period, setPeriod] = useState<Period>("month");
  if (!plans) return null;
  return (
    <div>
      <div className="mb-5 flex justify-center">
        <PeriodSwitch period={period} onChange={setPeriod} />
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {plans.map((p) => (
          <PlanCard key={p.code} plan={p} period={period} current={p.code === ent?.plan.code} highlight={p.code === highlight} />
        ))}
      </div>
      <CompareTable plans={plans} />
    </div>
  );
}
