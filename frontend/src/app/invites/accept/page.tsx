"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { Logo } from "@/components/logo";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiPost, type Organization } from "@/lib/api/client";

function Accept() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const [state, setState] = useState<{ kind: "pending" } | { kind: "ok"; org: Organization } | { kind: "login" } | { kind: "error"; message: string }>(
    { kind: "pending" },
  );
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    apiPost<Organization>("/organizations/invites/accept", { token })
      .then((org) => setState({ kind: "ok", org }))
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) setState({ kind: "login" });
        else setState({ kind: "error", message: e instanceof ApiError ? e.message : "Ошибка" });
      });
  }, [token]);

  const next = encodeURIComponent(`/invites/accept?token=${token}`);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Приглашение в команду</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {state.kind === "pending" && <p className="text-muted-foreground">Проверяем приглашение…</p>}
        {state.kind === "ok" && (
          <>
            <Alert variant="success">Вы присоединились к команде «{state.org.name}».</Alert>
            <Button asChild className="w-full">
              <Link href="/team">Открыть команду</Link>
            </Button>
          </>
        )}
        {state.kind === "login" && (
          <>
            <p className="text-sm">Чтобы принять приглашение, войдите или зарегистрируйтесь с тем email, на который оно пришло.</p>
            <div className="flex gap-2">
              <Button asChild className="flex-1">
                <Link href={`/login?next=${next}`}>Войти</Link>
              </Button>
              <Button asChild variant="outline" className="flex-1">
                <Link href="/register">Регистрация</Link>
              </Button>
            </div>
          </>
        )}
        {state.kind === "error" && <Alert variant="error">{state.message}</Alert>}
      </CardContent>
    </Card>
  );
}

export default function AcceptInvitePage() {
  return (
    <div className="flex min-h-dvh flex-col items-center gap-8 px-4 py-6">
      <Logo />
      <div className="w-full max-w-md">
        <Suspense>
          <Accept />
        </Suspense>
      </div>
    </div>
  );
}
