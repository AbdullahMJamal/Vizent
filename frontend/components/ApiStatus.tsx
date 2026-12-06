"use client";

import { useEffect, useState } from "react";
import { XCircle, Loader2 } from "lucide-react";
import { apiGet } from "@/lib/api";

type Health = {
  status: string;
  service?: string;
};

/** Error-only status. Healthy API stays silent — no “Google Cloud connected” strip. */
export function ApiStatus() {
  const [state, setState] = useState<"loading" | "ok" | "error">("loading");
  const [detail, setDetail] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    async function check() {
      try {
        await apiGet<Health>("/health");
        if (!cancelled) setState("ok");
      } catch (err) {
        if (!cancelled) {
          setState("error");
          setDetail(err instanceof Error ? err.message : "unreachable");
        }
      }
    }
    void check();
    return () => {
      cancelled = true;
    };
  }, []);

  if (state === "ok") return null;

  if (state === "loading") {
    return (
      <div
        className="flex items-center gap-2 text-xs text-[var(--color-text-subtle)]"
        role="status"
        aria-live="polite"
      >
        <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--color-teal)]" aria-hidden />
        <span>Connecting…</span>
      </div>
    );
  }

  return (
    <div
      className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--color-error)]/30 bg-red-50 px-4 py-3 text-sm text-[var(--color-error)]"
      role="alert"
    >
      <XCircle className="h-5 w-5 shrink-0" aria-hidden />
      <span className="flex-1">
        Can’t reach the API <span className="text-[var(--color-text-subtle)]">({detail})</span>
      </span>
      <button
        type="button"
        className="rounded-lg border border-[var(--color-error)]/40 px-3 py-1 text-xs font-semibold"
        onClick={() => window.location.reload()}
      >
        Retry
      </button>
    </div>
  );
}
