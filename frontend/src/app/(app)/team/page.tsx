"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Crown, Lock, Trash2, Users } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { ENTITLEMENTS_KEY, hasFeature, useEntitlements } from "@/hooks/use-entitlements";
import { useMe } from "@/hooks/use-me";
import { Alert } from "@/components/ui/alert";
import {
  IS_PREVIEW,
  ApiError,
  apiDelete,
  apiGet,
  apiPatch,
  apiPost,
  type Invite,
  type Member,
  type Organization,
} from "@/lib/api/client";

const ROLE_LABEL: Record<string, string> = {
  owner: "Владелец",
  admin: "Администратор",
  member: "Участник",
  viewer: "Наблюдатель",
};
const RANK: Record<string, number> = { owner: 4, admin: 3, member: 2, viewer: 1 };
const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "Что-то пошло не так");

function CreateOrganization() {
  const qc = useQueryClient();
  const create = useMutation({
    mutationFn: (name: string) => apiPost<Organization>("/organizations", { name }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["orgs"] });
      toast.success("Команда создана");
    },
    onError: (e) => toast.error(e instanceof ApiError && e.code === "validation_error" ? "Название — от 2 до 200 символов" : errorText(e)),
  });
  return (
    <form
      className="flex flex-col gap-3 sm:flex-row sm:items-end"
      onSubmit={(e) => {
        e.preventDefault();
        const form = e.currentTarget;
        create.mutate(String(new FormData(form).get("name")), { onSuccess: () => form.reset() });
      }}
    >
      <div className="flex-1">
        <Field label="Название новой команды" htmlFor="org-name">
          <Input id="org-name" name="name" placeholder="Например, «Автоподбор Север»" required minLength={2} maxLength={200} />
        </Field>
      </div>
      <Button type="submit" loading={create.isPending}>
        Создать команду
      </Button>
    </form>
  );
}

