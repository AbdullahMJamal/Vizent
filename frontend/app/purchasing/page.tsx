"use client";

import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { Flash, toneFromMessage } from "@/components/Flash";
import { SendOrderPanel } from "@/components/SendOrderPanel";
import { apiGet, apiPost } from "@/lib/api";

type PO = {
  id: string;
  supplier_name?: string;
  status: string;
  totals: number;
  lines: { name?: string; qty: number; unit_price: number }[];
  reasoning?: string[];
  whatsapp_link?: string;
};

type Supplier = {
  id: string;
  name: string;
  lead_time_days: number;
  reliability_score: number;
  city?: string;
  whatsapp?: string;
  phone?: string;
};

type DraftLine = { name: string; qty: string; unit_price: string };

const fieldClass =
  "mt-1 w-full rounded-lg border border-[var(--color-border)] bg-white px-3 py-2 text-sm outline-none focus:border-[var(--color-teal)]";

export default function PurchasingPage() {
  const [pos, setPos] = useState<PO[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [editingPo, setEditingPo] = useState<string | null>(null);

  const [showAddSupplier, setShowAddSupplier] = useState(false);
  const [supName, setSupName] = useState("");
  const [supWhatsapp, setSupWhatsapp] = useState("");
  const [supCity, setSupCity] = useState("");
  const [supLead, setSupLead] = useState("2");

  const [showNewOrder, setShowNewOrder] = useState(false);
  const [orderSupplierId, setOrderSupplierId] = useState("");
  const [orderLines, setOrderLines] = useState<DraftLine[]>([
    { name: "", qty: "10", unit_price: "100" },
  ]);

  async function refresh() {
    const [p, s] = await Promise.all([
      apiGet<{ items: PO[] }>("/api/purchase-orders"),
      apiGet<{ items: Supplier[] }>("/api/suppliers"),
    ]);
    setPos(p.items);
    setSuppliers(s.items);
    if (!orderSupplierId && s.items[0]) setOrderSupplierId(s.items[0].id);
  }

  useEffect(() => {
    refresh().catch((e) => setMsg(e instanceof Error ? e.message : "Could not load purchasing"));
  }, []);

  async function draft() {
    setBusy(true);
    setMsg("");
    try {
      const res = await apiPost<{
        drafts: PO[];
        empty_reason?: string | null;
        hint?: string | null;
      }>("/api/purchase-orders/draft-replenishment");
      if (!res.drafts.length) {
        setMsg(res.hint || "No low-stock items needed a new draft right now");
        if (res.empty_reason === "no_suppliers" || res.empty_reason === "no_products") {
          setShowAddSupplier(true);
          setShowNewOrder(true);
        }
      } else {
        setMsg(`Drafted ${res.drafts.length} PO(s) — review qty & WhatsApp before send`);
      }
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Draft failed");
    } finally {
      setBusy(false);
    }
  }

  async function addSupplier() {
    setBusy(true);
    setMsg("");
    try {
      const res = await apiPost<{ supplier: Supplier }>("/api/suppliers", {
        name: supName.trim(),
        whatsapp: supWhatsapp.trim() || undefined,
        phone: supWhatsapp.trim() || undefined,
        city: supCity.trim() || undefined,
        lead_time_days: Number(supLead) || 2,
      });
      setMsg(`Added supplier ${res.supplier.name}`);
      setSupName("");
      setSupWhatsapp("");
      setSupCity("");
      setSupLead("2");
      setShowAddSupplier(false);
      await refresh();
      setOrderSupplierId(res.supplier.id);
      setShowNewOrder(true);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not add supplier");
    } finally {
      setBusy(false);
    }
  }

  async function createOrder() {
    setBusy(true);
    setMsg("");
    try {
      if (!orderSupplierId) throw new Error("Pick a supplier");
      const lines = orderLines
        .map((l) => ({
          name: l.name.trim(),
          qty: Number(l.qty),
          unit_price: Number(l.unit_price),
        }))
        .filter((l) => l.name);
      if (!lines.length) throw new Error("Add at least one line with a product name");
      const res = await apiPost<{ po: PO }>("/api/purchase-orders", {
        supplier_id: orderSupplierId,
        lines,
      });
      setMsg(`Draft order ${res.po.id} ready — edit qty & WhatsApp before send`);
      setOrderLines([{ name: "", qty: "10", unit_price: "100" }]);
      setShowNewOrder(false);
      await refresh();
      setEditingPo(res.po.id);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not create order");
    } finally {
      setBusy(false);
    }
  }

  async function contactSupplier(s: Supplier) {
    setBusy(true);
    setMsg("");
    try {
      const draft = await apiPost<{ wa_me_link?: string; phone?: string; message?: string }>(
        `/api/suppliers/${s.id}/whatsapp-draft`,
        { lang: "en" },
      );
      if (draft.wa_me_link) {
        window.open(draft.wa_me_link, "_blank", "noopener,noreferrer");
        setMsg(`Opened WhatsApp for ${s.name}`);
      } else {
        setMsg(`No WhatsApp number for ${s.name} — edit the supplier phone or enter it when sending an order`);
      }
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not draft WhatsApp");
    } finally {
      setBusy(false);
    }
  }

  const needsBootstrap = suppliers.length === 0 || pos.length === 0;

  return (
    <AppShell>
      <div className="space-y-6 vizent-rise">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Orders</h1>
            <p className="text-sm text-[var(--color-text-muted)]">
              Add suppliers, create draft POs, WhatsApp them, then receive against the order.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setShowAddSupplier((v) => !v);
                setShowNewOrder(false);
              }}
              className="rounded-lg border border-[var(--color-navy)] px-4 py-2 text-sm font-semibold text-[var(--color-navy)] disabled:opacity-50"
            >
              Add supplier
            </button>
            <button
              type="button"
              disabled={busy || suppliers.length === 0}
              onClick={() => {
                setShowNewOrder((v) => !v);
                setShowAddSupplier(false);
              }}
              className="rounded-lg bg-[var(--color-navy)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
            >
              New order
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void draft()}
              className="rounded-lg bg-[var(--color-teal)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
            >
              Draft replenishment POs
            </button>
          </div>
        </div>
        {msg && <Flash message={msg} tone={toneFromMessage(msg)} />}

        {needsBootstrap && (
          <section className="vizent-panel rounded-xl border border-dashed border-[var(--color-teal)] bg-[#E8F6F5]/40 p-4 text-sm">
            <p className="font-semibold text-[var(--color-navy)]">Get your first order ready</p>
            <ol className="mt-2 list-decimal space-y-1 pl-5 text-[var(--color-text-muted)]">
              <li>Add a supplier (name + WhatsApp number).</li>
              <li>Create a new order with product lines.</li>
              <li>Edit · WhatsApp · send, then upload the invoice under Receiving.</li>
            </ol>
            <p className="mt-2 text-xs text-[var(--color-text-subtle)]">
              Draft replenishment only works after you have products, suppliers, and low stock.
            </p>
          </section>
        )}

        {showAddSupplier && (
          <section className="vizent-panel space-y-3 rounded-xl p-4">
            <h2 className="text-lg font-semibold">Add supplier</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-sm">
                Name
                <input
                  className={fieldClass}
                  value={supName}
                  onChange={(e) => setSupName(e.target.value)}
                  placeholder="Al-Noor Traders"
                />
              </label>
              <label className="text-sm">
                WhatsApp / phone
                <input
                  className={fieldClass}
                  value={supWhatsapp}
                  onChange={(e) => setSupWhatsapp(e.target.value)}
                  placeholder="923001234567"
                />
              </label>
              <label className="text-sm">
                City
                <input
                  className={fieldClass}
                  value={supCity}
                  onChange={(e) => setSupCity(e.target.value)}
                  placeholder="Lahore"
                />
              </label>
              <label className="text-sm">
                Lead time (days)
                <input
                  className={fieldClass}
                  type="number"
                  min={0}
                  value={supLead}
                  onChange={(e) => setSupLead(e.target.value)}
                />
              </label>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={busy || !supName.trim()}
                onClick={() => void addSupplier()}
                className="rounded-lg bg-[var(--color-teal)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              >
                Save supplier
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setShowAddSupplier(false)}
                className="rounded-lg border px-4 py-2 text-sm"
              >
                Cancel
              </button>
            </div>
          </section>
        )}

        {showNewOrder && (
          <section className="vizent-panel space-y-3 rounded-xl p-4">
            <h2 className="text-lg font-semibold">New order</h2>
            {suppliers.length === 0 ? (
              <p className="text-sm text-[var(--color-text-muted)]">Add a supplier first.</p>
            ) : (
              <>
                <label className="block text-sm">
                  Supplier
                  <select
                    className={fieldClass}
                    value={orderSupplierId}
                    onChange={(e) => setOrderSupplierId(e.target.value)}
                  >
                    {suppliers.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="space-y-2">
                  <p className="text-sm font-medium">Lines</p>
                  {orderLines.map((line, idx) => (
                    <div key={idx} className="grid gap-2 sm:grid-cols-3">
                      <input
                        className={fieldClass}
                        placeholder="Product name"
                        value={line.name}
                        onChange={(e) => {
                          const next = [...orderLines];
                          next[idx] = { ...next[idx], name: e.target.value };
                          setOrderLines(next);
                        }}
                      />
                      <input
                        className={fieldClass}
                        type="number"
                        min={0}
                        placeholder="Qty"
                        value={line.qty}
                        onChange={(e) => {
                          const next = [...orderLines];
                          next[idx] = { ...next[idx], qty: e.target.value };
                          setOrderLines(next);
                        }}
                      />
                      <input
                        className={fieldClass}
                        type="number"
                        min={0}
                        placeholder="Unit price"
                        value={line.unit_price}
                        onChange={(e) => {
                          const next = [...orderLines];
                          next[idx] = { ...next[idx], unit_price: e.target.value };
                          setOrderLines(next);
                        }}
                      />
                    </div>
                  ))}
                  <button
                    type="button"
                    className="text-xs font-semibold text-[var(--color-teal)]"
                    onClick={() =>
                      setOrderLines((rows) => [...rows, { name: "", qty: "10", unit_price: "100" }])
                    }
                  >
                    + Add line
                  </button>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void createOrder()}
                    className="rounded-lg bg-[var(--color-navy)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
                  >
                    Create draft PO
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => setShowNewOrder(false)}
                    className="rounded-lg border px-4 py-2 text-sm"
                  >
                    Cancel
                  </button>
                </div>
              </>
            )}
          </section>
        )}

        {editingPo && (
          <SendOrderPanel
            poId={editingPo}
            onDone={(m) => {
              setMsg(m);
              setEditingPo(null);
              void refresh().catch(() => undefined);
            }}
            onCancel={() => setEditingPo(null)}
          />
        )}

        <section>
          <h2 className="mb-2 text-lg font-semibold">Purchase orders</h2>
          <div className="space-y-3">
            {pos.map((po) => (
              <article key={po.id} className="vizent-panel rounded-xl p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-mono text-sm font-semibold">{po.id}</p>
                    <p className="text-sm text-[var(--color-text-muted)]">{po.supplier_name}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={po.status} />
                    <span className="tabular-nums text-sm font-medium">Rs {po.totals?.toLocaleString()}</span>
                  </div>
                </div>
                <ul className="mt-2 text-sm text-[var(--color-text-muted)]">
                  {po.lines?.slice(0, 4).map((l, idx) => (
                    <li key={idx}>
                      {l.name} × {l.qty} @ Rs {l.unit_price}
                    </li>
                  ))}
                </ul>
                {po.reasoning?.[0] && (
                  <p className="mt-2 text-xs text-[var(--color-text-subtle)]">{po.reasoning[0]}</p>
                )}
                <div className="mt-3 flex flex-wrap gap-2">
                  {(po.status === "draft" || po.status === "pending_approval") && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => setEditingPo(po.id)}
                      className="rounded-lg bg-[var(--color-navy)] px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Edit · WhatsApp · send
                    </button>
                  )}
                  {po.whatsapp_link && (
                    <a
                      href={po.whatsapp_link}
                      target="_blank"
                      rel="noreferrer"
                      className="rounded-lg border px-3 py-1.5 text-xs"
                    >
                      Open WhatsApp again
                    </a>
                  )}
                </div>
              </article>
            ))}
            {pos.length === 0 && (
              <p className="text-sm text-[var(--color-text-subtle)]">
                No POs yet — use New order above (or Draft replenishment when you have low stock).
              </p>
            )}
          </div>
        </section>

        <section>
          <h2 className="mb-2 text-lg font-semibold">Suppliers</h2>
          {suppliers.length === 0 ? (
            <p className="text-sm text-[var(--color-text-subtle)]">No suppliers yet — add one to start ordering.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {suppliers.map((s) => (
                <div key={s.id} className="vizent-panel rounded-xl p-3 text-sm">
                  <p className="font-medium">{s.name}</p>
                  <p className="text-[var(--color-text-subtle)]">{s.city}</p>
                  <p className="mt-1 tabular-nums text-xs">
                    Lead {s.lead_time_days}d · Reliability {(s.reliability_score * 100).toFixed(0)}%
                  </p>
                  {(s.whatsapp || s.phone) && (
                    <p className="mt-1 text-xs text-[var(--color-text-muted)]">WA/Phone: {s.whatsapp || s.phone}</p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void contactSupplier(s)}
                      className="rounded-lg border border-[var(--color-teal)] px-3 py-1.5 text-xs font-semibold text-[var(--color-teal)] disabled:opacity-50"
                    >
                      Contact WhatsApp
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setOrderSupplierId(s.id);
                        setShowNewOrder(true);
                        setShowAddSupplier(false);
                      }}
                      className="rounded-lg border px-3 py-1.5 text-xs"
                    >
                      New order
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
