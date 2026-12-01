"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

type Theme = "light" | "dark";

const OPTIONS: { value: Theme; label: string; icon: typeof Sun }[] = [
  { value: "light", label: "Светлая тема", icon: Sun },
  { value: "dark", label: "Тёмная тема", icon: Moon },
];

/**
 * Two-segment glass switch (sun / moon). Until the user picks one, the site follows the device theme
 * and the matching segment is highlighted. "As in system" stays available on the settings page.
 */
export function ThemeToggle({ onChange }: { onChange?: (theme: Theme) => void }) {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const active = mounted ? (resolvedTheme as Theme | undefined) : undefined;

  return (
    <div
      role="group"
      aria-label="Тема оформления"
      data-testid="theme-toggle"
      className="glass-subtle relative inline-flex h-9 items-center rounded-full p-0.5"
    >
      {OPTIONS.map(({ value, label, icon: Icon }) => {
        const selected = active === value;
        return (
          <button
            key={value}
            type="button"
            aria-label={label}
            aria-pressed={selected}
            title={label}
            onClick={() => {
              setTheme(value);
              onChange?.(value);
            }}
            className={cn(
              "grid h-8 w-9 place-items-center rounded-full transition-[background-color,color,box-shadow] duration-200 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-ring",
              selected
                ? "bg-glass-strong text-foreground shadow-[0_2px_8px_-2px_oklch(0_0_0/0.25)] ring-1 ring-glass-border"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon className={cn("size-4", selected && value === "light" && "text-warning", selected && value === "dark" && "text-primary")} aria-hidden />
          </button>
        );
      })}
    </div>
  );
}
