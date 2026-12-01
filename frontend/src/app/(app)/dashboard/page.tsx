"use client";

import Link from "next/link";
import { BellRing, Check, ChevronRight, Handshake, Sparkles, TrendingDown, UserCog, Users } from "lucide-react";
import { Disclaimer } from "@/components/disclaimer";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Tile } from "@/components/ui/card";
import { DEMO_TEASERS, DealTeaserCard } from "@/components/deal-teaser-card";
import { Button } from "@/components/ui/button";
import { hasFeature, useEntitlements } from "@/hooks/use-entitlements";
import { useMe } from "@/hooks/use-me";
import { IS_PREVIEW } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const ROADMAP = [
  { stage: 1, title: "Аккаунт, вход, команда, темы", done: true },
  { stage: 2, title: "Справочник авто, импорт, поиск, ГИС Торги, демо-режим" },
  { stage: 3, title: "Оценка рынка, расходы, 3 сценария, макс. цена покупки" },
  { stage: 4, title: "Индекс привлекательности и стоп-факторы" },
  { stage: 5, title: "ИИ-анализ фотографий" },
  { stage: 6, title: "Мониторинг и Telegram-бот" },
  { stage: 7, title: "Проверки истории и торги" },
  { stage: 8, title: "Избранное, заметки и учёт сделок" },
  { stage: 9, title: "Тарифы, оплата и админка" },
];

const KPIS = [
  { label: "Новых предложений", icon: Sparkles },
  { label: "Индекс выше 80", icon: BellRing },
  { label: "Снижений цены", icon: TrendingDown },
  { label: "Открытых сделок", icon: Handshake },
];

const ACTIONS = [
  { href: "/settings", title: "Профиль и тема", text: "Имя, оформление, тихие часы", icon: UserCog },
  { href: "/team", title: "Команда", text: "Пригласите коллег по email", icon: Users },
];

export default function DashboardPage() {
  const { data: me } = useMe();
  const { data: ent } = useEntitlements();
  const locked = !!ent && !hasFeature(ent, "platform_deals");
  const done = ROADMAP.filter((s) => s.done).length;
  return (
    <>
      <PageHeader
        title={`Здравствуйте${me?.full_name ? `, ${me.full_name}` : ""}!`}
        description="Здесь появятся новые выгодные предложения, снижения цен и сводка по вашим сделкам."
      />

      {IS_PREVIEW && locked && (
        <section className="mb-6" aria-labelledby="finds">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 id="finds" className="text-xl font-semibold tracking-tight">Выгодные находки</h2>
              <p className="text-sm text-muted-foreground">
                Так будут выглядеть найденные машины на бесплатном тарифе. Сейчас — демо-образцы.
              </p>
            </div>
            <Button variant="outline" size="sm" asChild>
              <Link href="/plans">Смотреть тарифы</Link>
            </Button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {DEMO_TEASERS.map((d) => (
              <DealTeaserCard
                key={d.id}
                deal={d}
                cta={
                  <Button className="w-full" asChild>
                    <Link href="/plans">Открыть на тарифе «Старт»</Link>
                  </Button>
                }
              />
            ))}
          </div>
        </section>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Пока нет данных</CardTitle>
            <CardDescription>
              Источники объявлений подключаются на этапе 2. До этого показатели пустые — мы не подставляем
              выдуманные цифры.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {KPIS.map(({ label, icon: Icon }) => (
              <Tile key={label} className="flex flex-col gap-3">
                <Icon className="size-5 text-primary" aria-hidden />
                <div>
                  <div className="text-3xl font-bold tabular-nums text-muted-foreground/60">—</div>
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
