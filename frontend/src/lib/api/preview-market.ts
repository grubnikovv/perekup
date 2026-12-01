/** Fake market for the static design preview (GitHub Pages). Mirrors the backend demo source. */
import type { CityT, ListingCardT, ListingDetailT, MakeT, ModelT, RegionT, SearchOut } from "./client";

type Car = ListingDetailT & { make_id: string; model_id: string; region_id: string; city_id: string; owner: boolean };

const MODELS: [string, string, string, number, number, number][] = [
  // make, model, generation, typical price (3 y.o.), year from, year to
  ["Lada", "Vesta", "I", 1_250_000, 2016, 2024],
  ["Lada", "Granta", "I", 900_000, 2014, 2024],
  ["Kia", "Rio", "IV", 1_450_000, 2017, 2023],
  ["Kia", "Sportage", "IV", 2_700_000, 2016, 2023],
  ["Hyundai", "Solaris", "II", 1_400_000, 2017, 2022],
  ["Hyundai", "Creta", "I", 2_050_000, 2016, 2021],
  ["Toyota", "Camry", "XV70", 3_100_000, 2017, 2023],
  ["Toyota", "RAV4", "XA50", 3_300_000, 2019, 2023],
  ["Volkswagen", "Polo", "V", 1_450_000, 2012, 2020],
  ["Skoda", "Octavia", "A7", 2_000_000, 2014, 2020],
  ["Renault", "Duster", "I", 1_550_000, 2013, 2021],
  ["Haval", "Jolion", "I", 2_000_000, 2021, 2024],
  ["Geely", "Coolray", "I", 1_950_000, 2020, 2024],
  ["BMW", "X5", "G05", 6_500_000, 2018, 2023],
];
const REGIONS: [string, string][] = [
  ["Москва", "Москва"], ["Санкт-Петербург", "Санкт-Петербург"], ["Республика Татарстан", "Казань"],
  ["Свердловская область", "Екатеринбург"], ["Новосибирская область", "Новосибирск"], ["Краснодарский край", "Краснодар"],
  ["Нижегородская область", "Нижний Новгород"], ["Московская область", "Химки"],
];
const TR = ["automatic", "automatic", "manual", "robot", "cvt"];
const SELL = ["owner", "owner", "owner", "probable_reseller", "dealer"];

