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
    <div className="rounded-2xl bg-warning/20 px-4 py-2 text-center text-sm font-medium ring-1 ring-inset ring-warning/40 backdrop-blur-md" role="status">
      Демонстрационные данные — объявления не настоящие
    </div>
  );
}

/** Shown on every page of the static GitHub Pages build (no backend). */
export function PreviewBanner() {
  return (
    <div className="relative z-50 bg-warning/90 px-4 py-1.5 text-center text-xs font-medium text-black backdrop-blur-md">
      Предпросмотр дизайна — сервер не подключён, все данные ненастоящие
    </div>
  );
}
