const styles: Record<string, string> = {
  healthy: "bg-green-100 text-green-800",
  attention: "bg-amber-100 text-amber-900",
  attention_needed: "bg-amber-100 text-amber-900",
  stockout_risk: "bg-red-100 text-red-800",
  action_required: "bg-red-100 text-red-800",
  draft: "bg-slate-100 text-slate-800",
  sent: "bg-blue-100 text-blue-800",
  received: "bg-green-100 text-green-800",
  open: "bg-amber-100 text-amber-900",
  paid: "bg-green-100 text-green-800",
  overdue: "bg-red-100 text-red-800",
  needs_review: "bg-amber-100 text-amber-900",
  uploaded: "bg-slate-100 text-slate-800",
  posted: "bg-green-100 text-green-800",
};

export function StatusBadge({ status }: { status: string }) {
  const label = status.replaceAll("_", " ");
  return (
    <span
      className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-medium ${styles[status] || "bg-slate-100 text-slate-700"}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {label}
    </span>
  );
}
