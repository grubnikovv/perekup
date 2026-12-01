import Link from "next/link";
import { Alert } from "@/components/ui/alert";

export const metadata = { title: "Политика обработки персональных данных" };

export default function Page() {
  return (
    <main className="mx-auto max-w-2xl space-y-4 px-4 py-10">
      <Link href="/" className="text-sm text-primary hover:underline">← На главную</Link>
      <h1 className="text-2xl font-bold">Политика обработки персональных данных</h1>
      <Alert variant="warning" title="Черновик">
        Текст документа ещё не утверждён. Перед запуском сервиса для реальных пользователей его должен
        подготовить юрист (в том числе с учётом 152-ФЗ). Версия документа фиксируется при регистрации.
      </Alert>
    </main>
  );
}
