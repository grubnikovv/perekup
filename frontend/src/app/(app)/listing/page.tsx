"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Car, Copy, ExternalLink, ImageOff, Lock, MapPin } from "lucide-react";
import { Suspense, useState } from "react";
import { DemoBanner, Disclaimer } from "@/components/disclaimer";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, Tile } from "@/components/ui/card";
import { ApiError, apiGet, type ListingDetailT } from "@/lib/api/client";
import { BODY, CONDITION, DRIVETRAIN, ENGINE, SELLER, STEERING, TRANSMISSION, ago, km, rub } from "@/lib/labels";

function PriceChart({ points }: { points: ListingDetailT["price_history"] }) {
  if (points.length < 2) return null;
  const values = points.map((p) => Number(p.price));
  const min = Math.min(...values);
  const max = Math.max(...values);
  const w = 300;
  const h = 70;
  const span = max - min || 1;
  const xy = values.map((v, i) => [(i / (values.length - 1)) * w, h - ((v - min) / span) * (h - 10) - 5]);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-20 w-full" role="img" aria-label="График изменения цены">
      <polyline points={xy.map((p) => p.join(",")).join(" ")} fill="none" stroke="var(--primary)" strokeWidth="2.5" strokeLinejoin="round" />
      {xy.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="3.5" fill="var(--primary)" />
      ))}
    </svg>
  );
}

function Spec({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-border py-2 text-sm last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value ?? "—"}</span>
    </div>
  );
}

