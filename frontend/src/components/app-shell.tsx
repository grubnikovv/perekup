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
import { hasFeature, useEntitlements } from "@/hooks/use-entitlements";
import { useMe, useSetMe } from "@/hooks/use-me";
import { apiPatch, apiPost, type User } from "@/lib/api/client";
import { NAV, type NavItem } from "@/lib/nav";
import { cn } from "@/lib/utils";

function NavLink({ item, onNavigate, locked }: { item: NavItem; onNavigate?: () => void; locked?: boolean }) {
  const pathname = usePathname();
  const active = pathname === item.href || pathname.startsWith(item.href + "/");
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center gap-3 rounded-2xl px-3 py-2.5 text-sm transition-[background-color,color,box-shadow] duration-200",
        active
          ? "glass-strong font-semibold text-foreground"
          : "border border-transparent text-muted-foreground hover:bg-glass-hover hover:text-foreground",
      )}
    >
      <Icon className={cn("size-[18px] shrink-0", active && "text-primary")} aria-hidden />
      <span className="flex-1">{item.label}</span>
      {item.stage ? (
        <Badge variant="secondary" className="px-1.5 text-[10px]">
          этап {item.stage}
        </Badge>
      ) : locked && item.requires ? (
        <Badge className="px-1.5 text-[10px]">{item.requires.plan}</Badge>
      ) : null}
    </Link>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { data: me, error, isPending } = useMe();
  const { data: ent } = useEntitlements();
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
      <div className="grid min-h-dvh place-items-center" aria-busy="true">
        <div className="glass rounded-2xl px-5 py-3 text-sm text-muted-foreground">
          {error && error.status !== 401 ? error.message : "Загрузка…"}
        </div>
      </div>
    );
  }

  const nav = (onNavigate?: () => void) => (
    <nav className="flex flex-col gap-0.5" aria-label="Разделы">
      {NAV.filter((item) => !item.adminOnly || me.role === "admin").map((item) => (
        <NavLink
          key={item.href}
          item={item}
          onNavigate={onNavigate}
          locked={!!ent && !!item.requires && !hasFeature(ent, item.requires.feature)}
        />
      ))}
    </nav>
  );

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[288px_1fr]">
      {/* Desktop: floating glass sidebar */}
      <aside className="sticky top-0 hidden h-dvh p-3 lg:block">
        <div className="glass flex h-full flex-col rounded-3xl px-3 py-5">
          <Logo href="/dashboard" className="px-3 pb-6" />
          <div className="-mx-1 flex-1 overflow-y-auto px-1">{nav()}</div>
          <div className="glass-subtle mt-4 rounded-2xl p-3">
            <div className="flex items-center gap-3">
              <Avatar name={me.full_name || "П"} />
              <div className="min-w-0 flex-1 text-sm">
                <div className="truncate font-semibold">{me.full_name || `Пользователь ${me.public_id}`}</div>
                <div className="truncate text-xs text-muted-foreground">ID {me.public_id}</div>
              </div>
            </div>
            <div className="mt-3 flex items-center justify-between">
              <ThemeToggle onChange={saveTheme} />
              <Button variant="ghost" size="sm" onClick={logout}>
                <LogOut /> Выйти
              </Button>
            </div>
          </div>
        </div>
      </aside>

      {/* Mobile: floating top bar */}
      <header className="sticky top-0 z-30 px-3 pt-[max(0.5rem,env(safe-area-inset-top))] lg:hidden">
        <div className="glass-strong flex items-center justify-between rounded-2xl py-1.5 pl-3 pr-1.5">
          <Logo href="/dashboard" />
          <div className="flex items-center">
            <ThemeToggle onChange={saveTheme} />
            <Button variant="ghost" size="icon" aria-label="Меню" onClick={() => setMenuOpen(true)} data-testid="mobile-menu">
              <Menu />
            </Button>
          </div>
        </div>
      </header>

      {/* Mobile: glass sheet menu */}
      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Меню">
          <button
            className="absolute inset-0 bg-black/25 backdrop-blur-[2px]"
            aria-label="Закрыть меню"
            onClick={() => setMenuOpen(false)}
          />
          <div className="glass-strong absolute inset-y-3 right-3 flex w-[min(86vw,330px)] flex-col rounded-3xl p-4">
            <div className="mb-4 flex items-center gap-3">
              <Avatar name={me.full_name || "П"} />
              <div className="min-w-0 flex-1 text-sm">
                <div className="truncate font-semibold">{me.full_name || `Пользователь ${me.public_id}`}</div>
                <div className="truncate text-xs text-muted-foreground">ID {me.public_id}</div>
              </div>
              <Button variant="ghost" size="icon" aria-label="Закрыть меню" onClick={() => setMenuOpen(false)}>
                <X />
              </Button>
            </div>
            <div className="-mx-1 flex-1 overflow-y-auto px-1">{nav(() => setMenuOpen(false))}</div>
            <Button variant="outline" onClick={logout} className="mt-4">
              <LogOut /> Выйти
            </Button>
          </div>
        </div>
      )}

      <main className="min-w-0 px-4 pb-32 pt-5 sm:px-6 lg:px-8 lg:pb-10 lg:pt-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>

      {/* Mobile: floating tab bar */}
      <nav
        className="glass-strong fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-30 grid grid-cols-4 gap-1 rounded-[28px] p-1.5 lg:hidden"
        aria-label="Быстрая навигация"
      >
        {NAV.filter((i) => i.mobile).map((item) => {
          const active = pathname === item.href || pathname.startsWith(item.href + "/");
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex flex-col items-center gap-0.5 rounded-[22px] py-2 text-[11px] font-medium transition-colors duration-200",
                active ? "bg-primary/12 text-primary" : "text-muted-foreground active:bg-glass-hover",
              )}
            >
              <Icon className="size-[22px]" aria-hidden />
              {item.mobile}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}

function Avatar({ name }: { name: string }) {
  const letter = name.trim().charAt(0).toUpperCase() || "?";
  return (
    <span
      className="grid size-10 shrink-0 place-items-center rounded-full bg-[linear-gradient(145deg,var(--blob-1),var(--blob-2))] text-sm font-semibold text-foreground ring-1 ring-glass-border"
      aria-hidden
    >
      {letter}
    </span>
  );
}
