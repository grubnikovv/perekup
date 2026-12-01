"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

type Theme = "light" | "dark";

/** Apply the theme class right away (inside a view transition the DOM must change synchronously). */
function applyThemeClass(theme: Theme) {
  const root = document.documentElement;
  root.classList.toggle("dark", theme === "dark");
  root.classList.toggle("light", theme === "light");
  root.style.colorScheme = theme;
}

/**
 * iOS-style glass switch: tap anywhere on the pill. The thumb slides with a spring, the icon inside
 * rotates sun → moon, and the page cross-fades between themes (View Transitions API where supported).
 * Until the user picks a theme, the site follows the device; "as in system" lives on the settings page.
 */
export function ThemeToggle({ onChange }: { onChange?: (theme: Theme) => void }) {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const isDark = mounted && resolvedTheme === "dark";

  function toggle() {
    const next: Theme = isDark ? "light" : "dark";
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const commit = () => {
      applyThemeClass(next);
      setTheme(next);
    };
    if (!reduceMotion && typeof document.startViewTransition === "function") {
      document.startViewTransition(commit);
    } else {
      commit();
    }
    onChange?.(next);
  }

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label="Тёмная тема"
      title={isDark ? "Включить светлую тему" : "Включить тёмную тему"}
      data-testid="theme-toggle"
      onClick={toggle}
      className="glass-subtle group relative inline-flex h-9 w-[68px] shrink-0 items-center rounded-full p-0.5 transition-[background-color] duration-300 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-ring"
    >
      {/* Faint icons on the track */}
      <Sun
        className={cn(
          "absolute left-2.5 size-3.5 text-muted-foreground transition-opacity duration-300",
          isDark ? "opacity-60" : "opacity-0",
        )}
        aria-hidden
      />
      <Moon
        className={cn(
          "absolute right-2.5 size-3.5 text-muted-foreground transition-opacity duration-300",
          isDark ? "opacity-0" : "opacity-60",
        )}
        aria-hidden
      />

      {/* Sliding thumb */}
      <span
        className={cn(
          "relative grid size-8 place-items-center rounded-full bg-glass-strong shadow-[0_3px_10px_-2px_oklch(0_0_0/0.3),inset_0_1px_0_oklch(1_0_0/0.6)] ring-1 ring-glass-border",
          "transition-transform duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)] group-active:scale-95",
          isDark ? "translate-x-8" : "translate-x-0",
        )}
        aria-hidden
      >
        <Sun
          className={cn(
            "absolute size-4 text-warning transition-[opacity,transform] duration-500",
            isDark ? "rotate-90 scale-50 opacity-0" : "rotate-0 scale-100 opacity-100",
          )}
        />
        <Moon
          className={cn(
            "absolute size-4 text-primary transition-[opacity,transform] duration-500",
            isDark ? "rotate-0 scale-100 opacity-100" : "-rotate-90 scale-50 opacity-0",
          )}
        />
      </span>
    </button>
  );
}
