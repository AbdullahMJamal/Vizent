"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { brand } from "@/lib/brand";
import { rememberedEmail, useAuth } from "@/lib/auth";
import { apiPost } from "@/lib/api";

type Mode = "signin" | "signup";

export default function LoginPage() {
  const { user, ready, login, enterDemo } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [storeName, setStoreName] = useState("");
  const [city, setCity] = useState("Lahore");
  const [remember, setRemember] = useState(true);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setEmail(rememberedEmail());
  }, []);

  useEffect(() => {
    if (ready && user) router.replace("/");
  }, [ready, user, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      if (mode === "signup") {
        const res = await apiPost<{ token: string; user: { email: string; name: string; role: string; store_id?: string } }>(
          "/api/auth/signup",
          {
            email,
            password,
            full_name: fullName,
            store_name: storeName,
            city,
            remember,
          }
        );
        localStorage.removeItem("vizent_token");
        sessionStorage.removeItem("vizent_token");
        if (remember) {
          localStorage.setItem("vizent_token", res.token);
          localStorage.setItem("vizent_remember_email", email);
        } else {
          sessionStorage.setItem("vizent_token", res.token);
        }
        window.location.href = "/";
        return;
      }
      await login(email, password, remember);
      router.replace("/");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed");
    } finally {
      setBusy(false);
    }
  }

  async function onDemo() {
    setBusy(true);
    setErr("");
    try {
      await enterDemo();
      router.replace("/");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Could not open demo");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-md vizent-rise">
        <div className="mb-6 text-center">
          <div className="mx-auto inline-flex items-center justify-center rounded-2xl bg-[var(--color-navy)] px-5 py-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/sidebar.svg" alt={brand.name} className="h-10 w-auto" />
          </div>
          <p className="mt-3 text-sm text-[var(--color-text-muted)]">{brand.tagline}</p>
        </div>

        <div className="mb-3 grid grid-cols-2 gap-1 rounded-xl bg-[var(--color-surface)] p-1 border border-[var(--color-border)]">
          <button
            type="button"
            onClick={() => setMode("signin")}
            className={`rounded-lg py-2 text-sm font-medium ${mode === "signin" ? "bg-[var(--color-navy)] text-white" : "text-[var(--color-text-muted)]"}`}
          >
            Sign in
          </button>
          <button
            type="button"
            onClick={() => setMode("signup")}
            className={`rounded-lg py-2 text-sm font-medium ${mode === "signup" ? "bg-[var(--color-navy)] text-white" : "text-[var(--color-text-muted)]"}`}
          >
            Create store
          </button>
        </div>

        <form onSubmit={onSubmit} className="vizent-panel space-y-3 rounded-2xl p-6">
          {mode === "signup" && (
            <>
              <Field label="Your name" value={fullName} onChange={setFullName} required />
              <Field label="Store name" value={storeName} onChange={setStoreName} required placeholder="e.g. Al-Madina Mart Gulberg" />
              <Field label="City" value={city} onChange={setCity} />
            </>
          )}
          <Field label="Email (Gmail or any)" type="email" value={email} onChange={setEmail} required autoComplete="username" />
          <Field label="Password" type="password" value={password} onChange={setPassword} required autoComplete={mode === "signup" ? "new-password" : "current-password"} />
          <label className="flex items-center gap-2 text-sm text-[var(--color-text-muted)]">
            <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
            Remember me on this device
          </label>
          {err && (
            <p role="alert" className="rounded-lg border border-[var(--color-error)] bg-red-50 px-3 py-2 text-sm text-[var(--color-error)]">
              {err}
            </p>
          )}
          {mode === "signup" && (
            <p className="text-[11px] text-[var(--color-text-subtle)]">
              Creates an empty store for you. Sample Gulberg data is only via View demo.
            </p>
          )}
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-[var(--color-navy)] py-2.5 text-sm font-semibold text-white disabled:opacity-50"
          >
            {busy ? "Please wait…" : mode === "signup" ? "Create my store" : "Sign in"}
          </button>
        </form>

        <div className="mt-4 rounded-2xl border border-dashed border-[var(--color-border)] bg-[var(--color-surface)]/80 p-4 text-center">
          <p className="text-xs text-[var(--color-text-muted)]">
            Judges and walkthroughs: open the seeded Gulberg, Lahore store without signing in.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={() => void onDemo()}
            className="mt-3 w-full rounded-lg border border-[var(--color-navy)] bg-white py-2.5 text-sm font-semibold text-[var(--color-navy)] disabled:opacity-50"
          >
            View demo store
          </button>
        </div>
      </div>
    </div>
  );
}

function Field({
  label,
  value,
  onChange,
  type = "text",
  required,
  placeholder,
  autoComplete,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  type?: string;
  required?: boolean;
  placeholder?: string;
  autoComplete?: string;
}) {
  return (
    <div>
      <label className="text-xs font-medium text-[var(--color-text-subtle)]">{label}</label>
      <input
        type={type}
        required={required}
        value={value}
        placeholder={placeholder}
        autoComplete={autoComplete}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2.5 text-sm text-[var(--color-text)] placeholder:text-[var(--color-text-subtle)]"
      />
    </div>
  );
}
