"use client";

import Link from "next/link";
import { useInfiniteQuery } from "@tanstack/react-query";
import { SlidersHorizontal, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { DemoBanner } from "@/components/disclaimer";
import { ListingCard } from "@/components/listing-card";
import { PageHeader } from "@/components/page-header";
import { EMPTY_FILTERS, SearchFilters, activeFilterCount, type Filters } from "@/components/search-filters";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { hasFeature, useEntitlements } from "@/hooks/use-entitlements";
import { ApiError, apiPost, type SearchIn, type SearchOut } from "@/lib/api/client";

const SORTS = [
  ["published_desc", "Сначала новые"],
  ["price_asc", "Сначала дешёвые"],
  ["price_desc", "Сначала дорогие"],
  ["year_desc", "Сначала новее по году"],
  ["mileage_asc", "С меньшим пробегом"],
] as const;

function useDebounced<T>(value: T, ms = 450): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function clean(f: Filters): SearchIn["filters"] {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const { _cityName, ...rest } = f;
  const geo = rest.geo.mode === "radius" && !rest.geo.city_id ? { mode: "russia" as const, region_ids: [] } : rest.geo;
  const regions = geo.mode === "regions" && !geo.region_ids?.length ? { mode: "russia" as const, region_ids: [] } : geo;
  return { ...rest, geo: regions } as SearchIn["filters"];
}

export default function SearchPage() {
  const { data: ent } = useEntitlements();
  const locked = !!ent && !hasFeature(ent, "platform_deals");
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [sort, setSort] = useState<SearchIn["sort"]>("published_desc");
  const [sheet, setSheet] = useState(false);
  const applied = useDebounced(filters);
  const body = useMemo(() => clean(applied), [applied]);

  const q = useInfiniteQuery<SearchOut, ApiError>({
    queryKey: ["search", body, sort],
    queryFn: ({ pageParam }) => apiPost<SearchOut>("/search", { filters: body, sort, limit: 24, cursor: pageParam ?? null }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
  const items = q.data?.pages.flatMap((p) => p.items) ?? [];
  const total = q.data?.pages[0]?.total;
  const hasDemo = items.some((i) => i.is_demo);
  const count = activeFilterCount(filters);

  const panel = <SearchFilters value={filters} onChange={setFilters} locked={locked} />;

  return (
    <>
      <PageHeader
        title="Поиск авто"
        description="Объявления из подключённых источников. Оценка рынка и расчёт прибыли появятся на следующем этапе."
      />
      {hasDemo && <div className="mb-4"><DemoBanner /></div>}
      {locked && (
        <Alert variant="info" className="mb-4" title="Вы видите превью находок">
          Цена, фото, город и ссылка на продавца открываются на платных тарифах. Свои машины можно разобрать полностью в
          разделе <Link href="/my-cars" className="font-medium underline">«Мои машины»</Link>.{" "}
          <Link href="/plans" className="font-medium underline">Тарифы</Link>
        </Alert>
      )}

      <div className="lg:grid lg:grid-cols-[300px_1fr] lg:gap-6">
        <aside className="hidden lg:block">
          <Card className="sticky top-6 max-h-[calc(100dvh-3rem)] overflow-y-auto p-5">{panel}</Card>
        </aside>

        <section aria-label="Результаты" className="min-w-0">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-muted-foreground" aria-live="polite">
              {q.isPending ? "Ищем…" : total !== undefined ? `Найдено: ${total.toLocaleString("ru-RU")}` : ""}
            </p>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" className="lg:hidden" onClick={() => setSheet(true)}>
                <SlidersHorizontal /> Фильтры{count ? ` · ${count}` : ""}
              </Button>
              <Select aria-label="Сортировка" className="h-9 w-auto rounded-full" value={sort} onChange={(e) => setSort(e.target.value as SearchIn["sort"])}>
                {SORTS.map(([v, l]) => (
                  <option key={v} value={v} disabled={locked && v.startsWith("price")}>
                    {l}
                    {locked && v.startsWith("price") ? " 🔒" : ""}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {q.error && <Alert variant="error">{q.error.message}</Alert>}
          {!q.isPending && !items.length && !q.error && (
            <Card className="px-6 py-14 text-center">
              <p className="font-semibold">Ничего не нашлось</p>
              <p className="mt-1 text-sm text-muted-foreground">Попробуйте ослабить фильтры или выбрать другой регион.</p>
            </Card>
          )}
          <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-3">
            {items.map((c) => (
              <ListingCard key={c.id} card={c} />
            ))}
            {q.isPending &&
              Array.from({ length: 6 }, (_, i) => <div key={i} className="glass h-72 animate-pulse rounded-3xl" aria-hidden />)}
          </div>
          {q.hasNextPage && (
            <div className="mt-6 flex justify-center">
              <Button variant="outline" onClick={() => q.fetchNextPage()} loading={q.isFetchingNextPage}>
                Показать ещё
              </Button>
            </div>
          )}
        </section>
      </div>

      {sheet && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Фильтры">
          <button className="absolute inset-0 bg-black/25 backdrop-blur-[2px]" aria-label="Закрыть фильтры" onClick={() => setSheet(false)} />
          <div className="glass-strong absolute inset-x-2 bottom-2 top-16 flex flex-col rounded-3xl">
            <div className="flex items-center justify-between border-b border-border px-5 py-3">
              <span className="font-semibold">Фильтры</span>
              <Button variant="ghost" size="icon" aria-label="Закрыть" onClick={() => setSheet(false)}>
                <X />
              </Button>
            </div>
            <div className="flex-1 overflow-y-auto p-5">{panel}</div>
            <div className="border-t border-border p-3">
              <Button className="w-full" onClick={() => setSheet(false)}>
                Показать {total !== undefined ? total.toLocaleString("ru-RU") : ""}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
