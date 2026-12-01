"use client";

import Link from "next/link";
import { MailCheck } from "lucide-react";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { ApiError, apiPost } from "@/lib/api/client";

export default function RegisterPage() {
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setLoading(true);
    setError(null);
    try {
      await apiPost("/auth/register", {
        email: form.get("email"),
        password: form.get("password"),
        full_name: (form.get("full_name") as string) || null,
        accept_terms: form.get("accept_terms") === "on",
        accept_pdn: form.get("accept_pdn") === "on",
        accept_marketing: form.get("accept_marketing") === "on",
      });
      setSentTo(form.get("email") as string);
    } catch (err) {
      setError(err instanceof ApiError ? err : null);
    } finally {
      setLoading(false);
    }
  }

  if (sentTo) {
    return (
      <Card>
        <CardHeader className="items-center text-center">
          <span className="glass-subtle mb-2 grid size-16 place-items-center rounded-2xl"><MailCheck className="size-8 text-primary" aria-hidden /></span>
          <CardTitle>Проверьте почту</CardTitle>
          <CardDescription>
            Мы отправили письмо со ссылкой на <b>{sentTo}</b>. Перейдите по ней, чтобы подтвердить email и войти.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-center">
          <Button variant="outline" asChild>
            <Link href="/login">Перейти ко входу</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  const consentError = error?.fieldError("accept_terms") || error?.fieldError("accept_pdn");
  return (
    <Card>
      <CardHeader>
        <CardTitle>Регистрация</CardTitle>
        <CardDescription>Создайте аккаунт, чтобы искать выгодные автомобили</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          {error && error.code !== "validation_error" && <Alert variant="error">{error.message}</Alert>}
          <Field label="Email" htmlFor="email" error={error?.fieldError("email") && "Введите корректный email"}>
            <Input id="email" name="email" type="email" autoComplete="email" required />
          </Field>
          <Field label="Имя (необязательно)" htmlFor="full_name">
            <Input id="full_name" name="full_name" autoComplete="name" maxLength={200} />
          </Field>
          <Field
            label="Пароль"
            htmlFor="password"
            error={error?.fieldError("password")}
            hint="Не короче 8 символов, буквы и цифры"
          >
            <Input id="password" name="password" type="password" autoComplete="new-password" required />
          </Field>
          <div className="glass-subtle space-y-3 rounded-2xl p-3.5 text-sm">
            <label className="flex items-start gap-2">
              <input type="checkbox" name="accept_terms" className="mt-0.5 size-[18px] shrink-0 rounded" required />
              <span>
                Принимаю{" "}
                <Link href="/legal/terms" target="_blank" className="text-primary hover:underline">
                  пользовательское соглашение
                </Link>
              </span>
            </label>
            <label className="flex items-start gap-2">
              <input type="checkbox" name="accept_pdn" className="mt-0.5 size-[18px] shrink-0 rounded" required />
              <span>
                Даю согласие на{" "}
                <Link href="/legal/privacy" target="_blank" className="text-primary hover:underline">
                  обработку персональных данных
                </Link>
              </span>
            </label>
            <label className="flex items-start gap-2 text-muted-foreground">
              <input type="checkbox" name="accept_marketing" className="mt-0.5 size-[18px] shrink-0 rounded" />
              <span>Хочу получать новости сервиса (необязательно)</span>
            </label>
            {consentError && (
              <p className="text-destructive" role="alert">
                Чтобы зарегистрироваться, нужно принять соглашение и дать согласие на обработку данных
              </p>
            )}
          </div>
          <Button type="submit" className="w-full" loading={loading}>
            Зарегистрироваться
          </Button>
          <p className="text-center text-sm text-muted-foreground">
            Уже есть аккаунт?{" "}
            <Link href="/login" className="text-primary hover:underline">
              Войти
            </Link>
          </p>
        </form>
      </CardContent>
    </Card>
  );
}
