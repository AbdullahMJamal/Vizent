"use client";

import { Info } from "lucide-react";

type Props = {
  label: string;
};

export function DemoBanner({ label }: Props) {
  return (
    <div
      role="status"
      className="flex items-center gap-2 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-sm text-[var(--color-text-muted)]"
    >
      <Info className="h-4 w-4 shrink-0 text-[var(--color-info)]" aria-hidden />
      <span>{label}</span>
    </div>
  );
}
