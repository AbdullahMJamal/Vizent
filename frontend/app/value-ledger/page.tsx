"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { Flash } from "@/components/Flash";
import { apiGet } from "@/lib/api";

type Entry = {
  id: string;
  kind: string;
  amount_pkr: number;
  explanation?: string;
  source_refs?: Record<string, string>;
  created_at?: string;
};

type Snapshot = {
  total_pkr_caught: number;
  by_kind: Record<string, number>;
  entries: Entry[];
  assumptions: { minutes_per_invoice: number; time_saved_minutes_estimate: number; label: string };
  stockouts_acted: number;
  overcharge_and_claims_pkr: number;
  is_demo?: boolean;
  empty?: boolean;
};

export default function ValueLedgerPage() {
  const [data, setData] = useState<Snapshot | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiGet<Snapshot>("/api/value-ledger")
      .then(setData)
      .catch((e) => setErr(e instanceof Error ? e.message : "Could not load ledger"));
  }, []);

  return (
    <AppShell>
      <div className="space-y-6 vizent-rise">
        <div>
          <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Value Ledger</h1>
          <p className="text-sm text-[var(--color-text-muted)]">
            Real PKR caught from invoice exceptions, claims, and restock actions — each row links to source records.
          </p>
        </div>
        {err && <Flash message={err} tone="error" />}

        {data && (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="vizent-panel rounded-xl p-4">
                <p className="text-xs text-[var(--color-text-subtle)]">Total PKR caught</p>
                <p className="mt-1 text-3xl font-semibold tabular-nums text-[var(--color-teal)]">
                  Rs {Math.round(data.total_pkr_caught).toLocaleString()}
                </p>
              </div>
              <div className="vizent-panel rounded-xl p-4">
                <p className="text-xs text-[var(--color-text-subtle)]">Overcharges + claims</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums">
                  Rs {Math.round(data.overcharge_and_claims_pkr).toLocaleString()}
                </p>
              </div>
              <div className="vizent-panel rounded-xl p-4">
                <p className="text-xs text-[var(--color-text-subtle)]">Stockouts → approved POs</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums">{data.stockouts_acted}</p>
              </div>
            </div>

            <p className="text-xs text-[var(--color-text-subtle)]">
              {data.assumptions.label}: ~{data.assumptions.time_saved_minutes_estimate} minutes (
              {data.assumptions.minutes_per_invoice} min/invoice assumption).
            </p>

            <section className="space-y-2">
              <h2 className="text-lg font-semibold">Entries</h2>
              {(data.entries || []).length === 0 && (
                <p className="vizent-panel rounded-xl p-4 text-sm text-[var(--color-text-muted)]">
                  No savings booked for this store yet.
                  {data.is_demo ? (
                    <>
                      {" "}
                      Run the planted invoice match → draft claim / approve receipt on{" "}
                      <Link href="/receiving" className="text-[var(--color-teal)] underline">
                        Receiving
                      </Link>
                      .
                    </>
                  ) : (
                    <>
                      {" "}
                      Path:{" "}
                      <Link href="/purchasing" className="text-[var(--color-teal)] underline">
                        Orders
                      </Link>{" "}
                      → send PO →{" "}
                      <Link href="/receiving" className="text-[var(--color-teal)] underline">
                        Receiving
                      </Link>{" "}
                      match / claim / approve.
                    </>
                  )}
                </p>
              )}
              {(data.entries || []).map((e) => (
                <article key={e.id} className="vizent-panel rounded-xl p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-medium text-[var(--color-navy)]">{e.kind.replaceAll("_", " ")}</p>
                      <p className="mt-1 text-sm text-[var(--color-text-muted)]">{e.explanation}</p>
                      <p className="mt-1 text-xs text-[var(--color-text-subtle)]">
                        {Object.entries(e.source_refs || {})
                          .map(([k, v]) => `${k}: ${v}`)
                          .join(" · ")}
                      </p>
                    </div>
                    <p className="tabular-nums text-lg font-semibold text-[var(--color-teal)]">
                      Rs {Math.round(e.amount_pkr).toLocaleString()}
                    </p>
                  </div>
                </article>
              ))}
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}
