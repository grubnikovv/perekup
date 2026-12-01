"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiPost } from "@/lib/api/client";

function Verify() {
  const token = useSearchParams().get("token");
  const [state, setState] = useState<"pending" | "ok" | "error">(token ? "pending" : "error");
  const [message, setMessage] = useState("Ссылка неполная. Откройте её из письма целиком.");
  const started = useRef(false);

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true; // React strict mode runs effects twice; the token is single-use.
    apiPost("/auth/verify-email", { token })
      .then(() => setState("ok"))
      .catch((e) => {
        setState("error");
        setMessage(e instanceof ApiError ? e.message : "Не удалось подтвердить email");
      });
  }, [token]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Подтверждение email</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {state === "pending" && <p className="text-muted-foreground">Проверяем ссылку…</p>}
        {state === "ok" && <Alert variant="success" title="Email подтверждён">Теперь можно войти.</Alert>}
        {state === "error" && <Alert variant="error">{message}</Alert>}
        {state !== "pending" && (
          <Button asChild className="w-full">
            <Link href="/login">Войти</Link>
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense>
      <Verify />
    </Suspense>
  );
}
