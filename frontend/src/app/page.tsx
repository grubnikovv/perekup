import Link from "next/link";
import { BarChart3, Bell, Calculator, ShieldAlert } from "lucide-react";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Disclaimer } from "@/components/disclaimer";

const features = [
  { icon: Calculator, title: "Чистая прибыль", text: "Расходы на ремонт, перегон, оформление и подготовку — сразу в расчёте." },
  { icon: BarChart3, title: "Оценка рынка", text: "Сравнение с аналогами и честный уровень уверенности оценки." },
  { icon: ShieldAlert, title: "Стоп-факторы", text: "Риски, которые не дают «дешёвой» машине выглядеть выгодной." },
  { icon: Bell, title: "Быстрые уведомления", text: "Новые выгодные варианты и снижения цены — в Telegram." },
];

export default function Home() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex items-center justify-between px-4 py-4 sm:px-8">
        <Logo />
        <div className="flex items-center gap-1">
          <ThemeToggle />
          <Button variant="ghost" asChild>
            <Link href="/login">Войти</Link>
          </Button>
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-12 px-4 py-10 sm:px-8 sm:py-20">
        <section className="max-w-2xl space-y-5">
          <h1 className="text-3xl font-bold leading-tight tracking-tight sm:text-5xl">
            Какие машины выгодно купить прямо сейчас — и сколько на них заработать
          </h1>
          <p className="text-lg text-muted-foreground">
            PEREKUP.RF собирает объявления из легальных источников, оценивает рынок, считает чистую прибыль и
            показывает риски. Платформа в разработке.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button size="lg" asChild>
              <Link href="/register">Создать аккаунт</Link>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link href="/login">У меня есть аккаунт</Link>
            </Button>
          </div>
        </section>
        <section className="grid gap-4 sm:grid-cols-2">
          {features.map(({ icon: Icon, title, text }) => (
            <div key={title} className="rounded-xl border bg-card p-5">
              <Icon className="mb-3 size-5 text-primary" aria-hidden />
              <h2 className="font-semibold">{title}</h2>
              <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            </div>
          ))}
        </section>
      </main>
      <footer className="border-t px-4 py-6 sm:px-8">
        <div className="mx-auto flex max-w-5xl flex-col gap-3">
          <Disclaimer />
          <nav className="flex gap-4 text-xs text-muted-foreground">
            <Link href="/legal/terms" className="hover:underline">Пользовательское соглашение</Link>
            <Link href="/legal/privacy" className="hover:underline">Политика обработки персональных данных</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
