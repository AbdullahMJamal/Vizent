"use client";

import { useEffect, useState } from "react";
import { apiGet, apiPatch, apiPost } from "@/lib/api";

type Line = { product_id?: string; sku?: string; name?: string; qty: number; unit_price: number; line_total?: number };
type PO = {
  id: string;
  supplier_id?: string;
  supplier_name?: string;
  status: string;
  totals?: number;
  lines?: Line[];
  reasoning?: string[];
  notes?: string;
};
type Supplier = { id: string; name: string; whatsapp?: string; phone?: string };

export function SendOrderPanel({
  poId,
  onDone,
  onCancel,
}: {
  poId: string;
  onDone: (msg: string) => void;
  onCancel?: () => void;
}) {
  const [po, setPo] = useState<PO | null>(null);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState("");
  const [lang, setLang] = useState<"en" | "ur">("en");
  const [lines, setLines] = useState<Line[]>([]);
  const [supplierId, setSupplierId] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setErr("");
      try {
        const [detail, draft, sups] = await Promise.all([
          apiGet<{ po: PO; supplier?: Supplier }>(`/api/purchase-orders/${poId}`),
          apiPost<{ message: string; phone?: string }>(`/api/purchase-orders/${poId}/whatsapp-draft`, { lang: "en" }),
          apiGet<{ items: Supplier[] }>("/api/suppliers"),
        ]);
        if (cancelled) return;
        setPo(detail.po);
        setLines(detail.po.lines || []);
        setSupplierId(detail.po.supplier_id || "");
        setSuppliers(sups.items);
        const s = detail.supplier;
        setPhone(String(draft.phone || s?.whatsapp || s?.phone || "").replace(/\D/g, ""));
        setMessage(draft.message || "");
      } catch (e) {
        if (!cancelled) setErr(e instanceof Error ? e.message : "Could not load order");
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [poId]);

  async function refreshDraft(nextLang: "en" | "ur", nextPhone: string) {
    try {
      const draft = await apiPost<{ message: string; phone?: string }>(`/api/purchase-orders/${poId}/whatsapp-draft`, {
        lang: nextLang,
        phone: nextPhone || undefined,
      });
      setMessage(draft.message || "");
      if (draft.phone) setPhone(draft.phone);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not refresh message");
    }
  }

  async function saveEdits() {
    setBusy(true);
    setErr("");
    try {
      const updated = await apiPatch<PO>(`/api/purchase-orders/${poId}`, {
        lines,
        supplier_id: supplierId || undefined,
      });
      setPo(updated);
      setLines(updated.lines || lines);
      await refreshDraft(lang, phone);
      onDone(`Saved edits for ${poId}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function approveSend() {
    setBusy(true);
    setErr("");
    try {
      if (lines.length) {
        await apiPatch(`/api/purchase-orders/${poId}`, { lines, supplier_id: supplierId || undefined });
      }
      const res = await apiPost<{ whatsapp?: { wa_me_link?: string } }>(`/api/purchase-orders/${poId}/approve`, {
        approved_by: "manager",
        phone: phone || undefined,
        message: message || undefined,
        lang,
      });
      const link = res.whatsapp?.wa_me_link;
      if (link) window.open(link, "_blank");
      onDone(link ? `Approved ${poId} — WhatsApp opened` : `Approved ${poId}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Approve failed");
    } finally {
      setBusy(false);
    }
  }

  async function reject() {
    setBusy(true);
    setErr("");
    try {
      await apiPost(`/api/purchase-orders/${poId}/reject`, { decided_by: "manager", reason: "Rejected from Approvals" });
      onDone(`Rejected ${poId}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Reject failed");
    } finally {
      setBusy(false);
    }
  }

  const total = lines.reduce((s, l) => s + Number(l.qty || 0) * Number(l.unit_price || 0), 0);

  return (
    <div className="vizent-panel space-y-3 rounded-xl p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-[var(--color-navy)]">{po?.supplier_name || "Order"}</p>
          <p className="text-xs text-[var(--color-text-subtle)]">{poId}</p>
        </div>
        <p className="tabular-nums font-semibold">Rs {Math.round(total || po?.totals || 0).toLocaleString()}</p>
      </div>

      {err && <p className="rounded-lg border border-[var(--color-error)] bg-red-50 px-3 py-2 text-sm text-[var(--color-error)]">{err}</p>}

      <label className="block text-xs font-medium text-[var(--color-text-subtle)]">
        Supplier
        <select
          className="mt-1 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2 text-sm text-[var(--color-text)]"
          value={supplierId}
          onChange={(e) => setSupplierId(e.target.value)}
        >
          {suppliers.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </label>

      <div className="space-y-2">
        <p className="text-xs font-medium text-[var(--color-text-subtle)]">Lines (edit qty before send)</p>
        {lines.map((l, idx) => (
          <div key={idx} className="grid grid-cols-[1fr_72px_88px] items-center gap-2 text-sm">
            <span className="truncate">{l.name}</span>
            <input
              type="number"
              min={1}
              className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 tabular-nums"
              value={l.qty}
              onChange={(e) => {
                const next = [...lines];
                next[idx] = { ...l, qty: Number(e.target.value) };
                setLines(next);
              }}
              aria-label={`Qty ${l.name}`}
            />
            <span className="text-end text-xs text-[var(--color-text-muted)]">@ Rs {l.unit_price}</span>
          </div>
        ))}
      </div>

      <label className="block text-xs font-medium text-[var(--color-text-subtle)]">
        WhatsApp number (with country code)
        <input
          className="mt-1 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2 text-sm"
          value={phone}
          onChange={(e) => setPhone(e.target.value.replace(/[^\d]/g, ""))}
          placeholder="923001234567"
          inputMode="tel"
        />
      </label>

      <div className="flex gap-2">
        <button
          type="button"
          className={`rounded-md px-2.5 py-1 text-xs ${lang === "en" ? "bg-[var(--color-navy)] text-white" : "border"}`}
          onClick={() => {
            setLang("en");
            void refreshDraft("en", phone);
          }}
        >
          Message EN
        </button>
        <button
          type="button"
          className={`rounded-md px-2.5 py-1 text-xs ${lang === "ur" ? "bg-[var(--color-navy)] text-white" : "border"}`}
          onClick={() => {
            setLang("ur");
            void refreshDraft("ur", phone);
          }}
        >
          Message اردو
        </button>
      </div>

      <label className="block text-xs font-medium text-[var(--color-text-subtle)]">
        Message preview (edit before send)
        <textarea
          className="mt-1 min-h-[110px] w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2 text-sm"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
        />
      </label>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={busy}
          onClick={() => void approveSend()}
          className="rounded-lg bg-[var(--color-teal)] px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
        >
          Approve & open WhatsApp
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void saveEdits()}
          className="rounded-lg border px-3 py-2 text-xs disabled:opacity-50"
        >
          Save edits only
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void reject()}
          className="rounded-lg border border-[var(--color-error)] px-3 py-2 text-xs text-[var(--color-error)] disabled:opacity-50"
        >
          Reject
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel} className="rounded-lg px-3 py-2 text-xs text-[var(--color-text-muted)]">
            Close
          </button>
        )}
      </div>
    </div>
  );
}
