"use client";

import { Check, Minus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { usePlans, useEntitlements } from "@/hooks/use-entitlements";
import type { Plan } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type Row = { label: string; value: (p: Plan) => string | boolean };

const num = (v: unknown, unit = "") => (v === null || v === undefined ? "без ограничений" : `${v}${unit}`);

const ROWS: Row[] = [
  { label: "Полная аналитика по каждой машине", value: (p) => !!p.features.full_analytics },
  { label: "Оценка рынка, прибыль, индекс и риски", value: (p) => !!p.features.full_analytics },
  { label: "История цен", value: (p) => !!p.features.price_history },
  { label: "Калькулятор торгов", value: (p) => !!p.features.auctions_calculator },
  { label: "Сохранённые поиски", value: (p) => num(p.limits.saved_searches) },
  {
    label: "Уведомления о новых вариантах",
    value: (p) => (p.limits.alert_delay_min ? `через ${p.limits.alert_delay_min} мин` : "мгновенно"),
  },
  { label: "ИИ-анализ фото в месяц", value: (p) => num(p.limits.photo_ai_per_month) },
  {
    label: "Проверки истории в месяц",
    value: (p) => (p.limits.vehicle_checks_per_month ? num(p.limits.vehicle_checks_per_month) : "разово, отдельно"),
  },
  { label: "Избранное", value: (p) => num(p.limits.favorites) },
  { label: "Учёт сделок", value: (p) => num(p.limits.deals) },
  { label: "Автоанализ лучших вариантов", value: (p) => !!p.features.auto_deep_analysis },
  { label: "Выгрузка в Excel", value: (p) => !!p.features.export },
  { label: "Команда, роли, общие списки", value: (p) => (p.features.teams ? `до ${p.limits.seats} человек` : false) },
];

function Cell({ v }: { v: string | boolean }) {
  if (v === true) return <Check className="size-4 shrink-0 text-success" aria-label="есть" />;
  if (v === false) return <Minus className="size-4 shrink-0 text-muted-foreground/50" aria-label="нет" />;
  return <span className="text-right font-medium">{v}</span>;
}

export function PlansGrid({ highlight }: { highlight?: string }) {
  const { data: plans } = usePlans();
  const { data: ent } = useEntitlements();
  const current = ent?.plan.code;
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {plans?.map((p) => {
        const isCurrent = p.code === current;
        const isHighlight = p.code === highlight;
        return (
          <div
            key={p.code}
            className={cn(
              "glass flex flex-col rounded-3xl p-5",
              (isHighlight || isCurrent) && "ring-2 ring-primary/50",
            )}
          >
            <div className="mb-1 flex items-center justify-between gap-2">
              <h3 className="text-lg font-semibold tracking-tight">{p.name}</h3>
              {isCurrent ? <Badge variant="success">ваш тариф</Badge> : isHighlight ? <Badge>нужен этот</Badge> : null}
            </div>
            <div className="mb-2 text-2xl font-bold tabular-nums">
              {p.code === "FREE" ? "0 ₽" : p.price_month ? `${Number(p.price_month).toLocaleString("ru-RU")} ₽` : "цена скоро"}
              {p.code !== "FREE" && p.price_month && <span className="text-sm font-normal text-muted-foreground"> / мес</span>}
            </div>
            <p className="mb-4 min-h-10 text-sm text-muted-foreground">{p.description}</p>
            <ul className="mb-5 flex-1 space-y-2 text-sm">
              {ROWS.map((r) => (
                <li key={r.label} className="flex items-center justify-between gap-3">
                  <span className="text-muted-foreground">{r.label}</span>
                  <Cell v={r.value(p)} />
                </li>
              ))}
            </ul>
            {isCurrent ? (
              <Button variant="outline" disabled>
                Подключён
              </Button>
            ) : p.code === "FREE" ? null : (
              <Button variant={isHighlight ? "default" : "outline"} disabled title="Онлайн-оплата появится на этапе 9">
                Оплата появится позже
              </Button>
            )}
          </div>
        );
      })}
    </div>
  );
}
