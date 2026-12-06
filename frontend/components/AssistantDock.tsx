"use client";

import { useEffect, useRef, useState } from "react";
import { MessageCircle, Send, X, Sparkles } from "lucide-react";
import { apiPost } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { AssistantMarkdown } from "@/components/AssistantMarkdown";
import { VoiceButton } from "@/components/VoiceButton";

type Msg = {
  role: "user" | "assistant";
  text: string;
  citations?: string[];
  approval?: { action: string; po_id?: string; payable_id?: string; summary: string } | null;
  suggestions?: string[];
  agents_used?: string[];
};

type ChatResp = {
  answer: string;
  citations: string[];
  approval?: Msg["approval"];
  suggestions?: string[];
  locale?: string;
  agents_used?: string[];
  mode?: string;
};

const STARTERS_DEMO_EN = [
  "What’s today’s priority?",
  "What’s running low?",
  "Who do we owe this week?",
  "Compare cooking oil suppliers",
  "Oil kitna stock hai?",
];
const STARTERS_DEMO_UR = [
  "آج کیا ترجیح ہے؟",
  "کونسا مال کم ہے؟",
  "کس کو کتنا دینا ہے؟",
  "ککنگ آئل سپلائر موازنہ",
  "Dahi ka stock batao",
];
const STARTERS_OWN_EN = [
  "What’s today’s priority?",
  "List my suppliers",
  "Draft a restock order",
  "Who do we owe this week?",
  "How do I add a supplier?",
];
const STARTERS_OWN_UR = [
  "آج کیا ترجیح ہے؟",
  "Mere suppliers dikhao",
  "Restock order draft karo",
  "کس کو کتنا دینا ہے؟",
  "Supplier kaise add karun?",
];

