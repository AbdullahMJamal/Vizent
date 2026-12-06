"use client";

export function Flash({
  message,
  tone = "info",
}: {
  message: string;
  tone?: "info" | "success" | "error";
}) {
  if (!message) return null;
  const styles =
    tone === "error"
      ? "border-[var(--color-error)] bg-red-50 text-[var(--color-error)]"
      : tone === "success"
        ? "border-[var(--color-success)] bg-emerald-50 text-[var(--color-success)]"
        : "border-[var(--color-info)] bg-sky-50 text-[var(--color-info)]";
  return (
    <p role="status" className={`rounded-lg border px-3 py-2 text-sm ${styles}`}>
      {message}
    </p>
  );
}

export function toneFromMessage(msg: string): "info" | "success" | "error" {
  const m = msg.toLowerCase();
  if (
    m.includes("fail") ||
    m.includes("error") ||
    m.includes("wrong") ||
    m.includes("invalid") ||
    m.includes("must") ||
    m.includes("missing") ||
    m.includes("not found") ||
    m.includes("unavailable") ||
    m.includes("permission") ||
    m.includes("sign in")
  ) {
    return "error";
  }
  if (m.includes("approved") || m.includes("drafted") || m.includes("recorded") || m.includes("saved") || m.includes("created")) {
    return "success";
  }
  return "info";
}
