"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Tile } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { useMe } from "@/hooks/use-me";
import { ApiError, apiGet, apiPost } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type AdminUser = components["schemas"]["AdminUserOut"];
type AdminSource = components["schemas"]["AdminSourceOut"];

const STATUS: Record<string, { label: string; variant: "success" | "warning" | "destructive" | "secondary" }> = {
  active: { label: "работает", variant: "success" },
  paused: { label: "на паузе", variant: "secondary" },
  error: { label: "ошибка", variant: "destructive" },
  not_configured: { label: "не подключён", variant: "warning" },
};

function SourcesCard() {
  const qc = useQueryClient();
  const { data: sources } = useQuery({ queryKey: ["admin-sources"], queryFn: () => apiGet<AdminSource[]>("/admin/sources") });
  const sync = useMutation({
    mutationFn: (key: string) => apiPost<{ status: string }>(`/admin/sources/${key}/sync`),
    onSuccess: (r) => {
      toast.success(r.status === "queued" ? "Синхронизация поставлена в очередь" : `Синхронизация: ${r.status}`);
      qc.invalidateQueries({ queryKey: ["admin-sources"] });
    },
    onError: (e) => toast.error(err(e)),
  });
  return (
    <Card className="lg:col-span-2">
      <CardHeader>
        <CardTitle>Источники объявлений</CardTitle>
        <CardDescription>Статус подключения, последняя синхронизация и ошибки. Сбой одного источника не влияет на остальные.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {sources?.map((s) => {
          const job = s.jobs[0];
          const st = STATUS[s.status] ?? STATUS.paused;
          return (
            <div key={s.key} className="glass-subtle space-y-2 rounded-2xl p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <b>{s.name}</b>
                  <Badge variant={st.variant}>{st.label}</Badge>
                  {!s.is_platform && <Badge variant="secondary">личные данные пользователей</Badge>}
                </div>
                {s.is_platform && (
                  <Button size="sm" variant="outline" onClick={() => sync.mutate(s.key)} loading={sync.isPending && sync.variables === s.key}>
                    Запустить синхронизацию
                  </Button>
                )}
              </div>
              <p className="text-xs text-muted-foreground">
                Последняя синхронизация: {s.last_sync_at ? new Date(s.last_sync_at).toLocaleString("ru-RU") : "не было"}
                {s.sync_interval_sec ? ` · по расписанию каждые ${Math.round(s.sync_interval_sec / 3600)} ч` : ""}
              </p>
              {job && (
                <p className="text-xs">
                  Получено {job.received_count} · новых {job.created_count} · обновлено {job.updated_count} · без изменений{" "}
                  {job.unchanged_count} · снято {job.dropped_count}
                  {job.error_count ? ` · ошибок ${job.error_count}` : ""}
                  {job.duration_ms !== null && job.duration_ms !== undefined ? ` · ${(job.duration_ms / 1000).toFixed(1)} с` : ""}
                </p>
              )}
              {s.status === "not_configured" && s.key === "torgi_gov" && (
                <p className="text-xs text-muted-foreground">
                  ГИС Торги недоступны из облака разработки. Включается после проверки с сервера в России (SOURCE_TORGI_ENABLED=true).
                </p>
              )}
              {(s.last_error || job?.errors.length) && (
                <p className="text-xs text-destructive">{s.last_error ?? String(job?.errors[0]?.error ?? job?.errors[0]?.message ?? "")}</p>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
const err = (e: unknown) => (e instanceof ApiError ? e.message : "Ошибка");

const DURATIONS = [
  ["7", "7 дней"],
  ["30", "30 дней"],
  ["90", "3 месяца"],
  ["365", "1 год"],
  ["", "Бессрочно"],
] as const;

export default function AdminPage() {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<AdminUser | null>(null);
  const [plan, setPlan] = useState("PRO");
  const [days, setDays] = useState("30");

  const lookup = useMutation({
    mutationFn: (q: string) => apiGet<AdminUser>(`/admin/users/lookup?q=${encodeURIComponent(q)}`),
    onSuccess: setFound,
    onError: (e) => {
      setFound(null);
      toast.error(err(e));
    },
  });
  const grant = useMutation({
    mutationFn: () => apiPost<AdminUser>("/admin/users/plan", { user: String(found?.public_id), plan, days: days ? Number(days) : null }),
    onSuccess: (u) => {
      setFound(u);
      qc.invalidateQueries();
      toast.success(`Тариф «${u.plan_name}» выдан`);
    },
    onError: (e) => toast.error(err(e)),
  });

  if (me && me.role !== "admin") {
    return <Alert variant="error">Раздел доступен только администратору.</Alert>;
  }

  return (
    <>
      <PageHeader title="Админка" description="Выдача тарифов вручную и состояние источников объявлений. Все действия записываются в журнал." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Найти пользователя</CardTitle>
            <CardDescription>По ID из его настроек (например 4829137) или по email</CardDescription>
          </CardHeader>
          <CardContent>
            <form
              className="flex flex-col gap-3 sm:flex-row sm:items-end"
              onSubmit={(e) => {
                e.preventDefault();
                if (query.trim()) lookup.mutate(query.trim());
              }}
            >
              <div className="flex-1">
                <Field label="ID или email" htmlFor="q">
                  <Input id="q" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="4829137" />
                </Field>
              </div>
              <Button type="submit" loading={lookup.isPending}>
                Найти
              </Button>
            </form>
          </CardContent>
        </Card>

        {found && (
          <Card>
            <CardHeader>
              <CardTitle>{found.full_name || `Пользователь ${found.public_id}`}</CardTitle>
              <CardDescription>
                ID {found.public_id} · {found.email}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Tile className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm text-muted-foreground">Сейчас</span>
                <span className="flex items-center gap-2">
                  <b>{found.plan_name}</b>
                  <Badge variant={found.plan_code === "FREE" ? "secondary" : "success"}>
                    {found.plan_until ? `до ${new Date(found.plan_until).toLocaleDateString("ru-RU")}` : found.plan_code === "FREE" ? "бесплатный" : "бессрочно"}
                  </Badge>
                </span>
              </Tile>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Тариф" htmlFor="plan">
                  <Select id="plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
                    <option value="START">Старт</option>
                    <option value="PRO">Про</option>
                    <option value="BUSINESS">Бизнес</option>
                    <option value="FREE">Бесплатный (снять тариф)</option>
                  </Select>
                </Field>
                <Field label="Срок" htmlFor="days">
                  <Select id="days" value={days} onChange={(e) => setDays(e.target.value)}>
                    {DURATIONS.map(([v, l]) => (
                      <option key={l} value={v}>
                        {l}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
              <Button className="w-full" onClick={() => grant.mutate()} loading={grant.isPending}>
                Выдать тариф
              </Button>
            </CardContent>
          </Card>
        )}
        <SourcesCard />
      </div>
    </>
  );
}
