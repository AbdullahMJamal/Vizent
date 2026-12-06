"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Home,
  Package,
  ShoppingCart,
  Wallet,
  CheckSquare,
  Settings,
  LogOut,
} from "lucide-react";
import { brand } from "@/lib/brand";
import { AssistantDock } from "@/components/AssistantDock";
import { useAuth } from "@/lib/auth";
import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";

const primary = [
  { href: "/", icon: Home, label: "Home" },
  { href: "/approvals", icon: CheckSquare, label: "Approvals" },
  { href: "/inventory", icon: Package, label: "Stock" },
  { href: "/purchasing", icon: ShoppingCart, label: "Orders" },
  { href: "/payables", icon: Wallet, label: "Money" },
];

const more = [
  { href: "/receiving", label: "Receiving & invoices" },
  { href: "/value-ledger", label: "Value Ledger" },
  { href: "/control-tower", label: "Control Tower" },
  { href: "/activity", label: "Activity" },
  { href: "/how", label: "How it works" },
  { href: "/roadmap", label: "Roadmap" },
  { href: "/settings", label: "Settings" },
];

function displayStoreName(name?: string | null, fallback?: string | null) {
  const raw = (name || fallback || "—").trim();
  return raw.toUpperCase();
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout, sessionError } = useAuth();
  const [pending, setPending] = useState(0);
  const isDemo = user?.workspace === "demo" || user?.store_id === "store-demo-lahore";
  const storeLabel = displayStoreName(user?.store_name, user?.store_id);

  useEffect(() => {
    apiGet<{ count: number }>("/api/approvals/inbox")
      .then((d) => setPending(d.count))
      .catch(() => setPending(0));
  }, [pathname]);

  return (
    <div className="min-h-screen text-[var(--color-text)]">
      <div className="mx-auto flex min-h-screen max-w-7xl">
        <aside className="hidden w-64 shrink-0 flex-col bg-[var(--color-navy)] p-4 text-white md:flex">
          <Link href="/" className="mb-6 block px-1">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/sidebar.svg" alt={brand.name} className="h-11 w-auto" />
            <p className="mt-1 text-[10px] text-white/50">You approve. Agents draft.</p>
          </Link>

          <nav aria-label="Main" className="flex flex-col gap-0.5">
            {primary.map((item) => {
              const active = pathname === item.href;
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center justify-between gap-2 rounded-lg px-3 py-2.5 text-sm transition ${
                    active
                      ? "bg-[var(--color-teal)] text-white"
                      : "text-white/70 hover:bg-white/10 hover:text-white"
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </span>
                  {item.href === "/approvals" && pending > 0 && (
                    <span
                      className={`rounded-full px-1.5 text-[10px] font-semibold ${
                        active ? "bg-white/25" : "bg-[var(--color-error)] text-white"
                      }`}
                    >
                      {pending}
                    </span>
                  )}
                </Link>
              );
            })}
          </nav>

          <div className="mt-6 px-1">
            <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-white/40">More</p>
            <div className="flex flex-col gap-0.5">
              {more.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded-md px-3 py-1.5 text-sm transition ${
                    pathname === item.href
                      ? "font-medium text-[var(--color-cyan)]"
                      : "text-white/55 hover:text-white"
                  }`}
                >
                  {item.label}
                </Link>
              ))}
            </div>
          </div>

          <div className="mt-auto border-t border-white/10 pt-4">
            <div className="mb-2 flex items-center gap-2 px-1">
              <span
                className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                  isDemo ? "bg-[var(--color-warning)]/25 text-[var(--color-warning)]" : "bg-[var(--color-cyan)]/20 text-[var(--color-cyan)]"
                }`}
              >
                {isDemo ? "Demo" : "Your store"}
              </span>
            </div>
            <p className="px-1 text-xs font-medium text-white">{user?.name}</p>
            <p className="px-1 text-[10px] tracking-wide text-white/60">{storeLabel}</p>
            <p className="px-1 text-[10px] text-white/45">
              {user?.role} · {user?.email}
            </p>
            <button
              type="button"
              onClick={() => void logout()}
              className="mt-2 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-white/70 hover:bg-white/10 hover:text-white"
            >
              <LogOut className="h-4 w-4" /> Sign out
            </button>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex items-center justify-between gap-2 border-b border-[var(--color-border)] bg-[var(--color-surface)]/95 px-3 py-2 md:hidden">
            <div className="flex min-w-0 items-center gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/brand/mark.svg" alt="" width={28} height={28} className="shrink-0" />
              <div className="min-w-0">
                <Link href="/" className="font-semibold text-[var(--color-navy)]">
                  {brand.name}
                </Link>
                <p className="truncate text-[10px] tracking-wide text-[var(--color-text-subtle)]">{storeLabel}</p>
              </div>
            </div>
            <nav className="flex gap-1">
              {primary.map((item) => {
                const Icon = item.icon;
                return (
                  <Link key={item.href} href={item.href} className="relative rounded-md p-2" aria-label={item.label}>
                    <Icon className="h-5 w-5 text-[var(--color-text-muted)]" />
                    {item.href === "/approvals" && pending > 0 && (
                      <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-[var(--color-error)]" />
                    )}
                  </Link>
                );
              })}
              <Link href="/settings" className="rounded-md p-2" aria-label="Settings">
                <Settings className="h-5 w-5 text-[var(--color-text-muted)]" />
              </Link>
            </nav>
          </header>

          {sessionError && (
            <div className="border-b border-[var(--color-warning)]/40 bg-amber-50 px-4 py-2 text-sm text-[var(--color-warning)]">
              {sessionError}
            </div>
          )}
          {isDemo && (
            <div className="border-b border-[var(--color-border)] bg-[var(--color-navy)]/[0.04] px-4 py-2 text-sm text-[var(--color-text-muted)]">
              <strong className="text-[var(--color-navy)]">Demo:</strong> Gulberg sample — follow the walkthrough on Home
              (Stock → Approvals → Receiving → Ledger → Assistant). Sign out for your own store.
            </div>
          )}

          <main className="flex-1 p-4 pb-28 md:p-8 md:pb-10">{children}</main>
        </div>
      </div>
      <AssistantDock />
    </div>
  );
}
