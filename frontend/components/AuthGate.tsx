"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { getToken, useAuth } from "@/lib/auth";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { user, ready, sessionError } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const isLogin = pathname === "/login";
  const hasToken = typeof window !== "undefined" && !!getToken();

  useEffect(() => {
    if (!ready) return;
    // Soft network failure with a token: stay put, do not bounce to login
    if (!user && !isLogin && !(hasToken && sessionError)) {
      router.replace("/login");
    }
    if (user && isLogin) router.replace("/");
  }, [ready, user, isLogin, router, hasToken, sessionError]);

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--color-text-muted)]">
        Loading VIZENT…
      </div>
    );
  }

  if (!user && !isLogin) {
    if (hasToken && sessionError) {
      return (
        <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center">
          <p className="text-sm text-[var(--color-text-muted)]">{sessionError}</p>
          <button
            type="button"
            className="rounded-lg bg-[var(--color-navy)] px-4 py-2 text-sm text-white"
            onClick={() => window.location.reload()}
          >
            Retry
          </button>
        </div>
      );
    }
    return null;
  }
  return <>{children}</>;
}
