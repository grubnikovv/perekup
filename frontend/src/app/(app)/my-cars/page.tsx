"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, Plus, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { ListingCard } from "@/components/listing-card";
import { PageHeader } from "@/components/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Field } from "@/components/ui/label";
import { useMakes, useModels } from "@/hooks/use-catalog";
import { ApiError, IS_PREVIEW, apiGet, apiPost, type ImportJob, type ListingDetailT, type SearchOut } from "@/lib/api/client";
import { TRANSMISSION } from "@/lib/labels";

type Quota = { own_cars_left: number | null; own_cars_limit: number | null };

function AddCarForm({ onDone }: { onDone: () => void }) {
  const { data: makes } = useMakes();
  const [makeId, setMakeId] = useState("");
  const { data: models } = useModels(makeId || undefined);
  const [error, setError] = useState<ApiError | null>(null);
  const add = useMutation({
    mutationFn: (body: Record<string, unknown>) => apiPost<ListingDetailT>("/listings", body),
    onSuccess: () => {
      toast.success("Машина добавлена");
      onDone();
    },
    onError: (e) => setError(e instanceof ApiError ? e : null),
  });
  return (
    <form
      className="grid gap-3 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        setError(null);
        const f = new FormData(e.currentTarget);
        const v = (k: string) => (String(f.get(k) ?? "").trim() || undefined);
        add.mutate({
          make: makes?.find((m) => m.id === makeId)?.name,
          model: models?.find((m) => m.id === v("model"))?.name,
          year: Number(v("year")),
          mileage: Number(String(v("mileage") ?? "").replace(/\s/g, "")),
          price: String(v("price") ?? "").replace(/\s/g, ""),
          city: v("city"),
          vin: v("vin"),
          transmission: v("transmission"),
          source_url: v("source_url"),
        });
      }}
    >
      {error && error.code !== "validation_error" && <Alert variant="error" className="sm:col-span-2">{error.message}</Alert>}
      {error?.code === "validation_error" && <Alert variant="error" className="sm:col-span-2">Проверьте поля: марка, модель, год, пробег и цена обязательны.</Alert>}
      <Field label="Марка" htmlFor="mk">
        <Select id="mk" required value={makeId} onChange={(e) => setMakeId(e.target.value)}>
          <option value="">Выберите</option>
          {makes?.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </Select>
      </Field>
      <Field label="Модель" htmlFor="md">
        <Select id="md" name="model" required disabled={!makeId}>
          <option value="">Выберите</option>
          {models?.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </Select>
      </Field>
      <Field label="Год" htmlFor="year"><Input id="year" name="year" inputMode="numeric" required placeholder="2019" /></Field>
      <Field label="Пробег, км" htmlFor="mileage"><Input id="mileage" name="mileage" inputMode="numeric" required placeholder="85 000" /></Field>
      <Field label="Цена, ₽" htmlFor="price"><Input id="price" name="price" inputMode="numeric" required placeholder="2 450 000" /></Field>
      <Field label="Город" htmlFor="city"><Input id="city" name="city" placeholder="Казань" /></Field>
      <Field label="Коробка" htmlFor="tr">
        <Select id="tr" name="transmission" defaultValue="">
          <option value="">Не указана</option>
          {Object.entries(TRANSMISSION).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
      </Field>
      <Field label="VIN (необязательно)" htmlFor="vin"><Input id="vin" name="vin" maxLength={30} /></Field>
      <div className="sm:col-span-2">
        <Field label="Ссылка на объявление (необязательно)" htmlFor="url"><Input id="url" name="source_url" type="url" placeholder="https://" /></Field>
      </div>
      <Button type="submit" className="sm:col-span-2" loading={add.isPending}>Разобрать машину</Button>
    </form>
  );
}

function ImportCard({ onDone }: { onDone: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [job, setJob] = useState<ImportJob | null>(null);
  const upload = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      if (IS_PREVIEW) return apiPost<ImportJob>("/listings/import", { filename: file.name });
      const csrf = document.cookie.split("; ").find((c) => c.startsWith("csrf_token="))?.split("=")[1] ?? "";
      const r = await fetch("/api/v1/listings/import", { method: "POST", body: fd, credentials: "same-origin", headers: { "X-CSRF-Token": csrf } });
      const data = await r.json();
      if (!r.ok) throw new ApiError(data);
      return data as ImportJob;
    },
    onSuccess: (j) => {
      setJob(j);
      onDone();
    },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Не удалось загрузить файл"),
  });
  const done = job?.status === "done";
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><FileSpreadsheet className="size-5 text-primary" aria-hidden /> Загрузить список из Excel или CSV</CardTitle>
        <CardDescription>Колонки «Марка», «Модель», «Год», «Пробег», «Цена», «Город». Повторная загрузка обновит цены.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap gap-2">
          <input ref={input} type="file" accept=".xlsx,.csv" className="hidden" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />
          <Button onClick={() => input.current?.click()} loading={upload.isPending}><Upload /> Выбрать файл</Button>
          {IS_PREVIEW ? (
            <Button variant="outline" disabled title="В предпросмотре сервер не подключён"><Download /> Скачать шаблон</Button>
          ) : (
            <Button variant="outline" asChild>
              <a href="/api/v1/listings/import/template" download><Download /> Скачать шаблон</a>
            </Button>
          )}
        </div>
        {job && (
          <div className="glass-subtle space-y-2 rounded-2xl p-4 text-sm">
            <p className="font-medium">{job.filename}: {done ? "готово" : job.status === "failed" ? "ошибка" : "обрабатывается…"}</p>
            {done && (
              <p className="text-muted-foreground">
                Строк: {job.total_rows} · добавлено {job.created_count} · обновлено {job.updated_count}
                {job.failed_count ? ` · с ошибками ${job.failed_count}` : ""}
                {job.skipped_quota ? ` · не вошло в лимит тарифа ${job.skipped_quota}` : ""}
              </p>
            )}
            {!!job.errors.length && (
              <ul className="max-h-40 space-y-1 overflow-y-auto text-xs text-destructive">
                {job.errors.map((e, i) => <li key={i}>{Number(e.row) ? `Строка ${String(e.row)}: ` : ""}{String(e.message)}</li>)}
              </ul>
            )}
            {!!job.skipped_quota && <p className="text-xs"><Link href="/plans" className="text-primary underline">Больше машин — на платных тарифах</Link></p>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default function MyCarsPage() {
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);
  const { data: quota } = useQuery({ queryKey: ["quota"], queryFn: () => apiGet<Quota>("/listings/quota") });
  const { data: mine, isPending } = useQuery({
    queryKey: ["mine"],
    queryFn: () => apiPost<SearchOut>("/search", { filters: { scope: "mine" }, sort: "published_desc", limit: 100 }),
  });
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["mine"] });
    qc.invalidateQueries({ queryKey: ["quota"] });
  };
  return (
    <>
      <PageHeader
        title="Мои машины"
        description="Машины, которые вы нашли сами: добавьте вручную или загрузите список. Видите их только вы — со всеми данными, на любом тарифе."
        actions={
          <Button onClick={() => setAdding(!adding)}>
            <Plus /> Добавить машину
          </Button>
        }
      />
      {quota && quota.own_cars_limit !== null && (
        <Alert variant={quota.own_cars_left ? "info" : "warning"} className="mb-4">
          Осталось в этом месяце: <b>{quota.own_cars_left} из {quota.own_cars_limit}</b>.{" "}
          <Link href="/plans" className="underline">Увеличить лимит</Link>
        </Alert>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        {adding && (
          <Card className="lg:col-span-2">
            <CardHeader><CardTitle>Новая машина</CardTitle></CardHeader>
            <CardContent><AddCarForm onDone={() => { setAdding(false); refresh(); }} /></CardContent>
          </Card>
        )}
        <div className="lg:col-span-2"><ImportCard onDone={refresh} /></div>
      </div>
      <h2 className="mb-3 mt-8 text-lg font-semibold">Список ({mine?.total ?? 0})</h2>
      {!isPending && !mine?.items.length && (
        <Card className="px-6 py-12 text-center text-sm text-muted-foreground">Пока пусто. Добавьте первую машину — и увидите её полный разбор.</Card>
      )}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {mine?.items.map((c) => <ListingCard key={c.id} card={c} />)}
      </div>
    </>
  );
}
