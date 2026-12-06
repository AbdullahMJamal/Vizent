"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { Flash, toneFromMessage } from "@/components/Flash";
import { SendOrderPanel } from "@/components/SendOrderPanel";
import { apiGet, apiPost } from "@/lib/api";

type Inbox = {
  count: number;
  purchase_orders: { id: string; supplier_name?: string; totals?: number; status: string; reasoning?: string[] }[];
  invoices: { id: string; status: string; po_id?: string }[];
  overdue_payables: { id: string; supplier_id: string; amount: number; due_date: string }[];
};

export default function ApprovalsPage() {
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [editingPo, setEditingPo] = useState<string | null>(null);

  async function refresh() {
    const d = await apiGet<Inbox>("/api/approvals/inbox");
    setInbox(d);
  }

  useEffect(() => {
    refresh().catch((e) => setMsg(e instanceof Error ? e.message : "Could not load approvals"));
  }, []);

  async function payPayable(id: string) {
    setBusy(true);
    setMsg("");
    try {
      await apiPost(`/api/payables/${id}/pay`, { decided_by: "owner" });
      setMsg(`Payment recorded for ${id}`);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Payment failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6 vizent-rise">
        <div>
          <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Your approvals</h1>
          <p className="text-sm text-[var(--color-text-muted)]">
            Agents draft. Edit quantities, WhatsApp number, and message — then approve. Nothing commits until you do.
          </p>
        </div>
        {msg && <Flash message={msg} tone={toneFromMessage(msg)} />}

        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Purchase orders waiting</h2>
          {(inbox?.purchase_orders || []).length === 0 && (
            <p className="text-sm text-[var(--color-text-subtle)]">No draft orders waiting.</p>
          )}
          {(inbox?.purchase_orders || []).map((po) =>
            editingPo === po.id ? (
              <SendOrderPanel
                key={po.id}
                poId={po.id}
                onDone={(m) => {
                  setMsg(m);
                  setEditingPo(null);
                  void refresh().catch(() => undefined);
                }}
                onCancel={() => setEditingPo(null)}
              />
            ) : (
              <article key={po.id} className="vizent-panel rounded-xl p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium">{po.supplier_name}</p>
                    <p className="text-xs text-[var(--color-text-subtle)]">{po.id}</p>
                  </div>
                  <p className="tabular-nums font-semibold">Rs {Number(po.totals || 0).toLocaleString()}</p>
                </div>
                {po.reasoning?.[0] && (
                  <p className="mt-2 text-sm text-[var(--color-text-muted)]">{po.reasoning[0]}</p>
                )}
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => setEditingPo(po.id)}
                    className="rounded-lg bg-[var(--color-teal)] px-3 py-2 text-xs font-semibold text-white"
                  >
                    Review · edit · send
                  </button>
                  <Link href="/purchasing" className="rounded-lg border px-3 py-2 text-xs">
                    All orders
                  </Link>
                </div>
              </article>
            )
          )}
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Invoices to review</h2>
          {(inbox?.invoices || []).map((inv) => (
            <article key={inv.id} className="vizent-panel flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
              <div>
                <p className="font-medium">{inv.id}</p>
                <p className="text-xs text-[var(--color-text-subtle)]">
                  Status: {inv.status} · PO {inv.po_id || "—"}
                </p>
              </div>
              <Link href="/receiving" className="rounded-lg bg-[var(--color-navy)] px-3 py-2 text-xs text-white">
                Review & approve
              </Link>
            </article>
          ))}
          {(inbox?.invoices || []).length === 0 && (
            <p className="text-sm text-[var(--color-text-subtle)]">No invoices waiting.</p>
          )}
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Overdue payables</h2>
          {(inbox?.overdue_payables || []).map((p) => (
            <article
              key={p.id}
              className="vizent-panel flex flex-wrap items-center justify-between gap-3 rounded-xl border-[var(--color-error)] p-4"
            >
              <div>
                <p className="font-medium">{p.supplier_id}</p>
                <p className="text-xs">Due {p.due_date}</p>
              </div>
              <div className="flex flex-col items-end gap-2">
                <p className="font-semibold tabular-nums">Rs {p.amount.toLocaleString()}</p>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void payPayable(p.id)}
                  className="rounded-lg bg-[var(--color-teal)] px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
                >
                  Approve payment
                </button>
              </div>
            </article>
          ))}
          {(inbox?.overdue_payables || []).length === 0 && (
            <p className="text-sm text-[var(--color-text-subtle)]">No overdue payables.</p>
          )}
        </section>
      </div>
    </AppShell>
  );
}
