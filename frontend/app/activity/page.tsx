"use client";

import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiGet } from "@/lib/api";

type Run = {
  id: string;
  agent: string;
  action: string;
  reason?: string;
  actor?: string;
  timestamp?: string;
};

export default function ActivityPage() {
  const [items, setItems] = useState<Run[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiGet<{ items: Run[] }>("/api/activity")
      .then((d) => setItems(d.items))
      .catch((e) => setErr(e.message));
  }, []);

  return (
    <AppShell>
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold text-[var(--color-navy)]">Activity</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Business audit trail — agent, action, reason, actor.</p>
        {err && <p className="text-sm text-[var(--color-error)]">{err}</p>}
        <ul className="space-y-2">
          {items.map((r) => (
            <li key={r.id} className="border border-[var(--color-border)] bg-[var(--color-surface)] p-3 text-sm">
              <div className="flex flex-wrap justify-between gap-2">
                <span className="font-medium">
                  {r.agent} · {r.action}
                </span>
                <span className="text-xs text-[var(--color-text-subtle)]">{r.timestamp}</span>
              </div>
              <p className="text-[var(--color-text-muted)]">{r.reason}</p>
              <p className="text-xs">Actor: {r.actor || "system"}</p>
            </li>
          ))}
          {items.length === 0 && !err && <p className="text-sm">No activity yet.</p>}
        </ul>
      </div>
    </AppShell>
  );
}
