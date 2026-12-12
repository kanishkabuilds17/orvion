import { useMemo, useRef, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Download,
  ImagePlus,
  Mic,
  MicOff,
  Plus,
  Send,
  ShieldAlert,
  Sparkles,
  X,
} from "lucide-react";
import type {
  ApprovalRequestItem,
  ChatMessage,
  OrvionPhase,
  SessionItem,
  ToolTrace,
} from "../types";
import { VolumetricNucleus } from "./VolumetricNucleus";

interface CommandDeckProps {
  phase: OrvionPhase;
  phaseDetail: string;
  audioLevel: number;
  isListening: boolean;
  wakeWordEnabled: boolean;
  onToggleListening: () => void;
  onToggleWakeWord: () => void;
  messages: ChatMessage[];
  sessions: SessionItem[];
  activeSessionId: string;
  onSelectSession: (id: string) => void;
  onNewSession: () => void;
  onSendMessage: (text: string, imageDataUrl?: string) => void;
  pendingApproval: ApprovalRequestItem | null;
  onResolveApproval: (approvalId: string, approved: boolean) => void;
}

const SLASH_HINTS = [
  { cmd: "/system", desc: "CPU, RAM, disk, and OS telemetry" },
  { cmd: "/search ", desc: "Live DuckDuckGo web intelligence" },
  { cmd: "/ppt ", desc: "Generate a 16:9 PowerPoint (.pptx) deck" },
  { cmd: "/code ", desc: "Generate Python, TS, or HTML code" },
  { cmd: "/image ", desc: "Render visual concept or AI image" },
  { cmd: "/screen", desc: "Capture live desktop screenshot" },
  { cmd: "/youtube ", desc: "Summarize YouTube video transcript" },
  { cmd: "/remember ", desc: "Persist a fact to SQLite memory" },
  { cmd: "/recall ", desc: "Search stored memories" },
  { cmd: "/open ", desc: "Open URL or whitelisted app (gated)" },
  { cmd: "/artifacts", desc: "List all generated workspace outputs" },
];

const QUICK_ACTIONS = [
  { label: "System Scan", command: "/system" },
  { label: "Capture Screen", command: "/screen" },
  { label: "Web Research", command: "/search latest breakthroughs in autonomous AI agents" },
  { label: "Build Deck", command: "/ppt ORVION System Architecture" },
];

function MessageFormattedText({ text }: { text: string }) {
  const blocks = useMemo(() => text.split(/(```[\s\S]*?```)/g), [text]);
  return (
    <div className="space-y-2 text-[13.5px] leading-relaxed text-[#E8EDF2]">
      {blocks.map((block, idx) => {
        if (block.startsWith("```") && block.endsWith("```")) {
          const inner = block.slice(3, -3).replace(/^[a-zA-Z0-9]+\n/, "");
          return (
            <pre
              key={idx}
              className="p-3 rounded-lg border hairline bg-[#07090D] font-mono text-[11.5px] text-sky-200 overflow-x-auto"
            >
              <code>{inner}</code>
            </pre>
          );
        }
        return block
          .split("\n")
          .filter((line, i, arr) => !(line === "" && arr[i - 1] === ""))
          .map((line, lineIdx) => {
            const cleaned = line.replace(/^###\s+/, "");
            const isHeading = line.startsWith("### ");
            // Render inline **bold**, `code`, and [label](url)
            const parts = cleaned.split(/(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^\)]+\))/g);
            return (
              <p
                key={`${idx}-${lineIdx}`}
                className={isHeading ? "font-display font-semibold text-sm text-sky-300 pt-1" : ""}
              >
                {parts.map((part, pIdx) => {
                  if (part.startsWith("**") && part.endsWith("**")) {
                    return (
                      <strong key={pIdx} className="font-semibold text-white">
                        {part.slice(2, -2)}
                      </strong>
                    );
                  }
                  if (part.startsWith("`") && part.endsWith("`")) {
                    return (
                      <code
                        key={pIdx}
                        className="px-1.5 py-0.5 rounded bg-white/[0.06] font-mono text-[11.5px] text-sky-300"
                      >
                        {part.slice(1, -1)}
                      </code>
                    );
                  }
                  const linkMatch = part.match(/^\[([^\]]+)\]\(([^\)]+)\)$/);
                  if (linkMatch) {
                    return (
                      <a
                        key={pIdx}
                        href={linkMatch[2]}
                        target="_blank"
                        rel="noreferrer"
                        className="text-sky-400 underline decoration-sky-400/40 hover:text-sky-300"
                      >
                        {linkMatch[1]}
                      </a>
                    );
                  }
                  return <span key={pIdx}>{part}</span>;
                })}
              </p>
            );
          });
      })}
    </div>
  );
}

