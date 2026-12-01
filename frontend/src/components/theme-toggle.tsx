"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";

const order = ["light", "dark", "system"] as const;
const labels = { light: "Светлая тема", dark: "Тёмная тема", system: "Как в системе" };

/** Cycles light → dark → system. Persisting to the profile happens via onChange. */
export function ThemeToggle({ onChange }: { onChange?: (theme: (typeof order)[number]) => void }) {
  const { theme = "system", setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const current = (order as readonly string[]).includes(theme) ? (theme as (typeof order)[number]) : "system";
  const Icon = !mounted ? Monitor : current === "light" ? Sun : current === "dark" ? Moon : Monitor;
  const next = order[(order.indexOf(current) + 1) % order.length];
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={mounted ? `${labels[current]}. Переключить` : "Тема"}
      title={mounted ? labels[current] : undefined}
      data-testid="theme-toggle"
      onClick={() => {
        setTheme(next);
        onChange?.(next);
      }}
    >
      <Icon className="transition-transform duration-300 hover:rotate-12" />
    </Button>
  );
}
