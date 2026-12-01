"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { useMe } from "@/hooks/use-me";
import {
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
          <CardDescription>Ваша роль: {ROLE_LABEL[org.my_role]}</CardDescription>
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
              <li key={m.user_id} className="glass-subtle flex flex-col gap-2 rounded-2xl px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium">{m.full_name || m.email}</div>
                  {m.full_name && <div className="truncate text-xs text-muted-foreground">{m.email}</div>}
                </div>
                <div className="flex items-center gap-2">
                  {editable ? (
                    <Select
                      className="h-9 w-44 rounded-full"
                      value={m.role}
                      aria-label={`Роль ${m.email}`}
                      onChange={(e) => setRole.mutate({ userId: m.user_id, role: e.target.value })}
                    >
                      {isOwner && <option value="admin">Администратор</option>}
                      <option value="member">Участник</option>
                      <option value="viewer">Наблюдатель</option>
                    </Select>
                  ) : (
                    <Badge variant={m.role === "owner" ? "default" : "secondary"}>{ROLE_LABEL[m.role]}</Badge>
                  )}
                  {isOwner && m.user_id !== me?.id && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => confirm(`Передать права владельца ${m.email}? Вы станете администратором.`) && transfer.mutate(m.user_id)}
                    >
                      Сделать владельцем
                    </Button>
                  )}
                  {editable && (
                    <Button size="icon" variant="ghost" aria-label={`Удалить ${m.email}`} onClick={() => remove.mutate(m.user_id)}>
                      <Trash2 />
                    </Button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>

        {canManage && (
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

export default function TeamPage() {
  const { data: orgs, isPending } = useQuery({ queryKey: ["orgs"], queryFn: () => apiGet<Organization[]>("/organizations") });
  const [showCreate, setShowCreate] = useState(false);
  return (
    <>
      <PageHeader
        title="Команда"
        description="Работайте вместе: общие списки, заметки и сделки (общие данные появятся на следующих этапах)."
      />
      <div className="space-y-4">
        {!isPending && orgs?.length === 0 && (
          <Card>
            <CardContent className="pt-5 sm:pt-6">
              <CreateOrganization />
            </CardContent>
          </Card>
        )}
        {orgs?.map((org) => <OrganizationCard key={org.id} org={org} />)}
        {!!orgs?.length &&
          (showCreate ? (
            <Card>
              <CardContent className="pt-5 sm:pt-6">
                <CreateOrganization />
              </CardContent>
            </Card>
          ) : (
            <Button variant="outline" onClick={() => setShowCreate(true)}>
              Создать ещё одну команду
            </Button>
          ))}
      </div>
    </>
  );
}
