"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, Menu, X } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useRef, useState } from "react";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useMe, useSetMe } from "@/hooks/use-me";
import { apiPatch, apiPost, type User } from "@/lib/api/client";
import { NAV, type NavItem } from "@/lib/nav";
import { cn } from "@/lib/utils";

function NavLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  const pathname = usePathname();
  const active = pathname === item.href || pathname.startsWith(item.href + "/");
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
        active ? "bg-accent font-medium text-accent-foreground" : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
      )}
    >
      <Icon className="size-4 shrink-0" aria-hidden />
      <span className="flex-1">{item.label}</span>
      {item.stage && (
        <Badge variant="secondary" className="px-1.5 text-[10px]">
          этап {item.stage}
        </Badge>
      )}
    </Link>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { data: me, error, isPending } = useMe();
  const setMe = useSetMe();
  const { setTheme } = useTheme();
  const [menuOpen, setMenuOpen] = useState(false);
  const themeSynced = useRef(false);

  useEffect(() => {
    if (error?.status === 401) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [error, pathname, router]);

  // Apply the theme saved in the profile once per load.
  useEffect(() => {
    if (me && !themeSynced.current) {
      themeSynced.current = true;
      setTheme(me.settings.theme ?? "system");
    }
  }, [me, setTheme]);

  useEffect(() => setMenuOpen(false), [pathname]);

  async function logout() {
    await apiPost("/auth/logout").catch(() => undefined);
    setMe(undefined);
    router.replace("/login");
  }

  async function saveTheme(theme: "light" | "dark" | "system") {
    const user = await apiPatch<User>("/users/me/settings", { theme }).catch(() => undefined);
    if (user) setMe(user);
  }

  if (isPending || !me) {
    return (
      <div className="grid min-h-dvh place-items-center text-sm text-muted-foreground" aria-busy="true">
        {error && error.status !== 401 ? error.message : "Загрузка…"}
      </div>
    );
  }

  const nav = (onNavigate?: () => void) => (
    <nav className="flex flex-col gap-0.5" aria-label="Разделы">
      {NAV.map((item) => (
        <NavLink key={item.href} item={item} onNavigate={onNavigate} />
      ))}
    </nav>
  );

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[260px_1fr]">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-dvh flex-col border-r bg-card px-3 py-4 lg:flex">
        <Logo href="/dashboard" className="px-3 pb-6" />
        <div className="flex-1 overflow-y-auto">{nav()}</div>
        <div className="mt-4 space-y-2 border-t pt-4">
          <div className="truncate px-3 text-sm">
            <div className="truncate font-medium">{me.full_name || me.email}</div>
            {me.full_name && <div className="truncate text-xs text-muted-foreground">{me.email}</div>}
          </div>
          <div className="flex items-center justify-between px-1">
            <ThemeToggle onChange={saveTheme} />
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut /> Выйти
            </Button>
          </div>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-background/90 px-4 py-2 backdrop-blur lg:hidden">
        <Logo href="/dashboard" />
        <div className="flex items-center">
          <ThemeToggle onChange={saveTheme} />
          <Button variant="ghost" size="icon" aria-label="Меню" onClick={() => setMenuOpen(true)} data-testid="mobile-menu">
            <Menu />
          </Button>
        </div>
      </header>

      {/* Mobile slide-over menu */}
      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Меню">
          <button className="absolute inset-0 bg-black/40" aria-label="Закрыть меню" onClick={() => setMenuOpen(false)} />
          <div className="absolute inset-y-0 right-0 flex w-[min(85vw,320px)] flex-col bg-card p-4 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <span className="truncate text-sm font-medium">{me.email}</span>
              <Button variant="ghost" size="icon" aria-label="Закрыть меню" onClick={() => setMenuOpen(false)}>
                <X />
              </Button>
            </div>
            <div className="flex-1 overflow-y-auto">{nav(() => setMenuOpen(false))}</div>
            <Button variant="outline" onClick={logout} className="mt-4">
              <LogOut /> Выйти
            </Button>
          </div>
        </div>
      )}

      <main className="min-w-0 px-4 pb-24 pt-4 sm:px-6 lg:px-10 lg:pb-10 lg:pt-8">{children}</main>

      {/* Mobile bottom navigation */}
      <nav
        className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t bg-card pb-[env(safe-area-inset-bottom)] lg:hidden"
        aria-label="Быстрая навигация"
      >
        {NAV.filter((i) => i.mobile).map((item) => {
          const active = pathname === item.href || pathname.startsWith(item.href + "/");
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn("flex flex-col items-center gap-1 py-2 text-[11px]", active ? "text-primary" : "text-muted-foreground")}
            >
              <Icon className="size-5" aria-hidden />
              {item.label.split(" ")[0]}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
