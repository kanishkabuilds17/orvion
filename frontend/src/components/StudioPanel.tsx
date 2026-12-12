import { useEffect, useState } from "react";
import { Code2, Download, FileText, Image as ImageIcon, Presentation, Trash2 } from "lucide-react";
import type { ArtifactItem } from "../types";

export function StudioPanel() {
  const [artifacts, setArtifacts] = useState<ArtifactItem[]>([]);
  const [pptTopic, setPptTopic] = useState("ORVION Autonomous AI Architecture");
  const [slideCount, setSlideCount] = useState(6);
  const [codePrompt, setCodePrompt] = useState("FastAPI system monitor endpoint");
  const [codeLang, setCodeLang] = useState("python");
  const [imagePrompt, setImagePrompt] = useState("Holographic volumetric reactor schematic");
  const [statusMsg, setStatusMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const loadArtifacts = async () => {
    const r = await fetch("/api/artifacts");
    if (r.ok) {
      const json = await r.json();
      setArtifacts(json.artifacts || []);
    }
  };

  useEffect(() => {
    loadArtifacts();
  }, []);

  const buildPpt = async () => {
    setBusy(true);
    setStatusMsg("");
    try {
      const r = await fetch("/api/studio/presentation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: pptTopic, slide_count: slideCount }),
      });
      const json = await r.json();
      setStatusMsg(json.summary || "Presentation created.");
      await loadArtifacts();
    } finally {
      setBusy(false);
    }
  };

  const buildCode = async () => {
    setBusy(true);
    setStatusMsg("");
    try {
      const r = await fetch("/api/studio/code", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: codePrompt, language: codeLang }),
      });
      const json = await r.json();
      setStatusMsg(json.summary || "Code generated.");
      await loadArtifacts();
    } finally {
      setBusy(false);
    }
  };

  const buildImage = async () => {
    setBusy(true);
    setStatusMsg("");
    try {
      const r = await fetch("/api/studio/image", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: imagePrompt }),
      });
      const json = await r.json();
      setStatusMsg(json.summary || "Visual artifact generated.");
      await loadArtifacts();
    } finally {
      setBusy(false);
    }
  };

  const removeArtifact = async (item: ArtifactItem) => {
    await fetch(`/api/artifacts/${item.category}/${encodeURIComponent(item.filename)}`, {
      method: "DELETE",
    });
    await loadArtifacts();
  };

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-display font-semibold text-[#E8EDF2]">ORVION Artifact Studio</h2>
          <p className="text-xs text-[#7D8DA1]">
            Forge 16:9 PowerPoint decks, source code modules, and visual renders saved locally.
          </p>
        </div>
        {statusMsg && (
          <div className="px-3 py-1.5 rounded-lg border border-emerald-500/35 bg-emerald-500/10 text-xs text-emerald-300">
            {statusMsg}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Presentation Forge */}
        <div className="rounded-xl border hairline bg-[#0D1117] p-5 space-y-3">
          <div className="flex items-center gap-2 text-sky-300">
            <Presentation className="w-4 h-4" />
            <h3 className="font-display font-semibold text-sm text-[#E8EDF2]">Presentation Forge</h3>
          </div>
          <input
            type="text"
            value={pptTopic}
            onChange={(e) => setPptTopic(e.target.value)}
            placeholder="Presentation topic"
            className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
          />
          <div className="flex items-center justify-between text-xs text-[#7D8DA1]">
            <span>Slides</span>
            <input
              type="number"
              min={4}
              max={10}
              value={slideCount}
              onChange={(e) => setSlideCount(Number(e.target.value) || 6)}
              className="w-20 px-2 py-1 rounded border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={buildPpt}
            className="w-full py-2 rounded-lg bg-sky-400 text-[#07090D] font-medium text-xs hover:bg-sky-300 disabled:opacity-40 cursor-pointer"
          >
            Generate .PPTX Deck
          </button>
        </div>

        {/* Code Forge */}
        <div className="rounded-xl border hairline bg-[#0D1117] p-5 space-y-3">
          <div className="flex items-center gap-2 text-amber-300">
            <Code2 className="w-4 h-4" />
            <h3 className="font-display font-semibold text-sm text-[#E8EDF2]">Code Forge</h3>
          </div>
          <input
            type="text"
            value={codePrompt}
            onChange={(e) => setCodePrompt(e.target.value)}
            placeholder="Describe script or component"
            className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
          />
          <select
            value={codeLang}
            onChange={(e) => setCodeLang(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
          >
            <option value="python">Python (.py)</option>
            <option value="typescript">TypeScript (.ts)</option>
            <option value="html">HTML (.html)</option>
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={buildCode}
            className="w-full py-2 rounded-lg border border-amber-400/40 bg-amber-400/10 text-amber-200 font-medium text-xs hover:bg-amber-400/20 disabled:opacity-40 cursor-pointer"
          >
            Generate Code Artifact
          </button>
        </div>

        {/* Visual Forge */}
        <div className="rounded-xl border hairline bg-[#0D1117] p-5 space-y-3">
          <div className="flex items-center gap-2 text-emerald-300">
            <ImageIcon className="w-4 h-4" />
            <h3 className="font-display font-semibold text-sm text-[#E8EDF2]">Visual Forge</h3>
          </div>
          <input
            type="text"
            value={imagePrompt}
            onChange={(e) => setImagePrompt(e.target.value)}
            placeholder="Visual concept prompt"
            className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
          />
          <p className="text-[11px] text-[#7D8DA1]">
            Uses Gemini Nano Banana 2.1 when configured, or procedural telemetry rendering offline.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={buildImage}
            className="w-full py-2 rounded-lg border border-emerald-400/40 bg-emerald-400/10 text-emerald-200 font-medium text-xs hover:bg-emerald-400/20 disabled:opacity-40 cursor-pointer"
          >
            Render Concept Image
          </button>
        </div>
      </div>

      {/* Artifacts Library */}
      <div className="rounded-xl border hairline bg-[#0D1117] overflow-hidden">
        <div className="px-4 py-3 border-b hairline flex items-center justify-between">
          <h3 className="font-display font-semibold text-sm text-[#E8EDF2]">
            Workspace Outputs ({artifacts.length})
          </h3>
        </div>
        {artifacts.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#7D8DA1]">
            No artifacts generated yet. Use any Forge above or ask ORVION in the Command Deck.
          </div>
        ) : (
          <div className="divide-y divide-white/[0.06]">
            {artifacts.map((art) => (
              <div key={`${art.category}/${art.filename}`} className="px-4 py-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <FileText className="w-4 h-4 text-sky-400 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-[#E8EDF2] truncate">{art.filename}</p>
                    <p className="font-mono text-[10px] uppercase text-[#7D8DA1]">
                      {art.category} · {(art.size_bytes / 1024).toFixed(1)} KB
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <a
                    href={art.url}
                    target="_blank"
                    rel="noreferrer"
                    download={art.filename}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded border hairline bg-[#07090D] text-[11px] text-sky-300 hover:border-sky-400/50"
                  >
                    <Download className="w-3 h-3" />
                    Download
                  </a>
                  <button
                    type="button"
                    onClick={() => removeArtifact(art)}
                    aria-label={`Delete ${art.filename}`}
                    className="p-1.5 rounded border hairline text-[#7D8DA1] hover:text-rose-400 cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
