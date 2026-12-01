export function Disclaimer() {
  return (
    <p className="text-xs leading-relaxed text-muted-foreground">
      Расчёты прибыли, рыночной стоимости, индекса привлекательности и ИИ-анализ фото носят
      информационно-аналитический характер и не являются гарантией доходности, юридической чистоты или
      технического состояния автомобиля.
    </p>
  );
}

/** Shown wherever demo (sandbox) listings appear. Used from stage 2. */
export function DemoBanner() {
  return (
    <div className="rounded-md bg-warning/20 px-3 py-2 text-center text-sm font-medium" role="status">
      Демонстрационные данные — объявления не настоящие
    </div>
  );
}
