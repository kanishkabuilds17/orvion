import { useEffect, useState } from "react";
import { CheckCircle2, Save, Shield } from "lucide-react";
import type { OrvionSettings } from "../types";

interface SettingsPanelProps {
  onSettingsUpdated: (settings: OrvionSettings) => void;
}

export function SettingsPanel({ onSettingsUpdated }: SettingsPanelProps) {
  const [form, setForm] = useState<OrvionSettings | null>(null);
  const [savedBanner, setSavedBanner] = useState(false);

  useEffect(() => {
    fetch("/api/settings")
      .then((r) => r.json())
      .then((data) => setForm(data));
  }, []);

  const save = async () => {
    if (!form) return;
    const r = await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(form),
    });
    if (r.ok) {
      const updated: OrvionSettings = await r.json();
      setForm(updated);
      onSettingsUpdated(updated);
      setSavedBanner(true);
      setTimeout(() => setSavedBanner(false), 3000);
    }
  };

  if (!form) {
    return <div className="p-8 text-xs text-[#7D8DA1]">Loading ORVION configuration...</div>;
  }

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-display font-semibold text-[#E8EDF2]">ORVION System Configuration</h2>
          <p className="text-xs text-[#7D8DA1]">
            Configure neural providers, voice synthesis, and safety confirmation gates.
          </p>
        </div>
        {savedBanner && (
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-emerald-500/15 border border-emerald-500/35 text-xs text-emerald-300">
            <CheckCircle2 className="w-3.5 h-3.5" />
            Saved
          </span>
        )}
      </div>

      <div className="rounded-xl border hairline bg-[#0D1117] p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Reasoning Provider</span>
            <select
              value={form.provider}
              onChange={(e) => setForm({ ...form, provider: e.target.value as OrvionSettings["provider"] })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
            >
              <option value="auto">Auto (Gemini → OpenAI → Local Nucleus)</option>
              <option value="gemini">Google Gemini (Interactions API)</option>
              <option value="openai">OpenAI Compatible</option>
              <option value="ollama">Local Ollama</option>
              <option value="local">Local Deterministic Nucleus Only</option>
            </select>
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Operator Form of Address</span>
            <input
              type="text"
              value={form.user_name}
              onChange={(e) => setForm({ ...form, user_name: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t hairline">
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Gemini API Key</span>
            <input
              type="password"
              value={form.gemini_api_key}
              onChange={(e) => setForm({ ...form, gemini_api_key: e.target.value })}
              placeholder="Paste AIza... key"
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Gemini Model</span>
            <input
              type="text"
              value={form.gemini_model}
              onChange={(e) => setForm({ ...form, gemini_model: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t hairline">
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">OpenAI API Key</span>
            <input
              type="password"
              value={form.openai_api_key}
              onChange={(e) => setForm({ ...form, openai_api_key: e.target.value })}
              placeholder="sk-..."
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
          </label>
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">OpenAI Model</span>
            <input
              type="text"
              value={form.openai_model}
              onChange={(e) => setForm({ ...form, openai_model: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
          </label>
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Ollama Model</span>
            <input
              type="text"
              value={form.ollama_model}
              onChange={(e) => setForm({ ...form, ollama_model: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t hairline">
          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Voice Synthesis Engine</span>
            <select
              value={form.tts_engine}
              onChange={(e) => setForm({ ...form, tts_engine: e.target.value as OrvionSettings["tts_engine"] })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
            >
              <option value="edge">Neural Edge-TTS (Backend MP3)</option>
              <option value="browser">Browser SpeechSynthesis (Instant)</option>
            </select>
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-medium text-slate-300">Edge-TTS Voice Persona</span>
            <select
              value={form.tts_voice}
              onChange={(e) => setForm({ ...form, tts_voice: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            >
              <option value="en-GB-RyanNeural">en-GB-RyanNeural (British JARVIS)</option>
              <option value="en-US-GuyNeural">en-US-GuyNeural</option>
              <option value="en-CA-LiamNeural">en-CA-LiamNeural</option>
              <option value="en-GB-SoniaNeural">en-GB-SoniaNeural</option>
            </select>
          </label>
        </div>

        <label className="flex items-center justify-between p-3.5 rounded-lg border hairline bg-[#07090D] cursor-pointer">
          <div className="flex items-center gap-2.5">
            <Shield className="w-4 h-4 text-amber-400" />
            <div>
              <p className="text-xs font-medium text-[#E8EDF2]">Confirmation Gate for OS & Shell Actions</p>
              <p className="text-[11px] text-[#7D8DA1]">
                Require explicit Approve / Deny confirmation before opening apps, URLs, or running commands.
              </p>
            </div>
          </div>
          <input
            type="checkbox"
            checked={form.require_confirmation_for_os}
            onChange={(e) => setForm({ ...form, require_confirmation_for_os: e.target.checked })}
            className="w-4 h-4 accent-sky-400"
          />
        </label>

        <button
          type="button"
          onClick={save}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-sky-400 text-[#07090D] font-medium text-xs hover:bg-sky-300 cursor-pointer"
        >
          <Save className="w-3.5 h-3.5" />
          Save Configuration
        </button>
      </div>
    </div>
  );
}
