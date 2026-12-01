import { ImageOff, Lock, TrendingDown } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export type DealTeaser = {
  id: string;
  title: string; // make, model, generation
  year: number;
  mileageRoundedKm: number; // rounded to 10 000 km so the original can't be looked up
  region: string; // region only, never the city
  profitMin: number;
  profitMax: number;
  discountPct: number; // below market, rounded
  score: number;
};

const rub = (n: number) => `${Math.round(n / 1000).toLocaleString("ru-RU")} тыс. ₽`;

/**
 * What a FREE user sees of a platform-found deal: enough to feel the money, not enough to find the
 * original listing (no photo, exact price, city, description or link). Paid plans see the full card.
 */
export function DealTeaserCard({ deal, cta }: { deal: DealTeaser; cta?: React.ReactNode }) {
  return (
    <article className="glass flex flex-col overflow-hidden rounded-3xl">
      <div
        className="relative grid h-32 place-items-center bg-[linear-gradient(135deg,var(--blob-1),var(--blob-2),var(--blob-3))]"
        aria-label="Фото скрыто"
      >
        <div className="absolute inset-0 backdrop-blur-2xl" aria-hidden />
        <span className="glass-strong relative flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium">
          <ImageOff className="size-3.5" aria-hidden /> Фото на платном тарифе
        </span>
        <Badge className="absolute left-3 top-3">индекс {deal.score}</Badge>
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div>
          <h3 className="font-semibold leading-tight">
            {deal.title}, {deal.year}
          </h3>
          <p className="text-xs text-muted-foreground">
            ~{(deal.mileageRoundedKm / 1000).toLocaleString("ru-RU")} тыс. км · {deal.region}
          </p>
        </div>
        <div className="glass-subtle rounded-2xl p-3">
          <div className="text-xs text-muted-foreground">Можно заработать</div>
          <div className="text-xl font-bold tracking-tight text-success">
            {rub(deal.profitMin)} – {rub(deal.profitMax)}
          </div>
          <div className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
            <TrendingDown className="size-3.5 text-success" aria-hidden /> ниже рынка на ~{deal.discountPct}%
          </div>
        </div>
        <dl className="grid grid-cols-2 gap-2 text-xs">
          {["Цена", "Ссылка на продавца"].map((label) => (
            <div key={label} className="rounded-xl bg-muted px-2.5 py-2">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="flex items-center gap-1 font-medium">
                <Lock className="size-3" aria-hidden /> скрыто
              </dd>
            </div>
          ))}
        </dl>
        <div className="mt-auto">{cta ?? <Button className="w-full">Открыть на тарифе «Старт»</Button>}</div>
      </div>
    </article>
  );
}

/** Design samples for the preview build only (clearly fake). */
export const DEMO_TEASERS: DealTeaser[] = [
  { id: "d1", title: "Toyota Camry XV70", year: 2019, mileageRoundedKm: 90000, region: "Московская область", profitMin: 150000, profitMax: 210000, discountPct: 17, score: 86 },
  { id: "d2", title: "Kia Rio IV", year: 2020, mileageRoundedKm: 60000, region: "Татарстан", profitMin: 80000, profitMax: 120000, discountPct: 14, score: 81 },
  { id: "d3", title: "Hyundai Creta I", year: 2021, mileageRoundedKm: 40000, region: "Краснодарский край", profitMin: 120000, profitMax: 170000, discountPct: 15, score: 78 },
];