function ToolTraceCard({ trace }: { trace: ToolTrace }) {
  const [open, setOpen] = useState(Boolean(trace.artifact_url));
  const isImage =
    trace.artifact_url &&
    /\.(png|jpg|jpeg|webp)$/i.test(trace.artifact_url);

  return (
    <div className="rounded-lg border hairline bg-[#07090D]/90 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full px-3 py-2 flex items-center justify-between gap-2 text-left hover:bg-white/[0.02] cursor-pointer"
      >
        <div className="flex items-center gap-2 min-w-0">
          {open ? (
            <ChevronDown className="w-3.5 h-3.5 text-[#7D8DA1] shrink-0" />
          ) : (
            <ChevronRight className="w-3.5 h-3.5 text-[#7D8DA1] shrink-0" />
          )}
          <span className="font-mono text-[11px] text-sky-300 truncate">{trace.tool_name}</span>
          <span
            className={`px-1.5 py-0.5 rounded font-mono text-[9.5px] uppercase ${
              trace.success
                ? "bg-emerald-500/10 text-emerald-300"
                : "bg-rose-500/10 text-rose-300"
            }`}
          >
            {trace.success ? "OK" : "ERR"}
          </span>
        </div>
        <span className="font-mono text-[10px] tabular-nums text-[#7D8DA1] shrink-0">
          {trace.duration_ms}ms
        </span>
      </button>

      {open && (
        <div className="px-3 pb-3 pt-1 border-t hairline space-y-2.5">
          <p className="text-xs text-[#7D8DA1]">{trace.summary}</p>
          {isImage && trace.artifact_url && (
            <img
              src={trace.artifact_url}
              alt={trace.tool_name}
              className="max-h-56 rounded-lg border hairline object-contain bg-black"
            />
          )}
          {trace.artifact_url && (
            <a
              href={trace.artifact_url}
              target="_blank"
              rel="noreferrer"
              download
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-sky-400/35 bg-sky-400/10 text-[11px] font-medium text-sky-300 hover:bg-sky-400/20"
            >
              <Download className="w-3 h-3" />
              Download Artifact
            </a>
          )}
        </div>
      )}
    </div>
  );
}

