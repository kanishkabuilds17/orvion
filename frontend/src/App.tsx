import { useCallback, useEffect, useRef, useState } from "react";
import { CommandDeck } from "./components/CommandDeck";
import { MemoryPanel } from "./components/MemoryPanel";
import { SettingsPanel } from "./components/SettingsPanel";
import { StudioPanel } from "./components/StudioPanel";
import { TelemetryBar } from "./components/TelemetryBar";
import { ToolsPanel } from "./components/ToolsPanel";
import { VisionPanel } from "./components/VisionPanel";
import type {
  ApprovalRequestItem,
  ChatMessage,
  HudTab,
  OrvionPhase,
  OrvionSettings,
  SessionItem,
  TelemetryData,
} from "./types";

interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export default function App() {
  const [activeTab, setActiveTab] = useState<HudTab>("command");
  const [phase, setPhase] = useState<OrvionPhase>("idle");
  const [phaseDetail, setPhaseDetail] = useState("Nucleus standing by.");
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
  const [settings, setSettings] = useState<OrvionSettings | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [activeSessionId, setActiveSessionId] = useState("default");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pendingApproval, setPendingApproval] = useState<ApprovalRequestItem | null>(null);

  const [voiceMuted, setVoiceMuted] = useState(true);
  const [isListening, setIsListening] = useState(false);
  const [wakeWordEnabled, setWakeWordEnabled] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);

  const wsRef = useRef<WebSocket | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const voiceMutedRef = useRef(voiceMuted);

  useEffect(() => {
    voiceMutedRef.current = voiceMuted;
  }, [voiceMuted]);

  const speakReply = useCallback(async (text: string) => {
    if (voiceMutedRef.current || !text.trim()) return;
    try {
      const r = await fetch("/api/voice/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (r.ok && r.status === 200) {
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        if (audioRef.current) {
          audioRef.current.pause();
        }
        const audio = new Audio(url);
        audioRef.current = audio;
        audio.onended = () => URL.revokeObjectURL(url);
        await audio.play();
        return;
      }
    } catch {
      // Fallback to browser SpeechSynthesis below
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text.replace(/[*`#]/g, "").slice(0, 450));
      utter.rate = 1.04;
      window.speechSynthesis.speak(utter);
    }
  }, []);

  const loadMessages = useCallback(async (sessionId: string) => {
    const r = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/messages`);
    if (r.ok) {
      setMessages(await r.json());
    }
  }, []);

  const loadSessions = useCallback(async () => {
    const r = await fetch("/api/sessions");
    if (r.ok) {
      setSessions(await r.json());
    }
  }, []);

  // Initial data fetch
  useEffect(() => {
    fetch("/api/settings")
      .then((r) => r.json())
      .then(setSettings)
      .catch(() => {});
    fetch("/api/telemetry")
      .then((r) => r.json())
      .then(setTelemetry)
      .catch(() => {});
    loadSessions();
    loadMessages("default");
  }, [loadMessages, loadSessions]);

  // WebSocket live connection
  useEffect(() => {
    let closed = false;
    let retryTimer: number | undefined;

    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${window.location.host}/ws/orvion`);
      wsRef.current = ws;

      ws.onopen = () => {
        if (!closed) setWsConnected(true);
      };

      ws.onclose = () => {
        if (closed) return;
        setWsConnected(false);
        retryTimer = window.setTimeout(connect, 2500);
      };

      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data);
          if (data.type === "telemetry" && data.data) {
            setTelemetry(data.data);
          } else if (data.type === "phase") {
            setPhase(data.phase || "idle");
            setPhaseDetail(data.detail || "Nucleus standing by.");
          } else if (data.type === "approval_required") {
            setPendingApproval({
              approval_id: data.approval_id,
              tool_name: data.tool_name,
              arguments: data.arguments || {},
              reason: data.reason || "",
            });
          } else if (data.type === "assistant_message" && data.message) {
            const msg: ChatMessage = data.message;
            setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
            loadSessions();
            speakReply(msg.content);
          }
        } catch {
          // ignore malformed event
        }
      };
    };

    connect();
    return () => {
      closed = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      wsRef.current?.close();
    };
  }, [loadSessions, speakReply]);

  const sendMessage = useCallback(
    async (text: string, imageDataUrl?: string) => {
      const clean = text.trim();
      if (!clean && !imageDataUrl) return;

      const optimistic: ChatMessage = {
        id: `local_${Date.now()}`,
        session_id: activeSessionId,
        role: "user",
        content: clean || "[Visual input attached]",
        tool_traces: [],
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimistic]);

      const ws = wsRef.current;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            type: "chat",
            session_id: activeSessionId,
            message: clean,
            image_data_url: imageDataUrl || null,
          })
        );
        return;
      }

      // REST fallback if WS is reconnecting
      setPhase("thinking");
      try {
        const r = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: activeSessionId,
            message: clean,
            image_data_url: imageDataUrl || null,
          }),
        });
        const res = await r.json();
        if (res.message) {
          setMessages((prev) => [...prev, res.message]);
          speakReply(res.message.content);
        }
      } finally {
        setPhase("idle");
      }
    },
    [activeSessionId, speakReply]
  );

  const resolveApproval = useCallback(async (approvalId: string, approved: boolean) => {
    setPendingApproval(null);
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "approval", approval_id: approvalId, approved }));
      return;
    }
    const r = await fetch(`/api/approvals/${approvalId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved }),
    });
    const json = await r.json();
    if (json.message) setMessages((prev) => [...prev, json.message]);
  }, []);

  const handleSelectSession = (id: string) => {
    setActiveSessionId(id);
    loadMessages(id);
  };

  const handleNewSession = async () => {
    const r = await fetch("/api/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "New Command Session" }),
    });
    if (r.ok) {
      const sess: SessionItem = await r.json();
      await loadSessions();
      setActiveSessionId(sess.id);
      setMessages([]);
    }
  };

  // Browser Web Speech Recognition for Push-to-Talk & Wake Word ("Orvion")
  const startVoiceCapture = useCallback(
    (wakeOnly: boolean) => {
      const win = window as unknown as {
        SpeechRecognition?: new () => SpeechRecognitionInstance;
        webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
      };
      const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
      if (!SpeechRec) {
        setPhaseDetail("Browser SpeechRecognition unavailable in this browser; use text input.");
        return;
      }
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
      const rec = new SpeechRec();
      rec.continuous = wakeOnly;
      rec.interimResults = false;
      rec.lang = "en-US";
      rec.onresult = (event) => {
        const lastIdx = event.results.length - 1;
        const transcript = event.results[lastIdx]?.[0]?.transcript?.trim() || "";
        if (!transcript) return;
        setAudioLevel(0.75);
        setTimeout(() => setAudioLevel(0), 400);
        if (wakeOnly) {
          const m = transcript.match(/\borvion\b[\s,]*(.*)/i);
          if (m) {
            const command = m[1]?.trim();
            if (command) {
              sendMessage(command);
            } else {
              setPhase("listening");
              setPhaseDetail("Wake word detected. Speak command...");
            }
          }
        } else {
          sendMessage(transcript);
          setIsListening(false);
          setPhase("thinking");
        }
      };
      rec.onerror = () => {
        setIsListening(false);
        setPhase("idle");
      };
      rec.onend = () => {
        if (!wakeOnly) {
          setIsListening(false);
          setPhase((p) => (p === "listening" ? "idle" : p));
        }
      };
      recognitionRef.current = rec;
      rec.start();
      if (!wakeOnly) {
        setIsListening(true);
        setPhase("listening");
        setPhaseDetail("Listening for voice command...");
      }
    },
    [sendMessage]
  );

  const toggleListening = () => {
    if (isListening) {
      recognitionRef.current?.stop();
      setIsListening(false);
      setPhase("idle");
      setPhaseDetail("Nucleus standing by.");
    } else {
      startVoiceCapture(false);
    }
  };

  const toggleWakeWord = () => {
    const next = !wakeWordEnabled;
    setWakeWordEnabled(next);
    if (next) {
      startVoiceCapture(true);
    } else {
      recognitionRef.current?.stop();
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#07090D] hud-grid-bg text-[#E8EDF2]">
      <TelemetryBar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        telemetry={telemetry}
        activeProvider={settings?.active_provider || "local"}
        wsConnected={wsConnected}
        voiceMuted={voiceMuted}
        onToggleMute={() => setVoiceMuted((m) => !m)}
      />

      <main className="flex-1">
        {activeTab === "command" && (
          <CommandDeck
            phase={phase}
            phaseDetail={phaseDetail}
            audioLevel={audioLevel}
            isListening={isListening}
            wakeWordEnabled={wakeWordEnabled}
            onToggleListening={toggleListening}
            onToggleWakeWord={toggleWakeWord}
            messages={messages}
            sessions={sessions}
            activeSessionId={activeSessionId}
            onSelectSession={handleSelectSession}
            onNewSession={handleNewSession}
            onSendMessage={sendMessage}
            pendingApproval={pendingApproval}
            onResolveApproval={resolveApproval}
          />
        )}
        {activeTab === "tools" && <ToolsPanel />}
        {activeTab === "vision" && <VisionPanel />}
        {activeTab === "studio" && <StudioPanel />}
        {activeTab === "memory" && <MemoryPanel />}
        {activeTab === "settings" && (
          <SettingsPanel onSettingsUpdated={(updated) => setSettings(updated)} />
        )}
      </main>
    </div>
  );
}
