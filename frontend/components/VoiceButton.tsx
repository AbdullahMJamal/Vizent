"use client";

import { useEffect, useRef, useState } from "react";
import { Mic, Square } from "lucide-react";

export type VoiceLang = "en" | "roman" | "ur";

// #region agent log
function dbgVoice(
  hypothesisId: string,
  location: string,
  message: string,
  data: Record<string, unknown> = {},
) {
  const payload = {
    sessionId: "67c5f4",
    runId: "voice-pre",
    hypothesisId,
    location,
    message,
    data: {
      ...data,
      online: typeof navigator !== "undefined" ? navigator.onLine : null,
      secureContext: typeof window !== "undefined" ? window.isSecureContext : null,
      ua: typeof navigator !== "undefined" ? navigator.userAgent.slice(0, 120) : null,
    },
    timestamp: Date.now(),
  };
  try {
    const w = window as unknown as { __VOICE_DBG?: unknown[] };
    w.__VOICE_DBG = [...(w.__VOICE_DBG || []).slice(-40), payload];
  } catch {
    /* ignore */
  }
  fetch("http://127.0.0.1:7522/ingest/26bd5dd8-231d-4d62-b430-342e2ae026ec", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "67c5f4" },
    body: JSON.stringify(payload),
  }).catch(() => {});
}
// #endregion

type SpeechRec = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: { error?: string; message?: string }) => void) | null;
  onend: (() => void) | null;
  onstart: (() => void) | null;
};

type SpeechRecognitionEventLike = {
  resultIndex: number;
  results: ArrayLike<{
    isFinal: boolean;
    0: { transcript: string; confidence: number };
  }>;
};

const LANG_LABEL: Record<VoiceLang, string> = {
  en: "EN",
  roman: "Roman",
  ur: "اردو",
};

/** Browsers often lack en-PK / ur-PK — cascade through realistic alternatives. */
function langCandidates(mode: VoiceLang): string[] {
  if (mode === "ur") return ["ur-PK", "ur-IN", "ur", "hi-IN"];
  // Roman Urdu is Latin script — English ASR engines handle it best
  if (mode === "roman") return ["en-IN", "en-PK", "en-GB", "en-US", "en"];
  return ["en-PK", "en-IN", "en-US", "en-GB", "en"];
}

function getSpeechRecognitionCtor(): (new () => SpeechRec) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRec;
    webkitSpeechRecognition?: new () => SpeechRec;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

async function ensureMicPermission(): Promise<boolean> {
  if (!navigator.mediaDevices?.getUserMedia) {
    // #region agent log
    dbgVoice("C", "VoiceButton.tsx:ensureMic", "no_mediaDevices", {});
    // #endregion
    return true;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const tracks = stream.getTracks().map((t) => ({ kind: t.kind, label: t.label?.slice(0, 40), readyState: t.readyState }));
    stream.getTracks().forEach((t) => t.stop());
    // #region agent log
    dbgVoice("C", "VoiceButton.tsx:ensureMic", "mic_ok", { tracks });
    // #endregion
    return true;
  } catch (e) {
    // #region agent log
    dbgVoice("C", "VoiceButton.tsx:ensureMic", "mic_fail", {
      err: e instanceof Error ? e.name : String(e),
    });
    // #endregion
    return false;
  }
}

function friendlyError(code: string | undefined, mode: VoiceLang): string {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "Mic blocked — allow microphone for this site";
    case "no-speech":
      return mode === "ur" ? "آواز نہیں سنی — دوبارہ بولیں" : "No speech heard — try again";
    case "audio-capture":
      return "No microphone found";
    case "network":
      return "Speech service offline — check connection";
    case "language-not-supported":
      return "Language pack missing — try EN or Roman";
    case "aborted":
      return "";
    default:
      return mode === "ur" ? "مائیک نہیں چلا — ٹائپ کریں" : "Couldn’t hear — try again or type";
  }
}

/**
 * Push-to-talk Web Speech STT.
 * Modes: English, Roman Urdu (Latin), Urdu script — orchestrator already understands all three in text.
 */