function Gallery({ l }: { l: ListingDetailT }) {
  const [i, setI] = useState(0);
  if (l.locked) {
    return (
      <div className="relative grid h-64 place-items-center overflow-hidden rounded-3xl bg-[linear-gradient(135deg,var(--blob-1),var(--blob-2),var(--blob-3))] sm:h-80">
        <div className="absolute inset-0 backdrop-blur-2xl" aria-hidden />
        <span className="glass-strong relative flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium">
          <ImageOff className="size-4" aria-hidden /> Фото открываются на платном тарифе
        </span>
      </div>
    );
  }
  if (!l.photos.length) {
    return (
      <div className="glass grid h-64 place-items-center rounded-3xl sm:h-80">
        <div className="text-center text-muted-foreground">
          <Car className="mx-auto size-12 opacity-40" aria-hidden />
          <p className="mt-2 text-sm">Фото нет</p>
        </div>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      {/* eslint-disable-next-line @next/next/no-img-element -- external photos */}
      <img src={l.photos[i]} alt={`Фото ${i + 1}`} className="h-64 w-full rounded-3xl object-cover sm:h-96" />
      {l.photos.length > 1 && (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {l.photos.map((p, n) => (
            <button key={p} onClick={() => setI(n)} className={`shrink-0 overflow-hidden rounded-xl ring-2 ${n === i ? "ring-primary" : "ring-transparent"}`} aria-label={`Фото ${n + 1}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={p} alt="" className="h-16 w-24 object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function ListingView() {
  const id = useSearchParams().get("id") ?? "";
  const { data: l, error, isPending } = useQuery<ListingDetailT, ApiError>({
    queryKey: ["listing", id],
    queryFn: () => apiGet<ListingDetailT>(`/listings/${id}`),
    enabled: !!id,
  });
  if (!id || error) return <Alert variant="error">{error?.message ?? "Объявление не найдено"}</Alert>;
  if (isPending || !l) return <div className="glass h-96 animate-pulse rounded-3xl" aria-busy="true" />;

  const name = [l.make, l.model].filter(Boolean).join(" ") || l.title;
  const first = l.price_history[0];
  const drop = first && l.price ? Number(first.price) - Number(l.price) : 0;

  return (
    <div className="space-y-4">
      <Link href="/search" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden /> К поиску
      </Link>
      {l.is_demo && <DemoBanner />}
      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-4">
          <Gallery l={l} />
          <Card>
            <CardHeader>
              <CardTitle>Характеристики</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-x-8 sm:grid-cols-2">
              <Spec label="Поколение" value={l.generation} />
              <Spec label="Год" value={l.year} />
              <Spec label="Пробег" value={km(l.mileage, l.mileage_rounded)} />
              <Spec label="Двигатель" value={[l.engine_type && ENGINE[l.engine_type], l.engine_volume && `${l.engine_volume} л`, l.power_hp && `${l.power_hp} л.с.`].filter(Boolean).join(", ") || null} />
              <Spec label="Коробка" value={l.transmission && TRANSMISSION[l.transmission]} />
              <Spec label="Привод" value={l.drivetrain && DRIVETRAIN[l.drivetrain]} />
              <Spec label="Кузов" value={l.body_type && (BODY[l.body_type] ?? l.body_type)} />
              <Spec label="Руль" value={l.steering_wheel && STEERING[l.steering_wheel]} />
              <Spec label="Цвет" value={l.color} />
              <Spec label="Владельцев" value={l.owners_count} />
              <Spec label="Состояние" value={CONDITION[l.condition_status]} />
              <Spec label="VIN" value={l.locked ? <Lock className="ml-auto size-3.5" aria-label="скрыто" /> : l.vin_masked} />
            </CardContent>
          </Card>
          {l.description && (
            <Card>
              <CardHeader>
                <CardTitle>Описание продавца</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="whitespace-pre-line text-sm leading-relaxed">{l.description}</p>
              </CardContent>
            </Card>
          )}
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader className="gap-2">
              <div className="flex flex-wrap gap-1.5">
                {l.is_demo && <Badge variant="warning">демо</Badge>}
                {l.is_mine && <Badge variant="success">моя машина</Badge>}
                {l.duplicate_status !== "unique" && (
                  <Badge variant="secondary">
                    <Copy className="size-3" aria-hidden /> {l.duplicate_status === "confirmed_duplicate" ? "есть на других площадках" : "возможный дубль"}
                  </Badge>
                )}
              </div>
              <h1 className="text-2xl font-bold leading-tight tracking-tight">
                {name}
                {l.year ? `, ${l.year}` : ""}
              </h1>
              <p className="flex items-center gap-1 text-sm text-muted-foreground">
                <MapPin className="size-4" aria-hidden /> {(l.locked ? l.region : l.city ?? l.region) ?? "место не указано"} · {ago(l.published_at)}
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              {l.locked ? (
                <Tile className="space-y-3 text-center">
                  <Lock className="mx-auto size-6 text-primary" aria-hidden />
                  <p className="font-semibold">Цена, фото, город и ссылка на продавца скрыты</p>
                  <p className="text-sm text-muted-foreground">Откройте все находки платформы на платном тарифе.</p>
                  <Button asChild className="w-full">
                    <Link href="/plans">Открыть на тарифе «Старт»</Link>
                  </Button>
                </Tile>
              ) : (
                <>
                  <div>
                    <div className="text-3xl font-bold tracking-tight tabular-nums">{rub(l.price)}</div>
                    {drop > 0 && <p className="text-sm font-medium text-success">Цена снижена на {rub(drop)}</p>}
                    {l.vat_included && <p className="text-xs text-muted-foreground">с НДС</p>}
                  </div>
                  <Tile>
                    <p className="mb-1 text-xs text-muted-foreground">Оценка рынка и расчёт прибыли</p>
                    <p className="text-sm">Появятся на этапе 3: рыночный диапазон, 3 сценария прибыли и максимальная цена покупки.</p>
                  </Tile>
                  {l.price_history.length > 0 && (
                    <div>
                      <p className="mb-1 text-sm font-medium">История цены</p>
                      <PriceChart points={l.price_history} />
                      <ul className="mt-1 space-y-1 text-xs text-muted-foreground">
                        {l.price_history.slice(-5).map((p) => (
                          <li key={p.at} className="flex justify-between">
                            <span>{new Date(p.at).toLocaleDateString("ru-RU")}</span>
                            <span className="tabular-nums">{rub(p.price)}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              )}
              <div className="space-y-0">
                <Spec label="Продавец" value={l.seller_type ? SELLER[l.seller_type] : l.locked ? <Lock className="ml-auto size-3.5" aria-label="скрыто" /> : "—"} />
                <Spec label="Источник" value={l.source} />
                <Spec label="Проверено" value={ago(l.last_seen_at)} />
                {!!l.duplicates.length && <Spec label="Похожие объявления" value={l.duplicates.length} />}
              </div>
              {l.source_url && (
                <Button variant="outline" className="w-full" asChild>
                  <a href={l.source_url} target="_blank" rel="noopener noreferrer nofollow">
                    Открыть оригинал <ExternalLink />
                  </a>
                </Button>
              )}
            </CardContent>
          </Card>
          <Disclaimer />
        </div>
      </div>
    </div>
  );
}

export default function ListingPage() {
  return (
    <Suspense>
      <ListingView />
    </Suspense>
  );
}
