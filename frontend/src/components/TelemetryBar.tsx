import {
  Activity,
  Cpu,
  Database,
  Eye,
  Hammer,
  HardDrive,
  Sliders,
  Terminal,
  Volume2,
  VolumeX,
  Wrench,
} from "lucide-react";
import type { HudTab, TelemetryData } from "../types";

interface TelemetryBarProps {
  activeTab: HudTab;
  onSelectTab: (tab: HudTab) => void;
  telemetry: TelemetryData | null;
  activeProvider: string;
  wsConnected: boolean;
  voiceMuted: boolean;
  onToggleMute: () => void;
}

const TABS: { id: HudTab; label: string; icon: typeof Terminal }[] = [
  { id: "command", label: "Command", icon: Terminal },
  { id: "tools", label: "Tools", icon: Wrench },
  { id: "vision", label: "Vision", icon: Eye },
  { id: "studio", label: "Studio", icon: Hammer },
  { id: "memory", label: "Memory", icon: Database },
  { id: "settings", label: "Settings", icon: Sliders },
];

export function TelemetryBar({
  activeTab,
  onSelectTab,
  telemetry,
  activeProvider,
  wsConnected,
  voiceMuted,
  onToggleMute,
}: TelemetryBarProps) {
  return (
    <header className="sticky top-0 z-30 border-b hairline bg-[#07090D]/95 backdrop-blur-md">
      <div className="max-w-[1600px] mx-auto px-3 sm:px-5 h-13 flex items-center justify-between gap-3">
        {/* Brand Emblem */}
        <div className="flex items-center gap-3 shrink-0">
          <div className="w-7 h-7 rounded-md border border-sky-400/40 bg-sky-400/10 flex items-center justify-center">
            <span className="w-2.5 h-2.5 rounded-full bg-sky-400 shadow-[0_0_8px_#38BDF8]" />
          </div>
          <div className="leading-tight">
            <div className="flex items-center gap-2">
              <span className="font-display font-bold tracking-tight text-sm sm:text-base text-[#E8EDF2]">
                ORVION
              </span>
              <span
                className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono uppercase border ${
                  wsConnected
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                }`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${wsConnected ? "bg-emerald-400" : "bg-amber-400"}`} />
                {wsConnected ? "LIVE" : "SYNC"}
              </span>
            </div>
            <p className="hidden md:block text-[10px] font-mono tracking-widest uppercase text-[#7D8DA1]">
              Think · Understand · Execute
            </p>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav
          aria-label="Primary ORVION views"
          className="flex items-center gap-1 overflow-x-auto no-scrollbar py-1"
        >
          {TABS.map(({ id, label, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onSelectTab(id)}
                className={`inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-md text-xs font-medium whitespace-nowrap transition-colors cursor-pointer ${
                  active
                    ? "bg-sky-400/15 text-sky-300 border border-sky-400/40"
                    : "text-[#7D8DA1] hover:text-[#E8EDF2] hover:bg-white/[0.04] border border-transparent"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{label}</span>
              </button>
            );
          })}
        </nav>

        {/* Live Telemetry & Voice Mute */}
        <div className="flex items-center gap-2.5 shrink-0">
          {telemetry && (
            <div className="hidden xl:flex items-center gap-3 px-2.5 py-1 rounded-md border hairline bg-[#0D1117] font-mono text-[11px] tabular-nums text-[#7D8DA1]">
              <span className="inline-flex items-center gap-1">
                <Cpu className="w-3 h-3 text-sky-400" />
                <span className="text-[#E8EDF2]">{telemetry.cpu_percent}%</span>
              </span>
              <span className="inline-flex items-center gap-1">
                <Activity className="w-3 h-3 text-amber-400" />
                <span className="text-[#E8EDF2]">{telemetry.ram_percent}%</span>
              </span>
              <span className="inline-flex items-center gap-1">
                <HardDrive className="w-3 h-3 text-emerald-400" />
                <span className="text-[#E8EDF2]">{telemetry.disk_free_gb}G</span>
              </span>
            </div>
          )}

          <span className="hidden sm:inline-block px-2 py-1 rounded border hairline bg-[#0D1117] font-mono text-[10px] uppercase tracking-wider text-sky-300">
            {activeProvider}
          </span>

          <button
            type="button"
            onClick={onToggleMute}
            aria-label={voiceMuted ? "Unmute ORVION voice" : "Mute ORVION voice"}
            title={voiceMuted ? "Voice Muted (click to enable)" : "Voice Active (click to mute)"}
            className={`p-1.5 rounded-md border transition-colors cursor-pointer ${
              voiceMuted
                ? "border-white/10 bg-[#0D1117] text-[#7D8DA1] hover:text-[#E8EDF2]"
                : "border-sky-400/40 bg-sky-400/10 text-sky-300 hover:bg-sky-400/20"
            }`}
          >
            {voiceMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}
