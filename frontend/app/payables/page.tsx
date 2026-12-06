"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiGet, apiPost } from "@/lib/api";

type Payable = {
  id: string;
  supplier_id: string;
  amount: number;
  due_date: string;
  status: string;
  overdue?: boolean;
};

export default function PayablesPage() {
  const [items, setItems] = useState<Payable[]>([]);
  const [msg, setMsg] = useState("");

  async function refresh() {
    const d = await apiGet<{ items: Payable[]; plan: Payable[] }>("/api/payables");
    setItems(d.plan.length ? d.plan : d.items);
  }

  useEffect(() => {
    refresh().catch((e) => setMsg(e.message));
  }, []);

  async function pay(id: string) {
    try {
      await apiPost(`/api/payables/${id}/pay`, { decided_by: "owner" });
      setMsg(`Payment recorded for ${id}`);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Failed");
    }
  }

  return (
    <AppShell>
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Payables</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Weekly plan by due date — recording payment needs approval.</p>
        {msg && <p className="text-sm text-[var(--color-info)]">{msg}</p>}
        <div className="space-y-2">
          {items.map((p) => (
            <article
              key={p.id}
              className={`flex flex-wrap items-center justify-between gap-3 border bg-[var(--color-surface)] p-3 ${
                p.overdue ? "border-[var(--color-error)]" : "border-[var(--color-border)]"
              }`}
            >
              <div>
                <p className="font-mono text-sm">{p.id}</p>
                <p className="text-sm text-[var(--color-text-muted)]">{p.supplier_id}</p>
              </div>
              <div className="text-end">
                <p className="tabular-nums font-semibold">Rs {p.amount.toLocaleString()}</p>
                <p className="text-xs">Due {p.due_date}</p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={p.overdue ? "overdue" : p.status} />
                {p.status === "open" && (
                  <button
                    type="button"
                    onClick={() => void pay(p.id)}
                    className="bg-[var(--color-navy)] px-3 py-1.5 text-xs text-white"
                  >
                    Approve payment
                  </button>
                )}
              </div>
            </article>
          ))}
          {items.length === 0 && (
            <div className="vizent-panel rounded-xl p-4 text-sm text-[var(--color-text-muted)]">
              <p className="font-medium text-[var(--color-navy)]">No payables in this store</p>
              <p className="mt-1">
                Payables appear after you approve a receipt. Start on{" "}
                <Link href="/purchasing" className="font-semibold text-[var(--color-teal)] underline">
                  Orders
                </Link>
                , then{" "}
                <Link href="/receiving" className="font-semibold text-[var(--color-teal)] underline">
                  Receiving
                </Link>
                . Or open View demo store for sample money due.
              </p>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
