"use client";

import { AppShell } from "@/components/AppShell";

const items = [
  "Full org_id isolation + Firestore security rules for every collection",
  "Firebase Auth, invitations, password reset, email verification",
  "CSV/Excel import agent (A10) + onboarding wizard",
  "Platform Admin console (orgs, usage, agent explorer, flags)",
  "Public marketing / pricing front door",
  "Cloud Scheduler nightly verifier + daily brief (A11)",
  "Pricing & margin agent (A7), Expiry agent (A8), barcode receiving (A5)",
  "WhatsApp Business API two-way (currently click-to-chat only)",
  "PWA install + evaluation harness of 15 invoices",
];

export default function RoadmapPage() {
  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 vizent-rise">
        <div>
          <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Roadmap</h1>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            Honest backlog — not in the live product yet. Judges: Tier A demo loop is what works today.
          </p>
        </div>
        <ul className="space-y-2">
          {items.map((t) => (
            <li key={t} className="vizent-panel rounded-xl px-4 py-3 text-sm text-[var(--color-text-muted)]">
              {t}
            </li>
          ))}
        </ul>
      </div>
    </AppShell>
  );
}
