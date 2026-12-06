"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  AlertTriangle,
  CheckSquare,
  Package,
  Truck,
  Wallet,
  ListOrdered,
  MessageCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ApiStatus } from "@/components/ApiStatus";
import { Flash } from "@/components/Flash";
import { apiGet } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Strip = {
  stock_value: number;
  stockout_risk: number;
  open_pos: number;
  overdue_payables: number;
  exceptions_action: number;
};

type Inbox = {
  count: number;
  purchase_orders: { id: string; supplier_name?: string; totals?: number }[];
  invoices: { id: string; status: string }[];
  overdue_payables: { id: string; supplier_id: string; amount: number; due_date: string }[];
};

const DEMO_STEPS = [
  { n: 1, href: "/inventory", title: "Stock", detail: "Cooking oil near stockout (~2 days cover)" },
  { n: 2, href: "/approvals", title: "Approvals", detail: "Draft / edit PO · WhatsApp send" },
  { n: 3, href: "/receiving", title: "Receiving", detail: "INV-DEMO-PLANTED → match → claim → approve" },
  { n: 4, href: "/value-ledger", title: "Value Ledger", detail: "See PKR caught from exceptions" },
  { n: 5, href: "/", title: "Assistant", detail: "Ask: Humein kis supplier ko is hafte kitna dena hai?" },
];

