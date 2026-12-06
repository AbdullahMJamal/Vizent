"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiGet, apiPost } from "@/lib/api";

type Ex = {
  id: string;
  type: string;
  severity: string;
  explanation: string;
  recommended_action: string;
  status: string;
  entity_refs?: Record<string, string>;
  detected_at?: string;
};

type Strip = Record<string, number>;

export default function ControlTowerPage() {
  const [strip, setStrip] = useState<Strip | null>(null);
  const [exceptions, setExceptions] = useState<Ex[]>([]);
  const [msg, setMsg] = useState("");

  async function refresh() {
    const d = await apiGet<{ strip: Strip; exceptions: Ex[] }>("/api/control-tower");
    setStrip(d.strip);
    setExceptions(d.exceptions);
  }

  useEffect(() => {
    refresh().catch((e) => setMsg(e.message));
  }, []);

  async function runVerifier() {
    setMsg("Verifier running…");
    try {
      const res = await apiPost<{ count: number }>("/api/verifier/run");
      setMsg(`Verifier created ${res.count} exception(s).`);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Failed");
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Control Tower</h1>
            <p className="text-sm text-[var(--color-text-muted)]">Business health and exceptions with real next actions.</p>
          </div>
          <button type="button" onClick={() => void runVerifier()} className="bg-[var(--color-teal)] px-4 py-2 text-sm text-white">
            Run Verifier
          </button>
        </div>
        {msg && <p className="text-sm text-[var(--color-info)]">{msg}</p>}

        {strip && (
          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {Object.entries(strip).map(([k, v]) => (
              <div key={k} className="border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
                <p className="text-[10px] uppercase tracking-wide text-[var(--color-text-subtle)]">{k.replaceAll("_", " ")}</p>
                <p className="mt-1 text-lg font-semibold tabular-nums text-[var(--color-navy)]">
                  {typeof v === "number" && k.includes("value") ? `Rs ${v.toLocaleString()}` : v}
                </p>
              </div>
            ))}
          </div>
        )}

        <section className="space-y-2">
          <h2 className="text-lg font-semibold">Exceptions</h2>
          {exceptions.map((ex) => (
            <article key={ex.id} className="border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold">{ex.type}</p>
                <StatusBadge status={ex.severity} />
              </div>
              <p className="mt-1 text-sm">{ex.explanation}</p>
              <p className="mt-1 text-xs text-[var(--color-text-muted)]">Recommended: {ex.recommended_action}</p>
              <div className="mt-2 flex flex-wrap gap-2 text-xs">
                {ex.entity_refs?.invoice_id && (
                  <Link href="/receiving" className="text-[var(--color-info)] underline">
                    Open invoice {ex.entity_refs.invoice_id}
                  </Link>
                )}
                {ex.entity_refs?.po_id && (
                  <Link href="/purchasing" className="text-[var(--color-info)] underline">
                    Open PO {ex.entity_refs.po_id}
                  </Link>
                )}
                {ex.entity_refs?.payable_id && (
                  <Link href="/payables" className="text-[var(--color-info)] underline">
                    Open payable {ex.entity_refs.payable_id}
                  </Link>
                )}
                {ex.entity_refs?.product_id && (
                  <Link href="/inventory" className="text-[var(--color-info)] underline">
                    Open inventory
                  </Link>
                )}
              </div>
            </article>
          ))}
          {exceptions.length === 0 && (
            <p className="text-sm text-[var(--color-text-muted)]">
              No open exceptions. Run Verifier anytime, or start with{" "}
              <Link href="/purchasing" className="text-[var(--color-teal)] underline">
                Orders
              </Link>{" "}
              →{" "}
              <Link href="/receiving" className="text-[var(--color-teal)] underline">
                Receiving
              </Link>{" "}
              if this store is new.
            </p>
          )}
        </section>
      </div>
    </AppShell>
  );
}
