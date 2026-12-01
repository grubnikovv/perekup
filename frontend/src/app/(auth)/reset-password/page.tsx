"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { ApiError, apiPost } from "@/lib/api/client";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await apiPost("/auth/password/reset", { token, password: new FormData(e.currentTarget).get("password") });
      router.replace("/login?reset=1");
    } catch (err) {
      setError(err instanceof ApiError ? err : null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Новый пароль</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          {error && error.code !== "validation_error" && <Alert variant="error">{error.message}</Alert>}
          {error?.fieldError("token") && <Alert variant="error">Ссылка неполная. Откройте её из письма целиком.</Alert>}
          <Field label="Новый пароль" htmlFor="password" error={error?.fieldError("password")} hint="Не короче 8 символов, буквы и цифры">
            <Input id="password" name="password" type="password" autoComplete="new-password" required />
          </Field>
          <Button type="submit" className="w-full" loading={loading}>
            Сохранить пароль
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense>
      <ResetForm />
    </Suspense>
  );
}