export function AssistantDock() {
  const { user } = useAuth();
  const isDemo = user?.workspace === "demo" || user?.store_id === "store-demo-lahore";
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [urdu, setUrdu] = useState(false);
  const [log, setLog] = useState<Msg[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  const starters = urdu
    ? isDemo
      ? STARTERS_DEMO_UR
      : STARTERS_OWN_UR
    : isDemo
      ? STARTERS_DEMO_EN
      : STARTERS_OWN_EN;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [log, open]);

  async function send(raw?: string) {
    const msg = (raw ?? input).trim();
    if (!msg || busy) return;
    setInput("");
    const history = log.slice(-8).map((m) => ({ role: m.role, content: m.text }));
    setLog((l) => [...l, { role: "user", text: msg }]);
    setBusy(true);
    try {
      const res = await apiPost<ChatResp>("/api/assistant/chat", {
        message: msg,
        locale: urdu ? "ur" : "en",
        history,
      });
      setLog((l) => [
        ...l,
        {
          role: "assistant",
          text: res.answer,
          citations: res.citations,
          approval: res.approval,
          suggestions: res.suggestions,
          agents_used: res.agents_used,
        },
      ]);
      // Reply language stays under the header toggle — do not flip EN → اردو from API.
    } catch (e) {
      setLog((l) => [
        ...l,
        {
          role: "assistant",
          text: e instanceof Error ? e.message : "Assistant unavailable — check connection.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function handleApproval(a: NonNullable<Msg["approval"]>) {
    setBusy(true);
    try {
      if (a.action === "approve_and_send_po" && a.po_id) {
        const res = await apiPost<{ whatsapp?: { wa_me_link?: string } }>(
          `/api/purchase-orders/${a.po_id}/approve`,
          { approved_by: "manager" }
        );
        const link = res.whatsapp?.wa_me_link;
        setLog((l) => [
          ...l,
          {
            role: "assistant",
            text: link
              ? `${urdu ? "آرڈر منظور۔ WhatsApp کھولیں:" : "Order approved. Open WhatsApp:"}\n${link}`
              : urdu
                ? "آرڈر منظور ہو گیا۔"
                : "Order approved.",
          },
        ]);
        if (link) window.open(link, "_blank");
      } else if (a.action === "record_payment" && a.payable_id) {
        await apiPost(`/api/payables/${a.payable_id}/pay`, { decided_by: "owner" });
        setLog((l) => [
          ...l,
          { role: "assistant", text: urdu ? "ادائیگی ریکارڈ ہو گئی۔" : "Payment recorded after your approval." },
        ]);
      }
    } catch (e) {
      setLog((l) => [
        ...l,
        { role: "assistant", text: e instanceof Error ? e.message : "Approval failed" },
      ]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="fixed bottom-4 end-4 z-40 flex h-14 w-14 items-center justify-center rounded-full bg-[var(--color-navy)] text-white shadow-lg shadow-slate-900/20 transition hover:scale-[1.03] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
        aria-label="Open VIZENT assistant"
      >
        {open ? <X className="h-5 w-5" /> : <MessageCircle className="h-5 w-5" />}
      </button>
      {open && (
        <section
          aria-label="VIZENT assistant"
          className="fixed bottom-20 end-4 z-40 flex h-[min(560px,70vh)] w-[min(100vw-1.5rem,400px)] flex-col overflow-hidden rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-2xl"
          dir={urdu ? "rtl" : "ltr"}
        >
          <header className="flex items-center justify-between gap-2 border-b border-[var(--color-border)] bg-[linear-gradient(135deg,#0B1F3A,#0F9D9A)] px-3 py-2.5 text-white">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 opacity-90" aria-hidden />
              <div>
                <div className="text-sm font-semibold">VIZENT Assistant</div>
                <div className="text-[10px] opacity-80">EN · Roman Urdu · اردو · mic</div>
              </div>
            </div>
            <div className="flex items-center gap-1" role="group" aria-label="Reply language">
              <button
                type="button"
                onClick={() => setUrdu(false)}
                aria-pressed={!urdu}
                className={`rounded-md px-2 py-1 text-[10px] font-semibold ${
                  !urdu ? "bg-white text-[var(--color-navy)]" : "bg-white/15 text-white/90"
                }`}
              >
                Reply: EN
              </button>
              <button
                type="button"
                onClick={() => setUrdu(true)}
                aria-pressed={urdu}
                className={`rounded-md px-2 py-1 text-[10px] font-semibold ${
                  urdu ? "bg-white text-[var(--color-navy)]" : "bg-white/15 text-white/90"
                }`}
              >
                Reply: اردو
              </button>
            </div>
          </header>

          <div className="flex-1 space-y-3 overflow-y-auto p-3 text-sm">
            {log.length === 0 && (
              <div className="space-y-3 vizent-rise">
                <p className="text-[var(--color-text-muted)]">
                  {urdu
                    ? "سپر مارکیٹ آپریشنز کے بارے میں پوچھیں — میں اسٹاک، آرڈر، ادائیگیاں اور مسائل دیکھ کر جواب دوں گا۔"
                    : "Ask about stock, orders, payables, or today’s priorities. I read live store data — you approve anything that commits."}
                </p>
                <div className="flex flex-wrap gap-2">
                  {starters.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => void send(s)}
                      className="rounded-full border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-1.5 text-xs text-[var(--color-navy)] hover:border-[var(--color-teal)]"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {log.map((m, i) => (
              <div key={i} className="vizent-rise space-y-2">
                <div
                  className={`rounded-2xl px-3 py-2 leading-relaxed ${
                    m.role === "user"
                      ? "ms-8 whitespace-pre-wrap bg-[var(--color-navy)] text-white"
                      : "me-4 bg-[#E8F6F5] text-[var(--color-text)]"
                  }`}
                >
                  {m.role === "assistant" ? <AssistantMarkdown text={m.text} /> : m.text}
                </div>
                {m.approval && (m.approval.po_id || m.approval.payable_id) && (
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleApproval(m.approval!)}
                      className="rounded-lg bg-[var(--color-teal)] px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
                    >
                      {m.approval.summary || (urdu ? "منظور کریں" : "Approve")}
                    </button>
                    {m.approval.po_id && (
                      <a
                        href="/approvals"
                        className="rounded-lg border px-3 py-2 text-xs text-[var(--color-navy)]"
                      >
                        {urdu ? "Edit number / message" : "Edit recipient & message"}
                      </a>
                    )}
                  </div>
                )}
                {m.suggestions && m.suggestions.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {m.suggestions.map((s) => (
                      <button
                        key={s}
                        type="button"
                        onClick={() => void send(s)}
                        className="rounded-full border border-[var(--color-border)] px-2.5 py-1 text-[11px] text-[var(--color-text-muted)] hover:border-[var(--color-teal)]"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                )}
                {m.role === "assistant" && (m.agents_used?.length || m.citations?.length) ? (
                  <p className="text-[10px] text-[var(--color-text-subtle)]">
                    {m.agents_used?.length
                      ? `${urdu ? "ایجنٹس" : "Agents"}: ${m.agents_used.slice(0, 4).join(" · ")}`
                      : null}
                    {m.citations?.length
                      ? ` · ${urdu ? "ریکارڈز" : "Records"} ${m.citations.slice(0, 3).join(" · ")}`
                      : null}
                  </p>
                ) : null}
              </div>
            ))}
            {busy && (
              <p className="text-xs text-[var(--color-teal)]">
                {urdu ? "دیکھ رہا ہوں…" : "Checking live data…"}
              </p>
            )}
            <div ref={bottomRef} />
          </div>

          <form
            className="flex gap-2 border-t border-[var(--color-border)] p-2.5"
            onSubmit={(e) => {
              e.preventDefault();
              void send();
            }}
          >
            <input
              className="min-w-0 flex-1 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2.5 text-sm outline-none focus:border-[var(--color-teal)]"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                urdu
                  ? "بولیں یا لکھیں — انگریزی / اردو / Roman…"
                  : "Speak or type — English / Urdu / Roman…"
              }
              aria-label="Message"
              disabled={busy}
            />
            <VoiceButton
              tone="onLight"
              preferUrdu={urdu}
              disabled={busy}
              onHeard={(t) => {
                setInput(t);
                void send(t);
              }}
            />
            <button
              type="submit"
              disabled={busy}
              className="rounded-xl bg-[var(--color-navy)] px-3.5 text-white disabled:opacity-50"
              aria-label="Send"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </section>
      )}
    </>
  );
}
