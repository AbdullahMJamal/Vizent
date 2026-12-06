"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { Flash, toneFromMessage } from "@/components/Flash";
import { apiDelete, apiGet, apiPatch, apiPost } from "@/lib/api";
import { getToken, useAuth } from "@/lib/auth";

type Line = {
  product_id: string;
  name?: string;
  qty: number;
  unit_price: number;
  line_total: number;
};

type Invoice = {
  id: string;
  status: string;
  po_id?: string;
  extracted_json?: {
    invoice_number?: string;
    supplier?: string;
    lines?: Line[];
    grand_total?: number;
  };
  match_result?: { exceptions?: { type: string; explanation: string; recommended_action: string; product_id?: string }[] };
  image_url?: string | null;
  extraction_source?: string;
};

type Claim = {
  id: string;
  amount: number;
  status: string;
  lines?: { type?: string; amount?: number; reason?: string }[];
};

type PO = {
  id: string;
  supplier_name?: string;
  status?: string;
  totals?: number;
};

export default function ReceivingPage() {
  const { user } = useAuth();
  const isDemo = user?.workspace === "demo" || user?.store_id === "store-demo-lahore";
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [pos, setPos] = useState<PO[]>([]);
  const [linkPoId, setLinkPoId] = useState("");
  const [selected, setSelected] = useState<Invoice | null>(null);
  const [editLines, setEditLines] = useState<Line[]>([]);
  const [claim, setClaim] = useState<Claim | null>(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadInvoice(id: string) {
    const full = await apiGet<{ invoice: Invoice }>(`/api/invoices/${id}`);
    setSelected(full.invoice);
    setEditLines([...(full.invoice.extracted_json?.lines || [])]);
    if (full.invoice.po_id) setLinkPoId(full.invoice.po_id);
  }

  async function refresh() {
    const [inv, poRes] = await Promise.all([
      apiGet<{ items: Invoice[] }>("/api/invoices"),
      apiGet<{ items: PO[] }>("/api/purchase-orders"),
    ]);
    setInvoices(inv.items);
    const openPos = (poRes.items || []).filter((p) =>
      ["sent", "draft", "pending_approval", "approved"].includes(String(p.status || ""))
    );
    setPos(openPos.length ? openPos : poRes.items || []);
    if (!linkPoId) {
      const preferred =
        openPos.find((p) => p.id === "PO-DEMO-OIL-001") ||
        openPos[0] ||
        (poRes.items || [])[0];
      if (preferred) setLinkPoId(preferred.id);
    }
    const planted = inv.items.find((i) => i.id === "INV-DEMO-PLANTED") || inv.items[0];
    if (planted) await loadInvoice(planted.id);
    else {
      setSelected(null);
      setEditLines([]);
    }
  }

  useEffect(() => {
    refresh().catch((e) => setMsg(e instanceof Error ? e.message : "Load failed"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function selectInv(inv: Invoice) {
    setMsg("");
    setClaim(null);
    try {
      await loadInvoice(inv.id);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not load invoice");
    }
  }

  async function match() {
    if (!selected) return;
    setBusy(true);
    setMsg("");
    // #region agent log
    fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
      body: JSON.stringify({
        sessionId: "67c5f4",
        runId: "post-fix",
        hypothesisId: "A,C,D",
        location: "receiving/page.tsx:match",
        message: "match_start",
        data: {
          invoiceId: selected.id,
          poId: selected.po_id || null,
          status: selected.status,
          lineCount: (selected.extracted_json?.lines || []).length,
        },
        timestamp: Date.now(),
      }),
    }).catch(() => {});
    // #endregion
    try {
      const res = await apiPost<{ match: { exceptions: { type: string }[] } }>(
        `/api/invoices/${selected.id}/match`
      );
      // #region agent log
      fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
        body: JSON.stringify({
          sessionId: "67c5f4",
          runId: "post-fix",
          hypothesisId: "A,C",
          location: "receiving/page.tsx:match",
          message: "match_ok",
          data: {
            invoiceId: selected.id,
            poId: selected.po_id || null,
            exceptions: (res.match?.exceptions || []).map((e) => e.type),
          },
          timestamp: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      setMsg(`Matched. Exceptions: ${res.match.exceptions.map((e) => e.type).join(", ") || "none"}`);
      await loadInvoice(selected.id);
    } catch (e) {
      // #region agent log
      fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
        body: JSON.stringify({
          sessionId: "67c5f4",
          runId: "post-fix",
          hypothesisId: "A,C,D",
          location: "receiving/page.tsx:match",
          message: "match_error",
          data: {
            invoiceId: selected.id,
            poId: selected.po_id || null,
            error: e instanceof Error ? e.message : String(e),
          },
          timestamp: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      setMsg(e instanceof Error ? e.message : "Match failed");
    } finally {
      setBusy(false);
    }
  }

  async function draftClaim() {
    if (!selected) return;
    setBusy(true);
    setMsg("");
    try {
      const c = await apiPost<Claim>("/api/claims/draft", { invoice_id: selected.id });
      setClaim(c);
      setMsg(`Claim drafted for Rs ${c.amount.toLocaleString()}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Claim draft failed");
    } finally {
      setBusy(false);
    }
  }

  async function approveClaim() {
    if (!claim) return;
    setBusy(true);
    try {
      const res = await apiPost<{ amount: number; credit_note_id: string }>(`/api/claims/${claim.id}/approve`, {
        decided_by: "manager",
      });
      setMsg(`Claim approved · credit note ${res.credit_note_id} · Rs ${res.amount}`);
      const wa = await apiPost<{ wa_me_link?: string }>(`/api/claims/${claim.id}/whatsapp`, {});
      if (wa.wa_me_link) window.open(wa.wa_me_link, "_blank");
      setClaim({ ...claim, status: "approved" });
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Claim approve failed");
    } finally {
      setBusy(false);
    }
  }

  async function approveReceipt() {
    if (!selected) return;
    setBusy(true);
    try {
      const lines = editLines.map((l) => ({ product_id: l.product_id, qty: Number(l.qty) }));
      const res = await apiPost<{ grn: { grn_id: string }; payable: { payable_id: string } }>(
        `/api/invoices/${selected.id}/approve`,
        { corrected_lines: lines, decided_by: "manager" }
      );
      setMsg(`Approved. GRN ${res.grn.grn_id}, payable ${res.payable.payable_id}. See Value Ledger.`);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Approve failed");
    } finally {
      setBusy(false);
    }
  }

  async function onUpload(file: File | null) {
    if (!file) return;
    if (!linkPoId) {
      setMsg("Select a purchase order before uploading");
      return;
    }
    setBusy(true);
    setMsg("");
    // #region agent log
    fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
      body: JSON.stringify({
        sessionId: "67c5f4",
        runId: "post-fix",
        hypothesisId: "A,B,D,E",
        location: "receiving/page.tsx:onUpload",
        message: "upload_start",
        data: {
          fileName: file.name,
          fileType: file.type,
          fileSize: file.size,
          linkedPo: linkPoId,
          hasDeleteUi: true,
        },
        timestamp: Date.now(),
      }),
    }).catch(() => {});
    // #endregion
    try {
      const token = getToken();
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`/backend/api/invoices/upload?po_id=${encodeURIComponent(linkPoId)}`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      const text = await res.text();
      // #region agent log
      fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
        body: JSON.stringify({
          sessionId: "67c5f4",
          runId: "post-fix",
          hypothesisId: "A,B,C",
          location: "receiving/page.tsx:onUpload",
          message: "upload_response",
          data: { status: res.status, linkedPo: linkPoId, bodyPreview: text.slice(0, 240) },
          timestamp: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      if (!res.ok) {
        let detail = text.slice(0, 180);
        try {
          const j = JSON.parse(text) as { detail?: string };
          if (typeof j.detail === "string") detail = j.detail;
        } catch {
          /* ignore */
        }
        throw new Error(detail || `Upload failed (${res.status})`);
      }
      const data = JSON.parse(text) as { invoice_id: string; extraction_source: string };
      setMsg(`Uploaded ${data.invoice_id} · extract: ${data.extraction_source}`);
      await refresh();
      await loadInvoice(data.invoice_id);
    } catch (e) {
      // #region agent log
      fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
        body: JSON.stringify({
          sessionId: "67c5f4",
          runId: "post-fix",
          hypothesisId: "A,B",
          location: "receiving/page.tsx:onUpload",
          message: "upload_error",
          data: { linkedPo: linkPoId, error: e instanceof Error ? e.message : String(e) },
          timestamp: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      setMsg(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function clearImage() {
    if (!selected) return;
    setBusy(true);
    try {
      await apiPatch<{ invoice: Invoice }>(`/api/invoices/${selected.id}`, { clear_image: true });
      // #region agent log
      fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
        body: JSON.stringify({
          sessionId: "67c5f4",
          runId: "post-fix",
          hypothesisId: "E",
          location: "receiving/page.tsx:clearImage",
          message: "cleared",
          data: { invoiceId: selected.id },
          timestamp: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      setMsg("Photo/PDF removed from this invoice");
      await loadInvoice(selected.id);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not remove file");
    } finally {
      setBusy(false);
    }
  }

  async function deleteInvoice() {
    if (!selected) return;
    if (!window.confirm(`Remove invoice ${selected.id}?`)) return;
    setBusy(true);
    try {
      await apiDelete<{ ok: boolean; reset?: boolean }>(`/api/invoices/${selected.id}`);
      // #region agent log
      fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
        body: JSON.stringify({
          sessionId: "67c5f4",
          runId: "post-fix",
          hypothesisId: "E",
          location: "receiving/page.tsx:deleteInvoice",
          message: "deleted",
          data: { invoiceId: selected.id },
          timestamp: Date.now(),
        }),
      }).catch(() => {});
      // #endregion
      setMsg(`Removed ${selected.id}`);
      setClaim(null);
      await refresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  async function savePoLink() {
    if (!selected || !linkPoId) return;
    setBusy(true);
    try {
      await apiPatch<{ invoice: Invoice }>(`/api/invoices/${selected.id}`, { po_id: linkPoId });
      setMsg(`Linked to ${linkPoId}`);
      await loadInvoice(selected.id);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not link PO");
    } finally {
      setBusy(false);
    }
  }

  async function loadLinesFromPo() {
    if (!selected) return;
    const poId = linkPoId || selected.po_id;
    if (!poId) {
      setMsg("Select a purchase order first");
      return;
    }
    setBusy(true);
    try {
      const res = await apiPatch<{ invoice: Invoice }>(`/api/invoices/${selected.id}`, {
        po_id: poId,
        load_lines_from_po: true,
      });
      setSelected(res.invoice);
      setEditLines([...(res.invoice.extracted_json?.lines || [])]);
      setLinkPoId(poId);
      setMsg(`Loaded ${res.invoice.extracted_json?.lines?.length || 0} line(s) from ${poId} — run match next`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not load PO lines");
    } finally {
      setBusy(false);
    }
  }

  const ex = selected?.match_result?.exceptions || [];
  const exByProduct = new Set(ex.map((e) => e.product_id).filter(Boolean));

  return (
    <AppShell>
      <div className="space-y-4 vizent-rise">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Receiving & Invoices</h1>
            <p className="text-sm text-[var(--color-text-muted)]">
              Link a PO, upload photo/PDF, match exceptions, then claim and approve.
            </p>
          </div>
        </div>
        {msg && <Flash message={msg} tone={toneFromMessage(msg)} />}

        <div className="vizent-panel flex flex-wrap items-end gap-3 rounded-xl p-4">
          <div className="min-w-[220px] flex-1">
            <label className="text-xs font-medium text-[var(--color-text-subtle)]">Purchase order to receive against</label>
            <select
              className="mt-1 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2 text-sm"
              value={linkPoId}
              onChange={(e) => setLinkPoId(e.target.value)}
            >
              <option value="">Select PO…</option>
              {pos.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.id} · {p.supplier_name || "Supplier"} · {p.status}
                  {p.totals != null ? ` · Rs ${Number(p.totals).toLocaleString()}` : ""}
                </option>
              ))}
            </select>
            {pos.length === 0 && (
              <p className="mt-1 text-xs text-[var(--color-warning)]">
                No purchase orders in this store.{" "}
                {isDemo ? (
                  "Use Settings → Refresh store data."
                ) : (
                  <>
                    <Link href="/purchasing" className="font-semibold underline">
                      Open Orders
                    </Link>{" "}
                    to add a supplier and create a draft PO, then upload here.
                  </>
                )}
              </p>
            )}
          </div>
          <label className="cursor-pointer rounded-lg bg-[var(--color-navy)] px-3 py-2 text-xs font-semibold text-white">
            Upload invoice photo/PDF
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf"
              capture="environment"
              className="hidden"
              disabled={busy || !linkPoId}
              onChange={(e) => void onUpload(e.target.files?.[0] || null)}
            />
          </label>
          {selected && (
            <button
              type="button"
              disabled={busy || !linkPoId || selected.po_id === linkPoId}
              onClick={() => void savePoLink()}
              className="rounded-lg border px-3 py-2 text-xs disabled:opacity-50"
            >
              Save PO link
            </button>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {invoices.map((inv) => (
            <button
              key={inv.id}
              type="button"
              onClick={() => void selectInv(inv)}
              className={`rounded-lg border px-3 py-1.5 text-xs ${
                selected?.id === inv.id
                  ? "border-[var(--color-navy)] bg-[var(--color-navy)] text-white"
                  : "bg-[var(--color-surface)]"
              }`}
            >
              {inv.id}
            </button>
          ))}
          {invoices.length === 0 && (
            <p className="text-sm text-[var(--color-text-muted)]">No invoices yet — upload one linked to a PO.</p>
          )}
        </div>

        {selected && (
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="vizent-panel rounded-xl p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold">Invoice image / PDF</h2>
                <div className="flex flex-wrap gap-2">
                  {selected.image_url && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void clearImage()}
                      className="rounded-lg border border-[var(--color-border)] px-2.5 py-1 text-xs"
                    >
                      Remove photo/PDF
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busy || selected.status === "posted"}
                    onClick={() => void deleteInvoice()}
                    className="rounded-lg border border-[var(--color-error)]/40 px-2.5 py-1 text-xs text-[var(--color-error)] disabled:opacity-50"
                  >
                    Delete invoice
                  </button>
                </div>
              </div>
              <p className="mt-1 text-xs text-[var(--color-text-subtle)]">
                {selected.extraction_source || "—"} · {selected.image_url ? "file attached" : "no file"}
              </p>
              {selected.image_url?.startsWith("data:") || selected.image_url?.startsWith("/") ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={selected.image_url}
                  alt="Invoice"
                  className="mt-3 max-h-[420px] w-full rounded-lg border border-[var(--color-border)] object-contain bg-white"
                />
              ) : (
                <div className="mt-3 rounded-lg border border-dashed p-4 font-mono text-xs text-[var(--color-text-muted)]">
                  {selected.image_url ? (
                    <p>Attached: {selected.image_url}</p>
                  ) : (
                    <p>
                      {isDemo
                        ? "No photo/PDF — upload above or use demo planted image after refresh."
                        : "No photo/PDF yet — upload above, or load lines from the linked PO below."}
                    </p>
                  )}
                  <p className="mt-2">INVOICE {selected.extracted_json?.invoice_number || "—"}</p>
                  <p>{selected.extracted_json?.supplier || "—"}</p>
                </div>
              )}
            </div>

            <div className="vizent-panel rounded-xl p-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold">Extracted fields (editable)</h2>
                <StatusBadge status={selected.status} />
              </div>
              <p className="mt-1 text-xs text-[var(--color-text-subtle)]">
                PO {selected.po_id || "— not linked —"}
              </p>

              <div className="mt-3 space-y-2">
                {editLines.length === 0 && (
                  <div className="rounded-lg border border-dashed p-3 text-sm text-[var(--color-text-muted)]">
                    <p>No lines extracted yet.</p>
                    <button
                      type="button"
                      disabled={busy || !(linkPoId || selected.po_id)}
                      onClick={() => void loadLinesFromPo()}
                      className="mt-2 rounded-lg border border-[var(--color-teal)] px-3 py-1.5 text-xs font-semibold text-[var(--color-teal)] disabled:opacity-50"
                    >
                      Load lines from PO
                    </button>
                  </div>
                )}
                {editLines.map((l, i) => (
                  <div
                    key={i}
                    className={`grid grid-cols-[1fr_70px_80px_80px] gap-2 rounded-lg border p-2 text-sm ${
                      exByProduct.has(l.product_id) ? "border-[var(--color-error)] bg-red-50" : "border-[var(--color-border)]"
                    }`}
                  >
                    <span className="truncate" title={l.product_id || undefined}>
                      {l.name || l.product_id || "Line"}
                    </span>
                    <input
                      type="number"
                      className="rounded border px-1 py-1 tabular-nums"
                      value={l.qty}
                      onChange={(e) => {
                        const next = [...editLines];
                        next[i] = { ...l, qty: Number(e.target.value) };
                        setEditLines(next);
                      }}
                      aria-label={`Qty ${l.name}`}
                    />
                    <span className="tabular-nums text-xs self-center">@ {l.unit_price}</span>
                    <span className="tabular-nums text-xs self-center text-end">{l.line_total}</span>
                  </div>
                ))}
              </div>

              {ex.length > 0 && (
                <div className="mt-4 space-y-2">
                  <h3 className="text-sm font-semibold text-[var(--color-error)]">Exceptions</h3>
                  {ex.map((e, i) => (
                    <div key={i} className="rounded-lg border border-red-200 bg-red-50 p-2 text-xs">
                      <p className="font-semibold">{e.type}</p>
                      <p>{e.explanation}</p>
                      <p className="text-[var(--color-text-muted)]">Next: {e.recommended_action}</p>
                    </div>
                  ))}
                </div>
              )}

              {claim && (
                <div className="mt-4 rounded-lg border border-[var(--color-teal)] bg-[#E8F6F5] p-3 text-sm">
                  <p className="font-semibold">
                    Claim {claim.id} · Rs {Number(claim.amount).toLocaleString()} · {claim.status}
                  </p>
                  <ul className="mt-1 text-xs text-[var(--color-text-muted)]">
                    {(claim.lines || []).map((l, i) => (
                      <li key={i}>• {l.reason}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy || !(linkPoId || selected.po_id)}
                  onClick={() => void loadLinesFromPo()}
                  className="rounded-lg border px-3 py-2 text-sm disabled:opacity-50"
                >
                  Load lines from PO
                </button>
                <button
                  type="button"
                  disabled={busy || !selected.po_id}
                  onClick={() => void match()}
                  className="rounded-lg bg-[var(--color-teal)] px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"
                >
                  Run match
                </button>
                <button
                  type="button"
                  disabled={busy || ex.length === 0}
                  onClick={() => void draftClaim()}
                  className="rounded-lg border px-3 py-2 text-sm disabled:opacity-50"
                >
                  Draft claim
                </button>
                {claim && claim.status === "draft" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void approveClaim()}
                    className="rounded-lg border border-[var(--color-teal)] px-3 py-2 text-sm text-[var(--color-teal)]"
                  >
                    Approve claim + WhatsApp
                  </button>
                )}
                <button
                  type="button"
                  disabled={busy || selected.status === "posted"}
                  onClick={() => void approveReceipt()}
                  className="rounded-lg bg-[var(--color-navy)] px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"
                >
                  Approve corrected receipt
                </button>
                <Link href="/value-ledger" className="rounded-lg border px-3 py-2 text-sm">
                  Value Ledger
                </Link>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
