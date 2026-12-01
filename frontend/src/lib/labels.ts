export const TRANSMISSION: Record<string, string> = { automatic: "Автомат", manual: "Механика", robot: "Робот", cvt: "Вариатор" };
export const ENGINE: Record<string, string> = { petrol: "Бензин", diesel: "Дизель", hybrid: "Гибрид", electric: "Электро", lpg: "Газ" };
export const DRIVETRAIN: Record<string, string> = { fwd: "Передний", rwd: "Задний", awd: "Полный" };
export const BODY: Record<string, string> = {
  sedan: "Седан", hatchback: "Хэтчбек", liftback: "Лифтбек", wagon: "Универсал", suv: "Внедорожник",
  minivan: "Минивэн", coupe: "Купе", pickup: "Пикап", van: "Фургон",
};
export const SELLER: Record<string, string> = {
  owner: "Собственник", probable_reseller: "Вероятно перекупщик", dealer: "Автосалон", legal_entity: "Юрлицо",
  leasing: "Лизинг", auction: "Торги", unknown: "Не указан",
};
export const CONDITION: Record<string, string> = {
  no_damage: "Без повреждений", cosmetic: "Косметика", accident: "После ДТП", needs_repair: "Требует ремонта",
  unknown: "Состояние неизвестно",
};
export const STEERING: Record<string, string> = { left: "Левый", right: "Правый" };

export const rub = (v: string | number | null | undefined) =>
  v === null || v === undefined ? "—" : `${Math.round(Number(v)).toLocaleString("ru-RU")} ₽`;
export const km = (v: number | null | undefined, rounded = false) =>
  v === null || v === undefined ? "пробег не указан" : `${rounded ? "~" : ""}${v.toLocaleString("ru-RU")} км`;

export function ago(iso: string): string {
  const h = Math.max(0, (Date.now() - new Date(iso).getTime()) / 3_600_000);
  if (h < 1) return "только что";
  if (h < 24) return `${Math.floor(h)} ч назад`;
  const d = Math.floor(h / 24);
  return d === 1 ? "вчера" : `${d} дн назад`;
}