export default function OverviewPage() {
  const { user } = useAuth();
  const [strip, setStrip] = useState<Strip | null>(null);
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const [err, setErr] = useState("");
  const isDemo = user?.workspace === "demo" || user?.store_id === "store-demo-lahore";
  const storeLabel = (user?.store_name || user?.store_id || "Your store").trim().toUpperCase();

  useEffect(() => {
    Promise.all([
      apiGet<{ strip: Strip }>("/api/control-tower"),
      apiGet<Inbox>("/api/approvals/inbox"),
    ])
      .then(([tower, approvals]) => {
        setStrip(tower.strip);
        setInbox(approvals);
      })
      .catch((e) => setErr(e instanceof Error ? e.message : "Could not load overview"));
  }, []);

  const isEmpty =
    !isDemo &&
    !!strip &&
    strip.stock_value === 0 &&
    strip.stockout_risk === 0 &&
    strip.open_pos === 0 &&
    strip.overdue_payables === 0 &&
    strip.exceptions_action === 0 &&
    (inbox?.count ?? 0) === 0;

  const nextActions: { href: string; title: string; detail: string; urgent?: boolean }[] = [];
  if (inbox?.purchase_orders?.[0]) {
    const po = inbox.purchase_orders[0];
    nextActions.push({
      href: "/approvals",
      title: `Approve order · ${po.supplier_name || po.id}`,
      detail: `Rs ${Number(po.totals || 0).toLocaleString()} waiting — edit qty / WhatsApp before send`,
      urgent: true,
    });
  }
  if (inbox?.invoices?.[0]) {
    nextActions.push({
      href: "/receiving",
      title: `Review invoice · ${inbox.invoices[0].id}`,
      detail: `Status: ${inbox.invoices[0].status}`,
      urgent: true,
    });
  }
  if (inbox?.overdue_payables?.[0]) {
    const p = inbox.overdue_payables[0];
    nextActions.push({
      href: "/approvals",
      title: `Overdue payment · ${p.supplier_id}`,
      detail: `Rs ${p.amount.toLocaleString()} due ${p.due_date}`,
      urgent: true,
    });
  }
  if (strip && strip.stockout_risk > 0) {
    nextActions.push({
      href: "/inventory",
      title: `${strip.stockout_risk} items near stockout`,
      detail: "Open Stock or ask the assistant to draft a restock order",
    });
  }
  if (isEmpty) {
    nextActions.push({
      href: "/purchasing",
      title: "Add supplier & create order",
      detail: "Bootstrap your store — then WhatsApp send and receive the invoice",
      urgent: true,
    });
  }
  if (isDemo || (strip && (strip.exceptions_action > 0 || strip.stock_value > 0))) {
    nextActions.push({
      href: "/value-ledger",
      title: "Value Ledger",
      detail: "PKR caught from invoice exceptions and claims",
    });
  }

  return (
    <AppShell>
      <div className="space-y-7 vizent-rise">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--color-teal)]">Today</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-wide text-[var(--color-navy)] md:text-4xl">
              {storeLabel}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-muted)]">
              Agents draft orders, check invoices, and flag money due. You approve what commits cash or stock.
            </p>
          </div>
          <Link
            href="/approvals"
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--color-teal)] px-4 py-2.5 text-sm font-semibold text-white shadow-sm"
          >
            Approvals{inbox?.count ? ` (${inbox.count})` : ""} <ArrowRight className="h-4 w-4" />
          </Link>
        </header>

        <ApiStatus />
        {err && <Flash message={err} tone="error" />}

        {isDemo && (
          <section className="overflow-hidden rounded-2xl border border-[var(--color-navy)]/10 bg-[var(--color-navy)] text-white">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 px-5 py-3">
              <div className="flex items-center gap-2">
                <ListOrdered className="h-4 w-4 text-[var(--color-cyan)]" />
                <h2 className="text-sm font-semibold tracking-wide">Demo walkthrough</h2>
              </div>
              <p className="text-[11px] text-white/55">~3 minutes · judges path</p>
            </div>
            <ol className="divide-y divide-white/10">
              {DEMO_STEPS.map((step) => (
                <li key={step.n}>
                  <Link
                    href={step.href}
                    className="flex items-start gap-3 px-5 py-3 transition hover:bg-white/5"
                  >
                    <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--color-cyan)]/20 text-xs font-bold text-[var(--color-cyan)]">
                      {step.n}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium">{step.title}</span>
                      <span className="block text-xs text-white/60">{step.detail}</span>
                    </span>
                    <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-white/40" />
                  </Link>
                </li>
              ))}
            </ol>
            <div className="flex items-center gap-2 border-t border-white/10 px-5 py-2.5 text-[11px] text-white/55">
              <MessageCircle className="h-3.5 w-3.5 text-[var(--color-cyan)]" />
              Open the assistant (bottom-right) for step 5 — English, Urdu, or Roman Urdu.
            </div>
          </section>
        )}

        {isEmpty && (
          <div className="vizent-panel rounded-2xl p-5">
            <p className="font-medium text-[var(--color-navy)]">Your store is empty</p>
            <p className="mt-1 text-sm text-[var(--color-text-muted)]">
              No stock, orders, or payables yet. Add a supplier and draft a PO on Orders, then upload the invoice under Receiving.
              For the Gulberg sample, sign out → View demo store.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Link
                href="/purchasing"
                className="rounded-lg bg-[var(--color-teal)] px-3 py-2 text-sm font-semibold text-white"
              >
                Open Orders
              </Link>
              <Link href="/receiving" className="rounded-lg border px-3 py-2 text-sm">
                Receiving
              </Link>
            </div>
          </div>
        )}

        {strip && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {[
              { label: "Stock value", value: `Rs ${Math.round(strip.stock_value).toLocaleString()}`, href: "/inventory" },
              { label: "Near stockout", value: String(strip.stockout_risk), href: "/inventory" },
              { label: "Open orders", value: String(strip.open_pos), href: "/purchasing" },
              { label: "Overdue", value: String(strip.overdue_payables), href: "/payables" },
              { label: "Needs action", value: String(strip.exceptions_action), href: "/control-tower" },
            ].map((m, i) => (
              <Link
                key={m.label}
                href={m.href}
                className="vizent-panel rounded-2xl px-4 py-3.5 transition hover:border-[var(--color-teal)]"
                style={{ animationDelay: `${i * 40}ms` }}
              >
                <p className="text-[10px] font-medium uppercase tracking-wide text-[var(--color-text-subtle)]">
                  {m.label}
                </p>
                <p className="mt-1.5 text-2xl font-semibold tabular-nums tracking-tight text-[var(--color-navy)]">
                  {m.value}
                </p>
              </Link>
            ))}
          </div>
        )}

        <section className="space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-[var(--color-warning)]" />
            <h2 className="text-lg font-semibold text-[var(--color-navy)]">Do next</h2>
          </div>
          {nextActions.length === 0 && (
            <p className="vizent-panel rounded-2xl p-4 text-sm text-[var(--color-text-muted)]">
              Nothing urgent. Ask the assistant “What’s running low?” or open Stock.
            </p>
          )}
          {nextActions.map((a) => (
            <Link
              key={a.title}
              href={a.href}
              className={`vizent-panel flex items-start justify-between gap-3 rounded-2xl p-4 transition hover:border-[var(--color-teal)] ${
                a.urgent ? "border-[var(--color-warning)]/40" : ""
              }`}
            >
              <div>
                <p className="font-medium text-[var(--color-navy)]">{a.title}</p>
                <p className="mt-0.5 text-sm text-[var(--color-text-muted)]">{a.detail}</p>
              </div>
              <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-[var(--color-teal)]" />
            </Link>
          ))}
        </section>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { href: "/purchasing", icon: Truck, title: "Orders", body: "Add suppliers, draft POs, WhatsApp send" },
            { href: "/approvals", icon: CheckSquare, title: "Approvals", body: "Edit & send orders, pay, review invoices" },
            { href: "/inventory", icon: Package, title: "Stock", body: "Days of cover and low-stock items" },
            { href: "/payables", icon: Wallet, title: "Money", body: "Who you owe this week" },
          ].map((c) => (
            <Link
              key={c.href}
              href={c.href}
              className="vizent-panel group rounded-2xl p-4 transition hover:border-[var(--color-teal)]"
            >
              <c.icon className="h-5 w-5 text-[var(--color-teal)]" />
              <h3 className="mt-2 font-semibold text-[var(--color-navy)] group-hover:text-[var(--color-teal)]">
                {c.title}
              </h3>
              <p className="mt-1 text-sm text-[var(--color-text-muted)]">{c.body}</p>
            </Link>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
