"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiGet } from "@/lib/api";

type Item = {
  id: string;
  sku: string;
  name: string;
  name_ur?: string;
  stock_qty: number;
  days_of_cover: number;
  expiry_soonest?: string;
  status: string;
  category: string;
};

export default function InventoryPage() {
  const [items, setItems] = useState<Item[]>([]);
  const [lowOnly, setLowOnly] = useState(false);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiGet<{ items: Item[] }>(`/api/inventory?low_stock=${lowOnly}`)
      .then((d) => setItems(d.items))
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [lowOnly]);

  return (
    <AppShell>
      <div className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Inventory</h1>
            <p className="text-sm text-[var(--color-text-muted)]">
              Stock, days of cover, and expiry for your store.
            </p>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={lowOnly} onChange={(e) => setLowOnly(e.target.checked)} />
            Low stock only
          </label>
        </div>
        {loading && <p className="text-sm text-[var(--color-text-subtle)]">Loading inventory…</p>}
        {err && <p className="text-sm text-[var(--color-error)]">{err}</p>}
        {!loading && !err && items.length === 0 && (
          <div className="vizent-panel rounded-xl p-5 text-sm text-[var(--color-text-muted)]">
            <p className="font-medium text-[var(--color-navy)]">Your store is empty</p>
            <p className="mt-1">
              No products yet. Create a draft order on{" "}
              <Link href="/purchasing" className="font-semibold text-[var(--color-teal)] underline">
                Orders
              </Link>{" "}
              (products are added with the order lines), then receive the invoice. Or sign out → View demo store for the Gulberg sample.
            </p>
          </div>
        )}

        <div className="hidden overflow-x-auto md:block">
          <table className="w-full min-w-[640px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-[var(--color-border)] text-start text-[var(--color-text-subtle)]">
                <th className="py-2 pe-3 font-medium">SKU</th>
                <th className="py-2 pe-3 font-medium">Product</th>
                <th className="py-2 pe-3 font-medium tabular-nums">Stock</th>
                <th className="py-2 pe-3 font-medium tabular-nums">Days cover</th>
                <th className="py-2 pe-3 font-medium">Expiry</th>
                <th className="py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((i) => (
                <tr key={i.id} className="border-b border-[var(--color-border)]">
                  <td className="py-2 pe-3 font-mono text-xs">{i.sku}</td>
                  <td className="py-2 pe-3">
                    <div>{i.name}</div>
                    {i.name_ur && <div className="urdu text-xs text-[var(--color-text-subtle)]" lang="ur" dir="rtl">{i.name_ur}</div>}
                  </td>
                  <td className="py-2 pe-3 tabular-nums">{i.stock_qty}</td>
                  <td className="py-2 pe-3 tabular-nums">{i.days_of_cover}</td>
                  <td className="py-2 pe-3">{i.expiry_soonest || "—"}</td>
                  <td className="py-2">
                    <StatusBadge status={i.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="grid gap-3 md:hidden">
          {items.map((i) => (
            <article key={i.id} className="border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-medium">{i.name}</p>
                  <p className="font-mono text-xs text-[var(--color-text-subtle)]">{i.sku}</p>
                </div>
                <StatusBadge status={i.status} />
              </div>
              <dl className="mt-2 grid grid-cols-2 gap-1 text-xs text-[var(--color-text-muted)]">
                <div>Stock: <span className="tabular-nums text-[var(--color-text)]">{i.stock_qty}</span></div>
                <div>Cover: <span className="tabular-nums text-[var(--color-text)]">{i.days_of_cover}d</span></div>
                <div className="col-span-2">Expiry: {i.expiry_soonest || "—"}</div>
              </dl>
            </article>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
