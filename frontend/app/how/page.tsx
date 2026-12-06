"use client";

import Link from "next/link";
import { AppShell } from "@/components/AppShell";

export default function HowPage() {
  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 vizent-rise">
        <div>
          <h1 className="text-2xl font-semibold text-[var(--color-navy)]">How VIZENT works</h1>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            Agents draft and check. You approve anything that moves money or stock.
          </p>
        </div>

        <ol className="space-y-3 text-sm">
          <li className="vizent-panel rounded-xl p-4">
            <strong>1. Replenishment</strong> — Forecast (code) finds low cover; drafts a PO with supplier reasoning.
          </li>
          <li className="vizent-panel rounded-xl p-4">
            <strong>2. You approve</strong> — Edit qty, WhatsApp number and message, then send.
          </li>
          <li className="vizent-panel rounded-xl p-4">
            <strong>3. Invoice</strong> — Upload or open the planted invoice; Gemini may extract; deterministic code matches PO and flags errors.
          </li>
          <li className="vizent-panel rounded-xl p-4">
            <strong>4. Claim</strong> — Draft a supplier claim for overcharge / shortage / arithmetic; approve + WhatsApp.
          </li>
          <li className="vizent-panel rounded-xl p-4">
            <strong>5. Receive & pay</strong> — Approve corrected receipt → stock + payable; Value Ledger books PKR caught.
          </li>
          <li className="vizent-panel rounded-xl p-4">
            <strong>6. Ask</strong> — Chat or voice in English, Urdu, or Roman Urdu; answers cite live records.
          </li>
        </ol>

        <p className="text-sm">
          <Link href="/roadmap" className="text-[var(--color-teal)] underline">
            See Roadmap
          </Link>{" "}
          for features not built yet (full multi-tenant isolation, CSV wizard, Platform Admin, …).
        </p>
      </div>
    </AppShell>
  );
}
