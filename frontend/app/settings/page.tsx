"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { brand } from "@/lib/brand";
import { apiPost } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function SettingsPage() {
  const { user } = useAuth();
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [rtl, setRtl] = useState(false);
  const isDemo = user?.workspace === "demo" || user?.store_id === "store-demo-lahore";

  async function refreshStore() {
    setBusy(true);
    setMsg("Refreshing demo store data…");
    try {
      const res = await apiPost<{ products: number }>("/api/admin/seed");
      setMsg(`Demo store ready — ${res.products} products loaded.`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Refresh failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className={`max-w-lg space-y-5 vizent-rise ${rtl ? "urdu" : ""}`} dir={rtl ? "rtl" : "ltr"} lang={rtl ? "ur" : "en"}>
        <h1 className="text-2xl font-semibold text-[var(--color-navy)]">
          {rtl ? "ترتیبات" : "Settings"}
        </h1>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={rtl} onChange={(e) => setRtl(e.target.checked)} />
          {rtl ? "اردو / دائیں سے بائیں" : "Urdu / RTL preview"}
        </label>
        <dl className="vizent-panel rounded-xl p-4 text-sm">
          <div className="flex justify-between border-b border-[var(--color-border)] py-2">
            <dt className="text-[var(--color-text-subtle)]">Product</dt>
            <dd>{brand.name}</dd>
          </div>
          <div className="flex justify-between border-b border-[var(--color-border)] py-2">
            <dt className="text-[var(--color-text-subtle)]">Signed in</dt>
            <dd className="text-end">{user?.email || "—"}</dd>
          </div>
          <div className="flex justify-between border-b border-[var(--color-border)] py-2">
            <dt className="text-[var(--color-text-subtle)]">Store</dt>
            <dd className="text-end tracking-wide uppercase">{user?.store_name || user?.store_id || "—"}</dd>
          </div>
          <div className="flex justify-between border-b border-[var(--color-border)] py-2">
            <dt className="text-[var(--color-text-subtle)]">Workspace</dt>
            <dd>{isDemo ? "Demo" : "Your store"}</dd>
          </div>
          <div className="flex justify-between py-2">
            <dt className="text-[var(--color-text-subtle)]">Data</dt>
            <dd>Google Cloud Firestore · asia-south1</dd>
          </div>
        </dl>
        {isDemo ? (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => void refreshStore()}
              className="rounded-lg bg-[var(--color-navy)] px-4 py-2.5 text-sm text-white disabled:opacity-50"
            >
              Refresh store data
            </button>
            <p className="text-xs text-[var(--color-text-subtle)]">
              Resets the Gulberg Lahore sample (oil stockout + planted invoice). Not available on your own empty store.
            </p>
          </>
        ) : (
          <p className="vizent-panel rounded-xl p-4 text-sm text-[var(--color-text-muted)]">
            Your store starts empty. Demo refresh is only on the demo workspace (Sign out → View demo store).
          </p>
        )}
        {msg && <p className="text-sm text-[var(--color-text-muted)]">{msg}</p>}
      </div>
    </AppShell>
  );
}
