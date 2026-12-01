"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import Link from "next/link";
import { Copy } from "lucide-react";
import { useEntitlements } from "@/hooks/use-entitlements";
import { useMe, useSetMe } from "@/hooks/use-me";
import { ApiError, apiDelete, apiGet, apiPatch, apiPost, type Session, type User } from "@/lib/api/client";

const TIMEZONES = [
  ["Europe/Kaliningrad", "Калининград (UTC+2)"],
  ["Europe/Moscow", "Москва (UTC+3)"],
  ["Europe/Samara", "Самара (UTC+4)"],
  ["Asia/Yekaterinburg", "Екатеринбург (UTC+5)"],
  ["Asia/Omsk", "Омск (UTC+6)"],
  ["Asia/Novosibirsk", "Новосибирск (UTC+7)"],
  ["Asia/Krasnoyarsk", "Красноярск (UTC+7)"],
  ["Asia/Irkutsk", "Иркутск (UTC+8)"],
  ["Asia/Yakutsk", "Якутск (UTC+9)"],
  ["Asia/Vladivostok", "Владивосток (UTC+10)"],
  ["Asia/Magadan", "Магадан (UTC+11)"],
  ["Asia/Kamchatka", "Камчатка (UTC+12)"],
] as const;

const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "Что-то пошло не так");

