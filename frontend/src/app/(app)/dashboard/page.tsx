"use client";

import Link from "next/link";
import { CheckCircle2, Circle } from "lucide-react";
import { Disclaimer } from "@/components/disclaimer";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useMe } from "@/hooks/use-me";

const ROADMAP = [
  { stage: 1, title: "Фундамент: аккаунт, вход, команда, темы", done: true },
  { stage: 2, title: "Справочник авто, импорт объявлений, поиск, ГИС Торги, демо-режим", done: false },
  { stage: 3, title: "Оценка рынка, расходы, 3 сценария прибыли, макс. цена покупки", done: false },
  { stage: 4, title: "Индекс привлекательности и стоп-факторы", done: false },
  { stage: 5, title: "ИИ-анализ фотографий", done: false },
  { stage: 6, title: "Мониторинг и Telegram-бот", done: false },
  { stage: 7, title: "Проверки истории и торги", done: false },
  { stage: 8, title: "Избранное, заметки и учёт сделок", done: false },
  { stage: 9, title: "Тарифы, оплата и админка", done: false },
];

export default function DashboardPage() {
  const { data: me } = useMe();
  return (
    <>
      <PageHeader
        title={`Здравствуйте${me?.full_name ? `, ${me.full_name}` : ""}!`}
        description="Здесь появятся новые выгодные предложения, снижения цен и сводка по вашим сделкам."
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Пока нет данных</CardTitle>
            <CardDescription>
              Источники объявлений подключаются на этапе 2. До этого показатели главной панели будут пустыми —
              мы не подставляем выдуманные цифры.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {["Новых предложений", "Индекс выше 80", "Снижений цены", "Открытых сделок"].map((label) => (
              <div key={label} className="rounded-lg border p-3">
                <div className="text-2xl font-bold tabular-nums text-muted-foreground">—</div>
                <div className="text-xs text-muted-foreground">{label}</div>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Что уже можно сделать</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Link href="/settings" className="block text-primary hover:underline">Настроить профиль и тему →</Link>
            <Link href="/team" className="block text-primary hover:underline">Создать команду и пригласить коллег →</Link>
          </CardContent>
        </Card>
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>План разработки</CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {ROADMAP.map((s) => (
                <li key={s.stage} className="flex items-start gap-2 text-sm">
                  {s.done ? (
                    <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="готово" />
                  ) : (
                    <Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-label="в планах" />
                  )}
                  <span>
                    <b>Этап {s.stage}.</b> {s.title}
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
