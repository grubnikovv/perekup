import {
  Bell,
  Bookmark,
  Calculator,
  Gavel,
  Gem,
  Handshake,
  LayoutDashboard,
  Search,
  Settings,
  ShieldCheck,
  Star,
  Users,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Development stage that delivers the section (ТЗ §22). Undefined = works now. */
  stage?: number;
  description?: string;
  /** Plan feature required; the menu shows the plan name when the user lacks it. */
  requires?: { feature: string; plan: string };
  /** Visible only to administrators. */
  adminOnly?: boolean;
  /** Shown in the mobile bottom bar when set. */
  mobile?: string;
};

export const NAV: NavItem[] = [
  { href: "/dashboard", label: "Главная", icon: LayoutDashboard, mobile: "Главная" },
  {
    href: "/search", label: "Поиск авто", icon: Search, stage: 2, mobile: "Поиск",
    description: "Поиск по всем подключённым источникам с фильтрами, радиусом от города и сортировкой по выгоде.",
  },
  {
    href: "/auctions", label: "Торги", icon: Gavel, stage: 7, mobile: "Торги",
    description: "Лоты торгов (в т.ч. ГИС Торги), график снижения цены и калькулятор максимальной ставки.",
  },
  {
    href: "/saved-searches", label: "Сохранённые поиски", icon: Bookmark, stage: 6,
    description: "Профили поиска с автоматическим мониторингом и уведомлениями.",
  },
  {
    href: "/favorites", label: "Избранное", icon: Star, stage: 8,
    description: "Избранные и отслеживаемые объявления, статусы и заметки.",
  },
  {
    href: "/notifications", label: "Уведомления", icon: Bell, stage: 6,
    description: "Лента уведомлений и привязка Telegram-бота.",
  },
  {
    href: "/deals", label: "Мои сделки", icon: Handshake, stage: 8, mobile: "Сделки",
    description: "Учёт купленных и проданных машин, фактические расходы и прибыль, план против факта.",
  },
  {
    href: "/cost-profiles", label: "Профили расходов", icon: Calculator, stage: 3,
    description: "Ваши типовые расходы на ремонт, перегон, оформление и подготовку для расчёта прибыли.",
  },
  { href: "/team", label: "Команда", icon: Users, requires: { feature: "teams", plan: "Бизнес" } },
  { href: "/plans", label: "Тарифы", icon: Gem },
  { href: "/settings", label: "Настройки", icon: Settings },
  { href: "/admin", label: "Админка", icon: ShieldCheck, adminOnly: true },
];