function rng(seed: number) {
  let s = seed;
  return () => ((s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296);
}
const id = (p: string, n: number) => `00000000-0000-7000-8000-${p}${String(n).padStart(11 - p.length + 1, "0")}`.slice(0, 36);

export const MAKES: MakeT[] = [...new Set(MODELS.map((m) => m[0]))].map((name, i) => ({ id: id("a", i), name, name_ru: null }));
export const MODELS_BY_MAKE: Record<string, ModelT[]> = {};
MODELS.forEach(([mk, md], i) => {
  const make = MAKES.find((m) => m.name === mk)!;
  (MODELS_BY_MAKE[make.id] ??= []).push({ id: id("b", i), make_id: make.id, name: md, name_ru: null, body_type: null });
});
export const REGION_LIST: RegionT[] = REGIONS.map(([name], i) => ({ id: id("c", i), code: String(i), name, federal_district: "" }));
export const CITY_LIST: CityT[] = REGIONS.map(([, city], i) => ({ id: id("d", i), region_id: id("c", i), name: city, population: 1_000_000 - i, lat: 55, lon: 37 }));

const now = Date.now();
const CARS: Car[] = [];
{
  const r = rng(2026);
  for (let n = 0; n < 120; n++) {
    const mi = Math.floor(r() * MODELS.length);
    const [mk, md, gen, base, y0, y1] = MODELS[mi];
    const year = y0 + Math.floor(r() * (y1 - y0 + 1));
    const age = Math.max(0, 2026 - year);
    const mileage = Math.max(3000, Math.round((age * 17_000 + (r() - 0.5) * 18_000) / 1000) * 1000);
    let price = base * 0.88 ** (age - 3) * (1 - mileage / 1_500_000) * (0.93 + r() * 0.15);
    if (r() < 0.12) price *= 0.78;
    price = Math.round(price / 10_000) * 10_000;
    const ri = Math.floor(r() * REGIONS.length);
    const make = MAKES.find((m) => m.name === mk)!;
    const published = new Date(now - Math.floor(r() * 21 * 24) * 3_600_000).toISOString();
    const drop = r() < 0.25;
    CARS.push({
      id: id("e", n), title: `${mk} ${md}`, make: mk, model: md, generation: gen, year, mileage, mileage_rounded: false,
      price: String(price), region: REGIONS[ri][0], city: REGIONS[ri][1], distance_km: null, body_type: null,
      engine_type: "petrol", transmission: TR[Math.floor(r() * TR.length)], seller_type: SELL[Math.floor(r() * SELL.length)],
      condition_status: r() < 0.8 ? "no_damage" : "cosmetic", photo_count: 0, main_photo: null, is_demo: true, is_mine: false,
      source: "Демо-данные (ненастоящие объявления)", duplicate_status: r() < 0.06 ? "possible_duplicate" : "unique",
      published_at: published, locked: false, locked_fields: [],
      description: "Демонстрационное объявление. Машина и продавец не существуют.", source_url: null, photos: [],
      engine_volume: null, power_hp: null, drivetrain: null, steering_wheel: "left", color: "белый", owners_count: 1 + Math.floor(r() * 3),
      vin_masked: null, vat_included: null,
      price_history: drop
        ? [{ at: published, price: String(price + 80_000), change: "created" }, { at: new Date(now - 86_400_000).toISOString(), price: String(price), change: "price" }]
        : [{ at: published, price: String(price), change: "created" }],
      duplicates: [], last_seen_at: new Date(now - 3_600_000).toISOString(), status: "active", normalization: "exact",
      make_id: make.id, model_id: MODELS_BY_MAKE[make.id].find((m) => m.name === md)!.id,
      region_id: id("c", ri), city_id: id("d", ri), owner: false,
    });
  }
}

const LOCKED = ["price", "mileage", "city", "photos", "description", "source_url", "seller", "vin"];

function redact(c: Car, locked: boolean): ListingDetailT {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const { make_id, model_id, region_id, city_id, owner, ...rest } = c;
  const isLocked = locked && !owner;
  if (!isLocked) return { ...rest, is_mine: owner };
  return {
    ...rest, is_mine: false, locked: true, locked_fields: LOCKED, price: null, city: null, seller_type: null,
    mileage: c.mileage === null ? null : Math.round(c.mileage / 10_000) * 10_000, mileage_rounded: true,
    description: null, source_url: null, photos: [], price_history: [], duplicates: [],
  };
}

type F = Record<string, unknown> & { geo?: { mode?: string; region_ids?: string[]; city_id?: string } };

export function previewSearch(body: { filters?: F; sort?: string; limit?: number; cursor?: string | null }, locked: boolean): SearchOut {
  const f: F = body.filters ?? {};
  const mine = f.scope === "mine";
  const isLocked = locked && !mine;
  const inArr = (v: unknown, x: unknown) => !Array.isArray(v) || !v.length || v.includes(x);
  let list = CARS.filter((c) => c.owner === mine && c.status === "active")
    .filter((c) => inArr(f.make_ids, c.make_id) && inArr(f.model_ids, c.model_id))
    .filter((c) => (!f.year_from || (c.year ?? 0) >= Number(f.year_from)) && (!f.year_to || (c.year ?? 0) <= Number(f.year_to)))
    .filter((c) => inArr(f.transmissions, c.transmission) && inArr(f.seller_types, c.seller_type))
    .filter((c) => !f.fresh_hours || new Date(c.published_at).getTime() > now - Number(f.fresh_hours) * 3_600_000);
  if (!isLocked) {
    list = list
      .filter((c) => (!f.price_from || Number(c.price) >= Number(f.price_from)) && (!f.price_to || Number(c.price) <= Number(f.price_to)))
      .filter((c) => (!f.mileage_from || (c.mileage ?? 0) >= Number(f.mileage_from)) && (!f.mileage_to || (c.mileage ?? 0) <= Number(f.mileage_to)));
  }
  if (f.geo?.mode === "regions") list = list.filter((c) => inArr(f.geo?.region_ids, c.region_id));
  if (f.geo?.mode === "radius" && f.geo.city_id && !isLocked) {
    const region = CITY_LIST.find((c) => c.id === f.geo?.city_id)?.region_id;
    list = list.filter((c) => c.region_id === region);
  }
  const sort = isLocked && String(body.sort).startsWith("price") ? "published_desc" : body.sort ?? "published_desc";
  const key: Record<string, (c: Car) => number> = {
    published_desc: (c) => -new Date(c.published_at).getTime(),
    price_asc: (c) => Number(c.price),
    price_desc: (c) => -Number(c.price),
    year_desc: (c) => -(c.year ?? 0),
    mileage_asc: (c) => c.mileage ?? 9e9,
  };
  list.sort((a, b) => key[sort](a) - key[sort](b));
  const offset = Number(body.cursor ?? 0);
  const limit = body.limit ?? 24;
  const page = list.slice(offset, offset + limit);
  return {
    items: page.map((c) => redact(c, locked) as ListingCardT),
    next_cursor: offset + limit < list.length ? String(offset + limit) : null,
    total: list.length,
    locked_filters: isLocked ? ["price_from", "price_to", "mileage_from", "mileage_to", "geo.radius", "sort.price"] : [],
    demo_mode: true,
  };
}

export function previewListing(listingId: string, locked: boolean): ListingDetailT | undefined {
  const c = CARS.find((x) => x.id === listingId);
  return c && redact(c, locked);
}

export function addOwnCar(b: Record<string, unknown>): ListingDetailT {
  const make = MAKES.find((m) => m.name === b.make) ?? MAKES[0];
  const n = CARS.length;
  const city = CITY_LIST.find((c) => c.name.toLowerCase() === String(b.city ?? "").toLowerCase());
  const car: Car = {
    ...CARS[0], id: id("f", n), title: `${b.make} ${b.model}`, make: String(b.make), model: String(b.model), generation: null,
    year: Number(b.year), mileage: Number(b.mileage), price: String(b.price), city: city?.name ?? (b.city ? String(b.city) : null),
    region: city ? REGIONS[CITY_LIST.indexOf(city)][0] : null, transmission: (b.transmission as string) ?? null,
    is_demo: false, source: "Добавлено вручную", published_at: new Date().toISOString(), duplicate_status: "unique",
    description: null, price_history: [{ at: new Date().toISOString(), price: String(b.price), change: "created" }],
    seller_type: "unknown", make_id: make.id, model_id: "", region_id: "", city_id: city?.id ?? "", owner: true,
  };
  CARS.push(car);
  return redact(car, false);
}

export const ownCount = () => CARS.filter((c) => c.owner).length;
