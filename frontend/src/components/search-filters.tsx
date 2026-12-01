"use client";

import { Lock, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { useCities, useMakes, useModels, useRegions } from "@/hooks/use-catalog";
import type { SearchFiltersT } from "@/lib/api/client";
import { BODY, ENGINE, SELLER, TRANSMISSION } from "@/lib/labels";
import { cn } from "@/lib/utils";

export type Filters = Partial<SearchFiltersT> & { geo: NonNullable<SearchFiltersT["geo"]>; _cityName?: string };

export const EMPTY_FILTERS: Filters = { geo: { mode: "russia", region_ids: [] } };

function Chips({
  options,
  value,
  onChange,
}: {
  options: Record<string, string>;
  value: string[] | undefined;
  onChange: (v: string[]) => void;
}) {
  const v = value ?? [];
  return (
    <div className="flex flex-wrap gap-1.5">
      {Object.entries(options).map(([key, label]) => {
        const on = v.includes(key);
        return (
          <button
            key={key}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(on ? v.filter((x) => x !== key) : [...v, key])}
            className={cn(
              "rounded-full px-3 py-1.5 text-xs font-medium transition-colors",
              on ? "bg-primary text-primary-foreground" : "glass-subtle text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}

function Section({ title, children, locked }: { title: string; children: React.ReactNode; locked?: boolean }) {
  return (
    <fieldset className="space-y-2" disabled={locked}>
      <legend className="mb-2 flex items-center gap-1.5 text-[13px] font-medium text-muted-foreground">
        {title}
        {locked && (
          <span className="flex items-center gap-1 rounded-full bg-primary/12 px-2 py-0.5 text-[11px] text-primary">
            <Lock className="size-3" aria-hidden /> платный тариф
          </span>
        )}
      </legend>
      <div className={cn(locked && "pointer-events-none opacity-50")}>{children}</div>
    </fieldset>
  );
}

const num = (v: string) => (v === "" ? undefined : Number(v.replace(/\s/g, "")));

export function SearchFilters({
  value,
  onChange,
  locked,
}: {
  value: Filters;
  onChange: (f: Filters) => void;
  locked: boolean;
}) {
  const { data: makes } = useMakes();
  const makeId = value.make_ids?.[0];
  const { data: models } = useModels(makeId);
  const { data: regions } = useRegions();
  const [cityQ, setCityQ] = useState(value._cityName ?? "");
  const { data: cities } = useCities(cityQ);
  const set = (patch: Partial<Filters>) => onChange({ ...value, ...patch });
  const geo = value.geo;

  return (
    <div className="space-y-5">
      <Section title="Марка и модель">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1">
          <Select
            aria-label="Марка"
            value={makeId ?? ""}
            onChange={(e) => set({ make_ids: e.target.value ? [e.target.value] : [], model_ids: [] })}
          >
            <option value="">Любая марка</option>
            {makes?.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Модель"
            value={value.model_ids?.[0] ?? ""}
            disabled={!makeId}
            onChange={(e) => set({ model_ids: e.target.value ? [e.target.value] : [] })}
          >
            <option value="">Любая модель</option>
            {models?.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </Select>
        </div>
      </Section>

      <Section title="Год выпуска">
        <div className="grid grid-cols-2 gap-2">
          <Input inputMode="numeric" placeholder="от" aria-label="Год от" value={value.year_from ?? ""} onChange={(e) => set({ year_from: num(e.target.value) })} />
          <Input inputMode="numeric" placeholder="до" aria-label="Год до" value={value.year_to ?? ""} onChange={(e) => set({ year_to: num(e.target.value) })} />
        </div>
      </Section>

      <Section title="Цена, ₽" locked={locked}>
        <div className="grid grid-cols-2 gap-2">
          <Input inputMode="numeric" placeholder="от" aria-label="Цена от" value={value.price_from ?? ""} onChange={(e) => set({ price_from: e.target.value || undefined })} />
          <Input inputMode="numeric" placeholder="до" aria-label="Цена до" value={value.price_to ?? ""} onChange={(e) => set({ price_to: e.target.value || undefined })} />
        </div>
      </Section>

      <Section title="Пробег, км" locked={locked}>
        <div className="grid grid-cols-2 gap-2">
          <Input inputMode="numeric" placeholder="от" aria-label="Пробег от" value={value.mileage_from ?? ""} onChange={(e) => set({ mileage_from: num(e.target.value) })} />
          <Input inputMode="numeric" placeholder="до" aria-label="Пробег до" value={value.mileage_to ?? ""} onChange={(e) => set({ mileage_to: num(e.target.value) })} />
        </div>
      </Section>

      <Section title="Где искать">
        <div className="glass-subtle mb-2 grid grid-cols-3 gap-1 rounded-full p-1 text-xs font-medium">
          {(
            [
              ["russia", "Вся Россия"],
              ["regions", "Регионы"],
              ["radius", "Радиус"],
            ] as const
          ).map(([mode, label]) => (
            <button
              key={mode}
              type="button"
              aria-pressed={geo.mode === mode}
              disabled={mode === "radius" && locked}
              onClick={() => set({ geo: { ...geo, mode } })}
              className={cn(
                "rounded-full py-1.5 transition-colors disabled:opacity-40",
                geo.mode === mode ? "bg-white text-foreground shadow-sm dark:bg-[oklch(0.36_0.03_265)]" : "text-muted-foreground",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        {geo.mode === "regions" && (
          <div className="space-y-2">
            <Select
              aria-label="Добавить регион"
              value=""
              onChange={(e) => e.target.value && set({ geo: { ...geo, region_ids: [...(geo.region_ids ?? []), e.target.value] } })}
            >
              <option value="">Добавить регион…</option>
              {regions
                ?.filter((r) => !geo.region_ids?.includes(r.id))
                .map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
            </Select>
            <div className="flex flex-wrap gap-1.5">
              {geo.region_ids?.map((id) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => set({ geo: { ...geo, region_ids: geo.region_ids?.filter((x) => x !== id) } })}
                  className="glass-subtle flex items-center gap-1 rounded-full px-2.5 py-1 text-xs"
                >
                  {regions?.find((r) => r.id === id)?.name} <X className="size-3" aria-label="убрать" />
                </button>
              ))}
            </div>
          </div>
        )}
        {geo.mode === "radius" && (
          <div className="space-y-2">
            <div className="relative">
              <Input aria-label="Город" placeholder="Город, например Казань" value={cityQ} onChange={(e) => setCityQ(e.target.value)} />
              {!!cities?.length && cityQ !== value._cityName && (
                <ul className="glass-strong absolute inset-x-0 top-12 z-20 overflow-hidden rounded-2xl py-1 text-sm">
                  {cities.map((c) => (
                    <li key={c.id}>
                      <button
                        type="button"
                        className="w-full px-4 py-2 text-left hover:bg-glass-hover"
                        onClick={() => {
                          setCityQ(c.name);
                          onChange({ ...value, _cityName: c.name, geo: { ...geo, city_id: c.id, radius_km: geo.radius_km ?? 100 } });
                        }}
                      >
                        {c.name}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <Select aria-label="Радиус" value={geo.radius_km ?? 100} onChange={(e) => set({ geo: { ...geo, radius_km: Number(e.target.value) } })}>
              {[25, 50, 100, 200, 300, 500, 1000].map((r) => (
                <option key={r} value={r}>
                  до {r} км
                </option>
              ))}
            </Select>
          </div>
        )}
      </Section>

      <Section title="Коробка">
        <Chips options={TRANSMISSION} value={value.transmissions} onChange={(v) => set({ transmissions: v })} />
      </Section>
      <Section title="Двигатель">
        <Chips options={ENGINE} value={value.engine_types} onChange={(v) => set({ engine_types: v })} />
      </Section>
      <Section title="Кузов">
        <Chips options={BODY} value={value.body_types} onChange={(v) => set({ body_types: v })} />
      </Section>
      <Section title="Продавец">
        <Chips
          options={{ owner: SELLER.owner, probable_reseller: "Перекупщик", dealer: SELLER.dealer, auction: SELLER.auction }}
          value={value.seller_types}
          onChange={(v) => set({ seller_types: v })}
        />
      </Section>
      <Section title="Свежесть">
        <Select
          aria-label="Свежесть объявлений"
          value={value.fresh_hours ?? ""}
          onChange={(e) => set({ fresh_hours: e.target.value ? (Number(e.target.value) as 1 | 24 | 72 | 168) : undefined })}
        >
          <option value="">За всё время</option>
          <option value="1">За час</option>
          <option value="24">За сутки</option>
          <option value="72">За 3 дня</option>
          <option value="168">За неделю</option>
        </Select>
      </Section>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" className="size-[18px]" checked={!!value.with_photos} onChange={(e) => set({ with_photos: e.target.checked })} />
        Только с фото
      </label>
      <Button type="button" variant="ghost" className="w-full" onClick={() => { setCityQ(""); onChange(EMPTY_FILTERS); }}>
        Сбросить фильтры
      </Button>
    </div>
  );
}

export function activeFilterCount(f: Filters): number {
  let n = 0;
  for (const [k, v] of Object.entries(f)) {
    if (k === "geo" || k.startsWith("_")) continue;
    if (Array.isArray(v) ? v.length : v !== undefined && v !== "" && v !== false) n++;
  }
  return n + (f.geo.mode !== "russia" ? 1 : 0);
}