function ProfileCard({ me }: { me: User }) {
  const setMe = useSetMe();
  const [name, setName] = useState(me.full_name ?? "");
  const save = useMutation({
    mutationFn: () => apiPatch<User>("/users/me", { full_name: name.trim() || null }),
    onSuccess: (u) => {
      setMe(u);
      toast.success("Профиль сохранён");
    },
    onError: (e) => toast.error(errorText(e)),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Профиль</CardTitle>
        <CardDescription>
          {me.email}{" "}
          {me.email_verified_at && <Badge variant="success" className="ml-1">подтверждён</Badge>}
        </CardDescription>
        <button
          type="button"
          className="glass-subtle mt-2 inline-flex w-fit items-center gap-2 rounded-full px-3 py-1.5 text-sm"
          title="Скопировать ID"
          onClick={() => navigator.clipboard?.writeText(String(me.public_id)).then(() => toast.success("ID скопирован"))}
        >
          <span className="text-muted-foreground">Ваш ID</span>
          <span className="font-semibold tabular-nums">{me.public_id}</span>
          <Copy className="size-3.5 text-muted-foreground" aria-hidden />
        </button>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="flex-1">
            <Field label="Имя или никнейм" htmlFor="full_name" hint="Видно коллегам по команде. Можно поменять в любой момент.">
              <Input id="full_name" value={name} maxLength={200} onChange={(e) => setName(e.target.value)} />
            </Field>
          </div>
          <Button type="submit" loading={save.isPending}>
            Сохранить
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function PreferencesCard({ me }: { me: User }) {
  const setMe = useSetMe();
  const { setTheme } = useTheme();
  const s = me.settings;
  const update = useMutation({
    mutationFn: (patch: Record<string, unknown>) => apiPatch<User>("/users/me/settings", patch),
    onSuccess: (u) => {
      setMe(u);
      toast.success("Настройки сохранены");
    },
    onError: (e) => toast.error(errorText(e)),
  });
  const qh = s.quiet_hours ?? { enabled: false, start: "23:00", end: "08:00" };
  return (
    <Card>
      <CardHeader>
        <CardTitle>Оформление и уведомления</CardTitle>
        <CardDescription>Тихие часы начнут работать вместе с уведомлениями (этап 6)</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4 sm:grid-cols-2">
        <Field label="Тема" htmlFor="theme">
          <Select
            id="theme"
            value={s.theme ?? "system"}
            onChange={(e) => {
              setTheme(e.target.value);
              update.mutate({ theme: e.target.value });
            }}
          >
            <option value="system">Как в системе</option>
            <option value="light">Светлая</option>
            <option value="dark">Тёмная</option>
          </Select>
        </Field>
        <Field label="Часовой пояс" htmlFor="tz">
          <Select id="tz" value={s.timezone ?? "Europe/Moscow"} onChange={(e) => update.mutate({ timezone: e.target.value })}>
            {TIMEZONES.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </Select>
        </Field>
        <div className="space-y-2 sm:col-span-2">
          <label className="flex items-center gap-2 text-sm font-medium">
            <input
              type="checkbox"
              className="size-[18px] rounded"
              checked={qh.enabled}
              onChange={(e) => update.mutate({ quiet_hours: { ...qh, enabled: e.target.checked } })}
            />
            Тихие часы — не присылать уведомления ночью
          </label>
          {qh.enabled && (
            <div className="flex items-center gap-2 text-sm">
              с
              <Input
                type="time"
                className="w-32"
                defaultValue={qh.start}
                aria-label="Начало тихих часов"
                onBlur={(e) => e.target.value !== qh.start && update.mutate({ quiet_hours: { ...qh, start: e.target.value } })}
              />
              до
              <Input
                type="time"
                className="w-32"
                defaultValue={qh.end}
                aria-label="Конец тихих часов"
                onBlur={(e) => e.target.value !== qh.end && update.mutate({ quiet_hours: { ...qh, end: e.target.value } })}
              />
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

function PasswordCard() {
  const [error, setError] = useState<ApiError | null>(null);
  const change = useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) => apiPost("/users/me/password", body),
    onSuccess: () => toast.success("Пароль изменён"),
    onError: (e) => setError(e instanceof ApiError ? e : null),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Пароль</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            const f = new FormData(e.currentTarget);
            const form = e.currentTarget;
            change.mutate(
              { current_password: String(f.get("current")), new_password: String(f.get("new")) },
              { onSuccess: () => form.reset() },
            );
          }}
        >
          {error && error.code !== "validation_error" && <Alert variant="error" className="sm:col-span-2">{error.message}</Alert>}
          <Field label="Текущий пароль" htmlFor="current">
            <Input id="current" name="current" type="password" autoComplete="current-password" required />
          </Field>
          <Field label="Новый пароль" htmlFor="new" error={error?.fieldError("new_password")}>
            <Input id="new" name="new" type="password" autoComplete="new-password" required />
          </Field>
          <div className="sm:col-span-2">
            <Button type="submit" variant="outline" loading={change.isPending}>
              Сменить пароль
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function SessionsCard() {
  const qc = useQueryClient();
  const { data: sessions } = useQuery({ queryKey: ["sessions"], queryFn: () => apiGet<Session[]>("/auth/sessions") });
  const revoke = useMutation({
    mutationFn: (id: string) => apiDelete(`/auth/sessions/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sessions"] }),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Активные сеансы</CardTitle>
        <CardDescription>Устройства, на которых выполнен вход</CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="space-y-2">
          {sessions?.map((s) => (
            <li key={s.id} className="glass-subtle flex items-center justify-between gap-3 rounded-2xl px-4 py-2.5 text-sm">
              <div className="min-w-0">
                <div className="truncate">{s.user_agent ?? "Неизвестное устройство"}</div>
                <div className="text-xs text-muted-foreground">
                  вход {new Date(s.created_at).toLocaleString("ru-RU")}
                </div>
              </div>
              {s.current ? (
                <Badge variant="success">это устройство</Badge>
              ) : (
                <Button size="sm" variant="ghost" onClick={() => revoke.mutate(s.id)}>
                  Завершить
                </Button>
              )}
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

function DataCard({ me }: { me: User }) {
  const router = useRouter();
  const setMe = useSetMe();
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function exportData() {
    const data = await apiPost("/users/me/export");
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "perekup-my-data.json" });
    a.click();
    URL.revokeObjectURL(url);
  }

  const ml = useMutation({
    mutationFn: (granted: boolean) => apiPost("/users/me/consents", { consent_type: "ml_training", granted }),
    onSuccess: async () => setMe(await apiGet<User>("/users/me")),
  });

  async function deleteAccount(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    try {
      await apiDelete("/users/me", { password: new FormData(e.currentTarget).get("password") });
      setMe(undefined);
      router.replace("/");
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Мои данные</CardTitle>
        <CardDescription>Управление персональными данными (152-ФЗ)</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            className="mt-0.5 size-[18px] shrink-0 rounded"
            checked={me.allow_ml_training}
            onChange={(e) => ml.mutate(e.target.checked)}
          />
          <span>
            Разрешить использовать обезличенные данные моих сделок для улучшения оценок рынка
            <span className="block text-xs text-muted-foreground">Можно отключить в любой момент</span>
          </span>
        </label>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={exportData}>
            Скачать мои данные
          </Button>
          {!confirming && (
            <Button variant="ghost" className="text-destructive" onClick={() => setConfirming(true)}>
              Удалить аккаунт
            </Button>
          )}
        </div>
        {confirming && (
          <form onSubmit={deleteAccount} className="space-y-3 rounded-2xl border border-destructive/40 p-4">
            <Alert variant="error" title="Удаление необратимо">
              Персональные данные будут удалены, вход в аккаунт станет невозможен.
            </Alert>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Field label="Введите пароль для подтверждения" htmlFor="del-password">
              <Input id="del-password" name="password" type="password" autoComplete="current-password" required />
            </Field>
            <div className="flex gap-2">
              <Button type="submit" variant="destructive">
                Удалить навсегда
              </Button>
              <Button type="button" variant="ghost" onClick={() => setConfirming(false)}>
                Отмена
              </Button>
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

function PlanCard() {
  const { data: ent } = useEntitlements();
  return (
    <Card>
      <CardHeader>
        <CardTitle>Тариф</CardTitle>
        <CardDescription>
          {ent?.status === "trial" && ent.period_end
            ? `Пробный период до ${new Date(ent.period_end).toLocaleDateString("ru-RU")}`
            : ent?.plan.description}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="text-2xl font-bold tracking-tight">{ent?.plan.name ?? "…"}</span>
          {ent && <Badge variant={ent.plan.code === "FREE" ? "secondary" : "success"}>{ent.plan.code === "FREE" ? "бесплатно" : ent.status === "trial" ? "пробный" : "активен"}</Badge>}
        </div>
        <Button variant="outline" asChild>
          <Link href="/plans">Сравнить тарифы</Link>
        </Button>
      </CardContent>
    </Card>
  );
}

export default function SettingsPage() {
  const { data: me } = useMe();
  if (!me) return null;
  return (
    <>
      <PageHeader title="Настройки" />
      <div className="grid gap-4 xl:grid-cols-2">
        <ProfileCard me={me} />
        <PlanCard />
        <PreferencesCard me={me} />
        <PasswordCard />
        <SessionsCard />
        <div className="xl:col-span-2">
          <DataCard me={me} />
        </div>
      </div>
    </>
  );
}
