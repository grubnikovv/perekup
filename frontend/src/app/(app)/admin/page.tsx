"use client";

import { useMutation } from "@tanstack/react-query";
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
const err = (e: unknown) => (e instanceof ApiError ? e.message : "Ошибка");

const DURATIONS = [
  ["7", "7 дней"],
  ["30", "30 дней"],
  ["90", "3 месяца"],
  ["365", "1 год"],
  ["", "Бессрочно"],
] as const;

export default function AdminPage() {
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
      toast.success(`Тариф «${u.plan_name}» выдан`);
    },
    onError: (e) => toast.error(err(e)),
  });

  if (me && me.role !== "admin") {
    return <Alert variant="error">Раздел доступен только администратору.</Alert>;
  }

  return (
    <>
      <PageHeader title="Админка" description="Выдача тарифов вручную — например, родственникам, партнёрам или для теста. Все действия записываются в журнал." />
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
      </div>
    </>
  );
}