export function VoiceButton({
  onHeard,
  preferUrdu,
  disabled,
  tone = "onDark",
}: {
  onHeard: (transcript: string) => void;
  preferUrdu?: boolean;
  disabled?: boolean;
  /** Header is dark; composer bar is light. */
  tone?: "onDark" | "onLight";
}) {
  const [mode, setMode] = useState<VoiceLang>(preferUrdu ? "ur" : "roman");
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [err, setErr] = useState("");
  const [supported, setSupported] = useState(true);

  const recRef = useRef<SpeechRec | null>(null);
  const modeRef = useRef(mode);
  const candIdxRef = useRef(0);
  const finalRef = useRef("");
  const interimRef = useRef("");
  const startingRef = useRef(false);
  const heardRef = useRef(false);

  useEffect(() => {
    modeRef.current = mode;
  }, [mode]);

  useEffect(() => {
    setMode(preferUrdu ? "ur" : "roman");
  }, [preferUrdu]);

  useEffect(() => {
    setSupported(!!getSpeechRecognitionCtor());
    return () => {
      try {
        recRef.current?.abort();
      } catch {
        /* ignore */
      }
      recRef.current = null;
    };
  }, []);

  function stop() {
    startingRef.current = false;
    try {
      recRef.current?.stop();
    } catch {
      try {
        recRef.current?.abort();
      } catch {
        /* ignore */
      }
    }
    setListening(false);
  }

  function startWithCandidate(SR: new () => SpeechRec, candidates: string[], idx: number) {
    if (idx >= candidates.length) {
      // #region agent log
      dbgVoice("D", "VoiceButton.tsx:startWithCandidate", "candidates_exhausted", {
        candidates,
        mode: modeRef.current,
      });
      // #endregion
      setListening(false);
      startingRef.current = false;
      setErr("Speech language not supported in this browser — type instead");
      return;
    }
    candIdxRef.current = idx;
    try {
      recRef.current?.abort();
      // #region agent log
      dbgVoice("B", "VoiceButton.tsx:startWithCandidate", "aborted_previous", {
        idx,
        lang: candidates[idx],
      });
      // #endregion
    } catch {
      /* ignore */
    }

    const rec = new SR();
    recRef.current = rec;
    rec.lang = candidates[idx];
    rec.continuous = false;
    rec.interimResults = true;
    rec.maxAlternatives = 3;
    finalRef.current = "";
    interimRef.current = "";
    heardRef.current = false;
    setInterim("");
    setErr("");

    // #region agent log
    dbgVoice("A", "VoiceButton.tsx:startWithCandidate", "starting", {
      idx,
      lang: candidates[idx],
      candidates,
      mode: modeRef.current,
    });
    // #endregion

    rec.onstart = () => {
      startingRef.current = false;
      setListening(true);
      // #region agent log
      dbgVoice("A", "VoiceButton.tsx:onstart", "started", { lang: candidates[idx], idx });
      // #endregion
    };

    rec.onresult = (ev) => {
      let interimText = "";
      let finalText = finalRef.current;
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const piece = ev.results[i][0]?.transcript || "";
        if (ev.results[i].isFinal) finalText += piece;
        else interimText += piece;
      }
      finalRef.current = finalText;
      interimRef.current = interimText;
      setInterim((finalText + interimText).trim());
      // #region agent log
      dbgVoice("A", "VoiceButton.tsx:onresult", "result", {
        lang: candidates[idx],
        finalLen: finalText.trim().length,
        interimLen: interimText.trim().length,
      });
      // #endregion
    };

    rec.onerror = (ev) => {
      const code = ev?.error || "";
      // #region agent log
      dbgVoice("A", "VoiceButton.tsx:onerror", "error", {
        code,
        message: ev?.message || null,
        lang: candidates[idx],
        idx,
        willCascadeLang: code === "language-not-supported",
        willShowNetworkMsg: code === "network",
      });
      // #endregion
      if (code === "language-not-supported") {
        startWithCandidate(SR, candidates, idx + 1);
        return;
      }
      if (code === "aborted") {
        // #region agent log
        dbgVoice("B", "VoiceButton.tsx:onerror", "aborted_ignored", { lang: candidates[idx], idx });
        // #endregion
        setListening(false);
        startingRef.current = false;
        return;
      }
      setListening(false);
      startingRef.current = false;
      const msg = friendlyError(code, modeRef.current);
      if (msg) setErr(msg);
    };

    rec.onend = () => {
      const text = (finalRef.current || interimRef.current).trim();
      // #region agent log
      dbgVoice("E", "VoiceButton.tsx:onend", "ended", {
        lang: candidates[idx],
        idx,
        textLen: text.length,
        hadErrorShown: Boolean(err),
      });
      // #endregion
      setListening(false);
      startingRef.current = false;
      setInterim("");
      interimRef.current = "";
      if (text && !heardRef.current) {
        heardRef.current = true;
        onHeard(text);
      }
      recRef.current = null;
    };

    try {
      startingRef.current = true;
      rec.start();
    } catch (e) {
      // #region agent log
      dbgVoice("B", "VoiceButton.tsx:startWithCandidate", "start_threw", {
        err: e instanceof Error ? e.message : String(e),
        idx,
        lang: candidates[idx],
      });
      // #endregion
      // Often "already started" — retry next language once
      startWithCandidate(SR, candidates, idx + 1);
    }
  }

  async function toggle() {
    if (disabled) return;
    setErr("");

    // #region agent log
    dbgVoice("E", "VoiceButton.tsx:toggle", "click", {
      mode,
      listening,
      starting: startingRef.current,
      disabled: Boolean(disabled),
    });
    // #endregion

    if (listening || startingRef.current) {
      // #region agent log
      dbgVoice("B", "VoiceButton.tsx:toggle", "stop_requested", {
        listening,
        starting: startingRef.current,
      });
      // #endregion
      stop();
      return;
    }

    const SR = getSpeechRecognitionCtor();
    if (!SR) {
      setSupported(false);
      // #region agent log
      dbgVoice("E", "VoiceButton.tsx:toggle", "no_speech_api", {});
      // #endregion
      const typed = window.prompt(
        mode === "ur"
          ? "براؤزر مائیک سپورٹ نہیں کرتا — سوال لکھیں (انگریزی / اردو / Roman):"
          : "This browser has no speech recognition (use Chrome) — type EN / Urdu / Roman Urdu:"
      );
      if (typed?.trim()) onHeard(typed.trim());
      return;
    }

    const ok = await ensureMicPermission();
    if (!ok) {
      setErr("Mic blocked — allow microphone for this site");
      return;
    }

    const candidates = langCandidates(mode);
    startWithCandidate(SR, candidates, 0);
  }

  function cycleMode() {
    if (listening) stop();
    setMode((m) => (m === "en" ? "roman" : m === "roman" ? "ur" : "en"));
    setErr("");
  }

  const chip =
    tone === "onLight"
      ? "border border-[var(--color-border)] bg-[var(--color-bg)] text-[var(--color-navy)]"
      : "bg-white/15 text-white";
  const micIdle =
    tone === "onLight"
      ? "border border-[var(--color-border)] bg-[var(--color-bg)] text-[var(--color-navy)]"
      : "bg-white/15 text-white";
  const hint =
    tone === "onLight" ? "text-[var(--color-text-subtle)]" : "text-white/70";
  const errCls =
    tone === "onLight" ? "text-[var(--color-error)]" : "text-amber-200";
  const interimCls =
    tone === "onLight" ? "text-[var(--color-text-muted)]" : "text-white/85";

  return (
    <span className="relative inline-flex flex-col items-end gap-0.5">
      <span className="inline-flex items-center gap-1">
        <button
          type="button"
          onClick={cycleMode}
          disabled={disabled}
          className={`rounded-md px-1.5 py-1 text-[9px] font-semibold tracking-wide disabled:opacity-50 ${chip}`}
          title="Voice language: English · Roman Urdu · اردو"
          aria-label={`Voice language ${LANG_LABEL[mode]}`}
        >
          {LANG_LABEL[mode]}
        </button>
        <button
          type="button"
          onClick={() => void toggle()}
          disabled={disabled}
          className={`inline-flex items-center gap-1 rounded-md px-2 py-1.5 text-[10px] font-medium disabled:opacity-50 ${
            listening ? "bg-red-500 text-white" : micIdle
          }`}
          aria-pressed={listening}
          title={
            supported
              ? listening
                ? "Stop listening"
                : `Speak in ${mode === "ur" ? "Urdu" : mode === "roman" ? "Roman Urdu" : "English"}`
              : "Speech API unavailable — click to type"
          }
        >
          {listening ? <Square className="h-3.5 w-3.5" /> : <Mic className="h-4 w-4" />}
          {listening ? "Stop" : "Mic"}
        </button>
      </span>
      {listening && interim && (
        <span className={`absolute bottom-full end-0 mb-1 max-w-[220px] truncate rounded bg-black/70 px-2 py-0.5 text-[9px] text-white ${interimCls}`} title={interim}>
          {interim}
        </span>
      )}
      {listening && !interim && (
        <span className={`text-[9px] ${hint}`}>
          {mode === "ur" ? "بولیں…" : mode === "roman" ? "Boliye…" : "Listening…"}
        </span>
      )}
      {err && <span className={`max-w-[200px] text-[9px] leading-tight ${errCls}`}>{err}</span>}
      {!supported && !err && <span className={`text-[9px] ${hint}`}>Use Chrome for mic</span>}
    </span>
  );
}