function OrganizationCard({ org }: { org: Organization }) {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const canManage = RANK[org.my_role] >= RANK.admin;
  const isOwner = org.my_role === "owner";
  const membersKey = ["orgs", org.id, "members"];
  const invitesKey = ["orgs", org.id, "invites"];
  const { data: members } = useQuery({ queryKey: membersKey, queryFn: () => apiGet<Member[]>(`/organizations/${org.id}/members`) });
  const { data: invites } = useQuery({
    queryKey: invitesKey,
    queryFn: () => apiGet<Invite[]>(`/organizations/${org.id}/invites`),
    enabled: canManage,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["orgs"] });
  const onError = (e: unknown) => toast.error(errorText(e));

  const invite = useMutation({
    mutationFn: (body: { email: string; role: string }) => apiPost<Invite>(`/organizations/${org.id}/invites`, body),
    onSuccess: () => {
      refresh();
      toast.success("Приглашение отправлено на почту");
    },
    onError: (e) => toast.error(e instanceof ApiError && e.code === "validation_error" ? "Введите корректный email" : errorText(e)),
  });
  const setRole = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      apiPatch(`/organizations/${org.id}/members/${userId}`, { role }),
    onSuccess: refresh,
    onError,
  });
  const remove = useMutation({
    mutationFn: (userId: string) => apiDelete(`/organizations/${org.id}/members/${userId}`),
    onSuccess: refresh,
    onError,
  });
  const transfer = useMutation({
    mutationFn: (userId: string) => apiPost(`/organizations/${org.id}/transfer-ownership`, { user_id: userId }),
    onSuccess: () => {
      refresh();
      toast.success("Права владельца переданы");
    },
    onError,
  });
  const revokeInvite = useMutation({
    mutationFn: (id: string) => apiDelete(`/organizations/${org.id}/invites/${id}`),
    onSuccess: refresh,
    onError,
  });
  const deleteOrg = useMutation({
    mutationFn: () => apiDelete(`/organizations/${org.id}`),
    onSuccess: refresh,
    onError,
  });

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div className="space-y-1">
          <CardTitle>{org.name}</CardTitle>
          <CardDescription>
            Ваша роль: {ROLE_LABEL[org.my_role]} · {org.seats_used} из {org.seats_limit} мест
          </CardDescription>
        </div>
        {isOwner ? (
          <Button
            variant="ghost"
            size="sm"
            className="text-destructive"
            onClick={() => confirm(`Удалить команду «${org.name}»?`) && deleteOrg.mutate()}
          >
            Удалить
          </Button>
        ) : (
          <Button variant="ghost" size="sm" onClick={() => me && confirm("Покинуть команду?") && remove.mutate(me.id)}>
            Покинуть
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-6">
        <ul className="space-y-2" aria-label="Участники">
          {members?.map((m) => {
            const editable = canManage && m.user_id !== me?.id && m.role !== "owner" && (isOwner || RANK[m.role] < RANK.admin);
            return (
              <li key={m.user_id} className="glass-subtle flex flex-col gap-3 rounded-2xl px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary/12 text-sm font-semibold text-primary" aria-hidden>
                    {(m.full_name || m.email).charAt(0).toUpperCase()}
                  </span>
                  <div className="min-w-0">
                    <div className="truncate text-sm font-medium">{m.full_name || m.email}</div>
                    {m.full_name && <div className="truncate text-xs text-muted-foreground">{m.email}</div>}
                  </div>
                  {!editable && (
                    <Badge variant={m.role === "owner" ? "default" : "secondary"} className="ml-auto shrink-0 sm:hidden">
                      {ROLE_LABEL[m.role]}
                    </Badge>
                  )}
                </div>
                <div className="flex min-w-0 items-center gap-1.5">
                  {editable ? (
                    <Select
                      className="h-9 min-w-0 flex-1 rounded-full sm:w-44 sm:flex-none"
                      value={m.role}
                      aria-label={`Роль ${m.email}`}
                      onChange={(e) => setRole.mutate({ userId: m.user_id, role: e.target.value })}
                    >
                      {isOwner && <option value="admin">Администратор</option>}
                      <option value="member">Участник</option>
                      <option value="viewer">Наблюдатель</option>
                    </Select>
                  ) : (
                    <Badge variant={m.role === "owner" ? "default" : "secondary"} className="hidden sm:inline-flex">
                      {ROLE_LABEL[m.role]}
                    </Badge>
                  )}
                  {isOwner && m.user_id !== me?.id && (
                    <Button
                      size="sm"
                      variant="ghost"
                      className="shrink-0 px-3"
                      title="Сделать владельцем"
                      aria-label={`Сделать владельцем ${m.email}`}
                      onClick={() => confirm(`Передать права владельца ${m.email}? Вы станете администратором.`) && transfer.mutate(m.user_id)}
                    >
                      <Crown />
                      <span className="hidden lg:inline">Сделать владельцем</span>
                    </Button>
                  )}
                  {editable && (
                    <Button size="icon" variant="ghost" className="size-9 shrink-0" aria-label={`Удалить ${m.email}`} title="Удалить из команды" onClick={() => remove.mutate(m.user_id)}>
                      <Trash2 />
                    </Button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>

        {!org.plan_active && (
          <Alert variant="warning" title="Тариф «Бизнес» у владельца не активен">
            Данные команды сохранены, но добавлять новых участников нельзя, пока владелец не продлит тариф.
          </Alert>
        )}
        {canManage && org.plan_active && org.seats_used >= org.seats_limit && (
          <Alert variant="info">
            Все места заняты ({org.seats_limit}). Освободите место или отзовите приглашение, чтобы пригласить ещё
            кого-то.
          </Alert>
        )}
        {canManage && org.plan_active && (
          <div className="space-y-3 rounded-2xl border border-dashed border-border p-4">
            <form
              className="grid gap-3 sm:grid-cols-[1fr_180px_auto] sm:items-end"
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const f = new FormData(form);
                invite.mutate({ email: String(f.get("email")), role: String(f.get("role")) }, { onSuccess: () => form.reset() });
              }}
            >
              <Field label="Пригласить по email" htmlFor={`inv-${org.id}`}>
                <Input id={`inv-${org.id}`} name="email" type="email" required placeholder="colleague@example.com" />
              </Field>
              <Field label="Роль" htmlFor={`role-${org.id}`}>
                <Select id={`role-${org.id}`} name="role" defaultValue="member">
                  {isOwner && <option value="admin">Администратор</option>}
                  <option value="member">Участник</option>
                  <option value="viewer">Наблюдатель</option>
                </Select>
              </Field>
              <Button type="submit" loading={invite.isPending}>
                Пригласить
              </Button>
            </form>
            {!!invites?.length && (
              <div>
                <p className="mb-1 text-sm font-medium">Ожидают принятия</p>
                <ul className="space-y-2 text-sm">
                  {invites.map((i) => (
                    <li key={i.id} className="glass-subtle flex items-center justify-between rounded-xl py-1.5 pl-3 pr-1.5">
                      <span className="truncate">
                        {i.email} · {ROLE_LABEL[i.role]}
                      </span>
                      <Button size="sm" variant="ghost" onClick={() => revokeInvite.mutate(i.id)}>
                        Отозвать
                      </Button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function TeamLocked() {
  const qc = useQueryClient();
  return (
    <Card className="flex flex-col items-center gap-4 px-6 py-12 text-center sm:py-16">
      <span className="glass-subtle relative grid size-16 place-items-center rounded-2xl">
        <Users className="size-7 text-primary" aria-hidden />
        <span className="absolute -bottom-1 -right-1 grid size-6 place-items-center rounded-full bg-primary text-primary-foreground ring-2 ring-background">
          <Lock className="size-3" aria-hidden />
        </span>
      </span>
      <h2 className="text-xl font-semibold tracking-tight">Команды — на тарифе «Бизнес»</h2>
      <p className="max-w-md text-sm text-muted-foreground">
        Работайте вместе с сотрудниками: роли и права, общие списки, заметки и сделки. Тариф оплачивает владелец
        команды — приглашённым коллегам платить не нужно.
      </p>
      <ul className="grid gap-2 text-left text-sm sm:grid-cols-2">
        {["До 5 человек в команде", "Роли: администратор, участник, наблюдатель", "Общие избранное и заметки", "Совместный учёт сделок"].map((t) => (
          <li key={t} className="glass-subtle rounded-xl px-3 py-2">
            {t}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap justify-center gap-2">
        <Button asChild>
          <Link href="/plans">Сравнить тарифы</Link>
        </Button>
        {IS_PREVIEW && (
          <Button
            variant="outline"
            onClick={async () => {
              await apiPost("/__preview/plan", { code: "BUSINESS" });
              await qc.invalidateQueries({ queryKey: ENTITLEMENTS_KEY });
              await qc.invalidateQueries({ queryKey: ["orgs"] });
            }}
          >
            Предпросмотр: включить «Бизнес»
          </Button>
        )}
      </div>
      <p className="text-xs text-muted-foreground">Вас пригласили в команду? Откройте ссылку из письма.</p>
    </Card>
  );
}

export default function TeamPage() {
  const { data: orgs, isPending } = useQuery({ queryKey: ["orgs"], queryFn: () => apiGet<Organization[]>("/organizations") });
  const { data: ent, isPending: entPending } = useEntitlements();
  const canCreate = hasFeature(ent, "teams");
  const [showCreate, setShowCreate] = useState(false);
  if (isPending || entPending) return <PageHeader title="Команда" />;
  return (
    <>
      <PageHeader
        title="Команда"
        description="Работайте вместе: общие списки, заметки и сделки (общие данные появятся на следующих этапах)."
      />
      <div className="space-y-4">
        {orgs?.length === 0 && !canCreate && <TeamLocked />}
        {orgs?.length === 0 && canCreate && (
          <Card>
            <CardContent className="pt-5 sm:pt-6">
              <CreateOrganization />
            </CardContent>
          </Card>
        )}
        {orgs?.map((org) => <OrganizationCard key={org.id} org={org} />)}
        {!!orgs?.length &&
          (canCreate ? (
            showCreate ? (
              <Card>
                <CardContent className="pt-5 sm:pt-6">
                  <CreateOrganization />
                </CardContent>
              </Card>
            ) : (
              <Button variant="outline" onClick={() => setShowCreate(true)}>
                Создать ещё одну команду
              </Button>
            )
          ) : (
            <p className="text-sm text-muted-foreground">
              Создавать свои команды можно на тарифе «Бизнес».{" "}
              <Link href="/plans" className="text-primary hover:underline">
                Сравнить тарифы
              </Link>
            </p>
          ))}
      </div>
    </>
  );
}
