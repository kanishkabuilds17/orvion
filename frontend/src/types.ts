export type OrvionPhase =
  | "idle"
  | "listening"
  | "thinking"
  | "understanding"
  | "executing"
  | "responding";

export type HudTab =
  | "command"
  | "tools"
  | "vision"
  | "studio"
  | "memory"
  | "settings";

export interface TelemetryData {
  cpu_percent: number;
  cpu_cores: number;
  ram_percent: number;
  ram_used_gb: number;
  ram_total_gb: number;
  disk_percent: number;
  disk_free_gb: number;
  disk_total_gb: number;
  battery_percent: number | null;
  power_plugged: boolean | null;
  os: string;
  hostname: string;
  uptime: string;
}

export interface ToolTrace {
  tool_name: string;
  arguments: Record<string, unknown>;
  success: boolean;
  summary: string;
  data: Record<string, unknown>;
  artifact_url?: string | null;
  duration_ms: number;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  tool_traces: ToolTrace[];
  phase_summary?: Record<string, unknown>;
  created_at: string;
}

export interface ApprovalRequestItem {
  approval_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  reason: string;
}

export interface SessionItem {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count?: number;
}

export interface ToolMetadata {
  name: string;
  display_name: string;
  category: "system" | "research" | "vision" | "creator" | "memory";
  description: string;
  parameters: {
    type: string;
    properties?: Record<string, { type?: string; description?: string; enum?: string[] }>;
    required?: string[];
  };
  requires_confirmation: boolean;
  enabled: boolean;
}

export interface ArtifactItem {
  category: "presentations" | "captures" | "code" | "images";
  filename: string;
  size_bytes: number;
  modified_ts: number;
  url: string;
}

export interface MemoryRecord {
  id: number;
  category: string;
  content: string;
  created_at: string;
}

export interface ActionLogRecord {
  id: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: string;
  duration_ms: number;
  output_preview: string;
  created_at: string;
}

export interface OrvionSettings {
  provider: "auto" | "gemini" | "openai" | "ollama" | "local";
  gemini_api_key: string;
  gemini_model: string;
  openai_api_key: string;
  openai_base_url: string;
  openai_model: string;
  ollama_base_url: string;
  ollama_model: string;
  tts_engine: "edge" | "browser";
  tts_voice: string;
  require_confirmation_for_os: boolean;
  user_name: string;
  has_gemini_key?: boolean;
  has_openai_key?: boolean;
  active_provider?: string;
}
