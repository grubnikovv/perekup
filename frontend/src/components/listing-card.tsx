import Link from "next/link";
import { Car, Copy, ImageOff, Lock, MapPin } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ListingCardT } from "@/lib/api/client";
import { SELLER, TRANSMISSION, ago, km, rub } from "@/lib/labels";
import { cn } from "@/lib/utils";

function Photo({ card }: { card: ListingCardT }) {
  if (card.locked) {
    return (
      <div className="relative grid h-40 place-items-center overflow-hidden bg-[linear-gradient(135deg,var(--blob-1),var(--blob-2),var(--blob-3))]">
        <div className="absolute inset-0 backdrop-blur-2xl" aria-hidden />
        <span className="glass-strong relative flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium">
          <ImageOff className="size-3.5" aria-hidden /> Фото на платном тарифе
        </span>
      </div>
    );
  }
  if (card.main_photo) {
    // eslint-disable-next-line @next/next/no-img-element -- external listing photos, no optimizer on static hosting
    return <img src={card.main_photo} alt="" loading="lazy" className="h-40 w-full object-cover" />;
  }
  return (
    <div className="grid h-40 place-items-center bg-[linear-gradient(135deg,oklch(0.6_0.05_260/0.12),oklch(0.6_0.05_300/0.08))]">
      <Car className="size-10 text-muted-foreground/40" aria-hidden />
    </div>
  );
}

export function ListingCard({ card }: { card: ListingCardT }) {
  const name = [card.make, card.model].filter(Boolean).join(" ") || card.title;
  const where = card.locked ? card.region : card.city ?? card.region;
  return (
    <article className="glass group flex flex-col overflow-hidden rounded-3xl transition-transform duration-300 hover:-translate-y-0.5">
      <Link href={`/listing?id=${card.id}`} className="relative block focus-visible:outline-none" aria-label={`${name}, ${card.year ?? ""}`}>
        <Photo card={card} />
        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          {card.is_demo && <Badge variant="warning">демо</Badge>}
          {card.is_mine && <Badge variant="success">моя</Badge>}
          {card.duplicate_status !== "unique" && (
            <Badge variant="secondary" className="bg-glass-strong">
              <Copy className="size-3" aria-hidden /> {card.duplicate_status === "confirmed_duplicate" ? "есть на других площадках" : "возможный дубль"}
            </Badge>
          )}
        </div>
      </Link>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="min-w-0">
          <Link href={`/listing?id=${card.id}`} className="hover:underline">
            <h3 className="truncate font-semibold leading-tight">
              {name}
              {card.year ? `, ${card.year}` : ""}
            </h3>
          </Link>
          <p className="mt-0.5 truncate text-xs text-muted-foreground">
            {[card.generation, km(card.mileage, card.mileage_rounded), card.transmission && TRANSMISSION[card.transmission]]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <div className="flex items-end justify-between gap-2">
          {card.locked ? (
            <span className="flex items-center gap-1.5 text-sm font-medium text-muted-foreground">
              <Lock className="size-3.5" aria-hidden /> Цена скрыта
            </span>
          ) : (
            <span className="text-xl font-bold tracking-tight tabular-nums">{rub(card.price)}</span>
          )}
          <span className="text-xs text-muted-foreground">{ago(card.published_at)}</span>
        </div>
        <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
          <span className="flex min-w-0 items-center gap-1">
            <MapPin className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate">
              {where ?? "место не указано"}
              {card.distance_km !== null && card.distance_km !== undefined && ` · ${Math.round(card.distance_km)} км`}
            </span>
          </span>
          {card.seller_type && <span className="shrink-0">{SELLER[card.seller_type] ?? card.seller_type}</span>}
        </div>
        {card.locked && (
          <Button size="sm" className={cn("mt-auto w-full")} asChild>
            <Link href="/plans">Открыть на тарифе «Старт»</Link>
          </Button>
        )}
      </div>
    </article>
  );
}
