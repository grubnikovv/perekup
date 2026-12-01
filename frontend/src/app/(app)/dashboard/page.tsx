"use client";

import Link from "next/link";
import { BellRing, Car, Check, ChevronRight, Handshake, Search, Sparkles, TrendingDown, UserCog, Users } from "lucide-react";
import { Disclaimer } from "@/components/disclaimer";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Tile } from "@/components/ui/card";
import { useQuery } from "@tanstack/react-query";
import { DemoBanner } from "@/components/disclaimer";
import { ListingCard } from "@/components/listing-card";
import { Button } from "@/components/ui/button";
import { hasFeature, useEntitlements } from "@/hooks/use-entitlements";
import { useMe } from "@/hooks/use-me";
import { apiPost, type SearchOut } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const ROADMAP = [
  { stage: 1, title: "Аккаунт, вход, команда, темы", done: true },
  { stage: 2, title: "Справочник авто, импорт, поиск, ГИС Торги, демо-режим", done: true },
  { stage: 3, title: "Оценка рынка, расходы, 3 сценария, макс. цена покупки" },
  { stage: 4, title: "Индекс привлекательности и стоп-факторы" },
  { stage: 5, title: "ИИ-анализ фотографий" },
  { stage: 6, title: "Мониторинг и Telegram-бот" },
  { stage: 7, title: "Проверки истории и торги" },
  { stage: 8, title: "Избранное, заметки и учёт сделок" },
  { stage: 9, title: "Тарифы, оплата и админка" },
];

const ACTIONS = [
  { href: "/search", title: "Поиск авто", text: "Фильтры, радиус от города", icon: Search },
  { href: "/my-cars", title: "Мои машины", text: "Добавить или загрузить из Excel", icon: Car },
  { href: "/settings", title: "Профиль и тема", text: "Имя, оформление, тихие часы", icon: UserCog },
  { href: "/team", title: "Команда", text: "Пригласите коллег по email", icon: Users },
];

export default function DashboardPage() {
  const { data: me } = useMe();
  const { data: ent } = useEntitlements();
  const locked = !!ent && !hasFeature(ent, "platform_deals");
  const count = (filters: Record<string, unknown>) => () =>
    apiPost<SearchOut>("/search", { filters, sort: "published_desc", limit: 3 });
  const { data: fresh } = useQuery({ queryKey: ["dash", "fresh"], queryFn: count({}) });
  const market = fresh;
  const { data: day } = useQuery({ queryKey: ["dash", "day"], queryFn: count({ fresh_hours: 24 }) });
  const { data: mine } = useQuery({ queryKey: ["dash", "mine"], queryFn: count({ scope: "mine" }) });
  const done = ROADMAP.filter((s) => s.done).length;
  return (
    <>
      <PageHeader
        title={`Здравствуйте${me?.full_name ? `, ${me.full_name}` : ""}!`}
        description="Свежие объявления, ваши машины и сводка. Оценка рынка и прибыль — на следующем этапе."
      />

      {!!fresh?.items.length && (
        <section className="mb-6" aria-labelledby="finds">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 id="finds" className="text-xl font-semibold tracking-tight">Свежие находки</h2>
              <p className="text-sm text-muted-foreground">
                {locked
                  ? "Чтобы перейти к объявлению и связаться с продавцом, нужен тариф «Старт»."
                  : "Последние объявления из подключённых источников."}
              </p>
            </div>
            <Button variant="outline" size="sm" asChild>
              <Link href={locked ? "/plans" : "/search"}>{locked ? "Смотреть тарифы" : "Все объявления"}</Link>
            </Button>
          </div>
          {fresh.items.some((i) => i.is_demo) && <div className="mb-3"><DemoBanner /></div>}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {fresh.items.map((c) => <ListingCard key={c.id} card={c} />)}
          </div>
        </section>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Сводка</CardTitle>
            <CardDescription>Индекс привлекательности и снижения цен появятся на следующих этапах.</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: "Объявлений в базе", icon: Sparkles, value: market?.total },
              { label: "Новых за сутки", icon: BellRing, value: day?.total },
              { label: "Моих машин", icon: Handshake, value: mine?.total },
              { label: "Снижений цены", icon: TrendingDown, value: undefined },
            ].map(({ label, icon: Icon, value }) => (
              <Tile key={label} className="flex flex-col gap-3">
                <Icon className="size-5 text-primary" aria-hidden />
                <div>
                  <div className={cn("text-3xl font-bold tabular-nums", value === undefined && "text-muted-foreground/60")}>
                    {value === undefined ? "—" : value.toLocaleString("ru-RU")}
                  </div>
                  <div className="text-xs text-muted-foreground">{label}</div>
                </div>
              </Tile>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Что уже можно сделать</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {ACTIONS.map(({ href, title, text, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className="glass-subtle flex items-center gap-3 rounded-2xl p-3 transition-colors hover:bg-glass-hover"
              >
                <span className="grid size-10 place-items-center rounded-xl bg-primary/12 text-primary">
                  <Icon className="size-5" aria-hidden />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold">{title}</span>
                  <span className="block truncate text-xs text-muted-foreground">{text}</span>
                </span>
                <ChevronRight className="size-4 text-muted-foreground" aria-hidden />
              </Link>
            ))}
          </CardContent>
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader className="sm:flex-row sm:items-center sm:justify-between">
            <CardTitle>План разработки</CardTitle>
            <div className="flex items-center gap-3 text-sm text-muted-foreground">
              <div className="h-2 w-32 overflow-hidden rounded-full bg-muted" aria-hidden>
                <div className="h-full rounded-full bg-primary" style={{ width: `${(done / ROADMAP.length) * 100}%` }} />
              </div>
              {done} из {ROADMAP.length}
            </div>
          </CardHeader>
          <CardContent>
            <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {ROADMAP.map((s) => (
                <li
                  key={s.stage}
                  className={cn("flex items-start gap-3 rounded-2xl p-3 text-sm", s.done ? "glass-subtle" : "")}
                >
                  <span
                    className={cn(
                      "grid size-6 shrink-0 place-items-center rounded-full text-[11px] font-semibold",
                      s.done ? "bg-success text-white" : "bg-muted text-muted-foreground ring-1 ring-inset ring-border",
                    )}
                    aria-label={s.done ? "готово" : "в планах"}
                  >
                    {s.done ? <Check className="size-3.5" /> : s.stage}
                  </span>
                  <span className={cn("pt-0.5", !s.done && "text-muted-foreground")}>
                    <b className="text-foreground">Этап {s.stage}.</b> {s.title}
                  </span>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      </div>
      <div className="mt-8">
        <Disclaimer />
      </div>
    </>
  );
}
