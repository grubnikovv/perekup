"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { useSetMe } from "@/hooks/use-me";
import { ApiError, apiPost, type User } from "@/lib/api/client";
import { safeNext } from "@/lib/navigation";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const setMe = useSetMe();
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [email, setEmail] = useState("");

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setLoading(true);
    setError(null);
    try {
      const user = await apiPost<User>("/auth/login", {
        email: form.get("email"),
        password: form.get("password"),
      });
      setMe(user);
      router.replace(safeNext(params.get("next")));
    } catch (err) {
      setError(err instanceof ApiError ? err : null);
    } finally {
      setLoading(false);
    }
  }

  async function resend() {
    await apiPost("/auth/resend-verification", { email }).catch(() => undefined);
    toast.success("Если email ожидает подтверждения, мы отправили новое письмо");
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Вход</CardTitle>
        <CardDescription>Рады видеть вас снова</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          {params.get("reset") === "1" && <Alert variant="success">Пароль изменён. Войдите с новым паролем.</Alert>}
          {error?.code === "email_not_verified" ? (
            <Alert variant="warning" title="Подтвердите email">
              Мы отправили ссылку на вашу почту.{" "}
              <button type="button" className="font-medium underline" onClick={resend}>
                Отправить ещё раз
              </button>
            </Alert>
          ) : error ? (
            <Alert variant="error">{error.message}</Alert>
          ) : null}
          <Field label="Email" htmlFor="email">
            <Input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </Field>
          <Field label="Пароль" htmlFor="password">
            <Input id="password" name="password" type="password" autoComplete="current-password" required />
          </Field>
          <Button type="submit" className="w-full" loading={loading}>
            Войти
          </Button>
          <div className="flex flex-col items-center gap-2 text-sm sm:flex-row sm:justify-between">
            <Link href="/forgot-password" className="text-primary hover:underline">
              Забыли пароль?
            </Link>
            <span className="text-muted-foreground">
              Нет аккаунта?{" "}
              <Link href="/register" className="text-primary hover:underline">
                Регистрация
              </Link>
            </span>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