export function CommandDeck({
  phase,
  phaseDetail,
  audioLevel,
  isListening,
  wakeWordEnabled,
  onToggleListening,
  onToggleWakeWord,
  messages,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewSession,
  onSendMessage,
  pendingApproval,
  onResolveApproval,
}: CommandDeckProps) {
  const [input, setInput] = useState("");
  const [attachedImage, setAttachedImage] = useState<string>("");
  const endRef = useRef<HTMLDivElement | null>(null);

  const showSlashMenu = input.startsWith("/") && !input.includes(" ");
  const filteredHints = showSlashMenu
    ? SLASH_HINTS.filter((h) => h.cmd.startsWith(input.toLowerCase()))
    : [];

  const submit = () => {
    if (!input.trim() && !attachedImage) return;
    onSendMessage(input, attachedImage || undefined);
    setInput("");
    setAttachedImage("");
    setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 80);
  };

  const handleImagePick = (file: File | null) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setAttachedImage(String(reader.result || ""));
    reader.readAsDataURL(file);
  };

  const stepActive = (step: "think" | "understand" | "execute") => {
    if (step === "think") return phase === "thinking" || phase === "listening";
    if (step === "understand") return phase === "understanding";
    return phase === "executing" || phase === "responding";
  };

  return (
    <div className="max-w-[1600px] mx-auto px-3 sm:px-6 py-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
      {/* LEFT STAGE: Volumetric Nucleus & Voice Telemetry */}
      <section className="lg:col-span-5 space-y-4">
        <div className="rounded-2xl border hairline bg-[#0D1117]/90 p-5 space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h1 className="text-lg sm:text-xl font-display font-bold text-[#E8EDF2]">
                Volumetric Information Nucleus
              </h1>
              <p className="text-xs text-[#7D8DA1] mt-0.5">{phaseDetail}</p>
            </div>
            <span className="px-2 py-0.5 rounded border hairline bg-[#07090D] font-mono text-[10px] uppercase text-sky-300">
              v1.0
            </span>
          </div>

          <VolumetricNucleus
            phase={phase}
            audioLevel={audioLevel}
            onActivateMic={onToggleListening}
            isListening={isListening}
          />

          {/* Think · Understand · Execute Pipeline Indicator */}
          <div className="grid grid-cols-3 gap-2 pt-1">
            {(
              [
                { id: "think", label: "01. Think" },
                { id: "understand", label: "02. Understand" },
                { id: "execute", label: "03. Execute" },
              ] as const
            ).map((step) => {
              const active = stepActive(step.id);
              const isExec = step.id === "execute" && phase === "executing";
              return (
                <div
                  key={step.id}
                  className={`px-2.5 py-2 rounded-lg border text-center font-mono text-[11px] transition-colors ${
                    isExec
                      ? "border-amber-400/60 bg-amber-400/12 text-amber-300"
                      : active
                      ? "border-sky-400/60 bg-sky-400/12 text-sky-300"
                      : "hairline bg-[#07090D] text-[#7D8DA1]"
                  }`}
                >
                  {step.label}
                </div>
              );
            })}
          </div>

          {/* Voice Controls */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="button"
              onClick={onToggleListening}
              className={`flex-1 min-w-[150px] inline-flex items-center justify-center gap-2 px-3.5 py-2 rounded-lg font-medium text-xs transition-colors cursor-pointer ${
                isListening
                  ? "bg-rose-500/20 border border-rose-500/50 text-rose-200"
                  : "bg-sky-400 text-[#07090D] hover:bg-sky-300"
              }`}
            >
              {isListening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
              {isListening ? "Stop Listening" : "Push to Talk"}
            </button>

            <button
              type="button"
              onClick={onToggleWakeWord}
              className={`px-3 py-2 rounded-lg border text-xs font-mono transition-colors cursor-pointer ${
                wakeWordEnabled
                  ? "border-emerald-500/45 bg-emerald-500/10 text-emerald-300"
                  : "hairline bg-[#07090D] text-[#7D8DA1] hover:text-[#E8EDF2]"
              }`}
            >
              Wake: {wakeWordEnabled ? "ON" : "OFF"}
            </button>
          </div>

          {/* Quick Actions */}
          <div className="pt-2 border-t hairline space-y-2">
            <p className="font-mono text-[10px] uppercase tracking-wider text-[#7D8DA1]">
              Direct Subsystem Triggers
            </p>
            <div className="grid grid-cols-2 gap-2">
              {QUICK_ACTIONS.map((qa) => (
                <button
                  key={qa.label}
                  type="button"
                  onClick={() => onSendMessage(qa.command)}
                  className="px-3 py-2 rounded-lg border hairline bg-[#07090D] hover:border-sky-400/50 text-left text-xs text-[#E8EDF2] hover:text-sky-300 transition-colors cursor-pointer"
                >
                  {qa.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* RIGHT STAGE: Command Stream, Approval Gate & Composer */}
      <section className="lg:col-span-7 flex flex-col rounded-2xl border hairline bg-[#0D1117]/90 min-h-[600px] lg:h-[calc(100vh-112px)] overflow-hidden">
        {/* Session Strip */}
        <div className="px-4 py-2.5 border-b hairline flex items-center justify-between gap-2 bg-[#090D14]">
          <div className="flex items-center gap-2 overflow-x-auto no-scrollbar">
            <select
              aria-label="Select command session"
              value={activeSessionId}
              onChange={(e) => onSelectSession(e.target.value)}
              className="px-2.5 py-1 rounded border hairline bg-[#0D1117] text-xs text-[#E8EDF2]"
            >
              {sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={onNewSession}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border hairline bg-[#0D1117] text-xs text-sky-300 hover:border-sky-400/50 cursor-pointer shrink-0"
          >
            <Plus className="w-3.5 h-3.5" />
            New Session
          </button>
        </div>

        {/* Message Stream */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center px-4 py-12 space-y-3">
              <div className="w-10 h-10 rounded-xl border border-sky-400/35 bg-sky-400/10 flex items-center justify-center">
                <Sparkles className="w-5 h-5 text-sky-400" />
              </div>
              <h2 className="font-display font-semibold text-base text-[#E8EDF2]">
                ORVION Command Stream Ready
              </h2>
              <p className="text-xs text-[#7D8DA1] max-w-md leading-relaxed">
                Issue a natural command, attach a screenshot, use voice input, or type{" "}
                <code className="font-mono text-sky-300">/</code> to browse all local and web subsystems.
              </p>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex flex-col ${
                  msg.role === "user" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[90%] sm:max-w-[84%] rounded-xl px-4 py-3 space-y-2.5 ${
                    msg.role === "user"
                      ? "bg-sky-400/12 border border-sky-400/30"
                      : "bg-[#111722] border hairline"
                  }`}
                >
                  <div className="flex items-center justify-between gap-4">
                    <span className="font-mono text-[10px] uppercase tracking-wider text-[#7D8DA1]">
                      {msg.role === "user" ? "OPERATOR" : "ORVION"}
                    </span>
                  </div>

                  <MessageFormattedText text={msg.content} />

                  {msg.tool_traces && msg.tool_traces.length > 0 && (
                    <div className="space-y-2 pt-1">
                      {msg.tool_traces.map((tr, i) => (
                        <ToolTraceCard key={`${msg.id}-tr-${i}`} trace={tr} />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
          <div ref={endRef} />
        </div>

        {/* Approval Confirmation Gate Banner */}
        {pendingApproval && (
          <div className="mx-4 mb-3 p-3.5 rounded-xl border border-amber-400/50 bg-amber-500/10 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-2.5 min-w-0">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <div className="min-w-0">
                <p className="text-xs font-semibold text-amber-200">
                  Authorization Gate: {pendingApproval.tool_name}
                </p>
                <p className="font-mono text-[11px] text-amber-100/80 truncate">
                  {JSON.stringify(pendingApproval.arguments)}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => onResolveApproval(pendingApproval.approval_id, true)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-400 text-[#07090D] font-semibold text-xs hover:bg-amber-300 cursor-pointer"
              >
                <Check className="w-3.5 h-3.5" />
                Approve
              </button>
              <button
                type="button"
                onClick={() => onResolveApproval(pendingApproval.approval_id, false)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border hairline bg-[#07090D] text-xs text-slate-300 hover:text-white cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
                Deny
              </button>
            </div>
          </div>
        )}

        {/* Composer */}
        <div className="relative p-3 sm:p-4 border-t hairline bg-[#090D14]">
          {filteredHints.length > 0 && (
            <div className="absolute left-4 right-4 bottom-full mb-2 rounded-xl border hairline bg-[#0D1117] shadow-2xl overflow-hidden z-20 max-h-56 overflow-y-auto">
              {filteredHints.map((h) => (
                <button
                  key={h.cmd}
                  type="button"
                  onClick={() => setInput(h.cmd)}
                  className="w-full px-3.5 py-2 flex items-center justify-between gap-3 text-left hover:bg-sky-400/10 border-b border-white/[0.04] last:border-b-0 cursor-pointer"
                >
                  <span className="font-mono text-xs text-sky-300">{h.cmd}</span>
                  <span className="text-xs text-[#7D8DA1]">{h.desc}</span>
                </button>
              ))}
            </div>
          )}

          {attachedImage && (
            <div className="mb-2 flex items-center gap-2">
              <img src={attachedImage} alt="Attached frame" className="h-12 w-auto rounded border hairline" />
              <button
                type="button"
                onClick={() => setAttachedImage("")}
                className="text-xs text-rose-300 hover:underline cursor-pointer"
              >
                Remove image
              </button>
            </div>
          )}

          <div className="flex items-center gap-2">
            <label
              title="Attach image for vision analysis"
              className="p-2.5 rounded-lg border hairline bg-[#0D1117] text-[#7D8DA1] hover:text-sky-300 hover:border-sky-400/40 cursor-pointer shrink-0"
            >
              <ImagePlus className="w-4 h-4" />
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => handleImagePick(e.target.files?.[0] || null)}
              />
            </label>

            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submit();
                }
              }}
              placeholder="Command ORVION (or type / for subsystems)..."
              className="flex-1 px-3.5 py-2.5 rounded-lg border hairline bg-[#0D1117] text-xs sm:text-sm text-[#E8EDF2] placeholder:text-slate-500 focus:border-sky-400"
            />

            <button
              type="button"
              onClick={submit}
              aria-label="Send command"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-sky-400 text-[#07090D] font-medium text-xs hover:bg-sky-300 transition-colors cursor-pointer shrink-0"
            >
              <Send className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Execute</span>
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
