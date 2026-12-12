import { useEffect, useState } from "react";
import { Play, ShieldAlert, Wrench } from "lucide-react";
import type { ToolMetadata } from "../types";

const CATEGORIES = ["all", "system", "research", "vision", "creator", "memory"] as const;

export function ToolsPanel() {
  const [tools, setTools] = useState<ToolMetadata[]>([]);
  const [filter, setFilter] = useState<string>("all");
  const [selected, setSelected] = useState<ToolMetadata | null>(null);
  const [argValues, setArgValues] = useState<Record<string, string>>({});
  const [execResult, setExecResult] = useState<string>("");
  const [running, setRunning] = useState(false);

  const loadTools = async () => {
    const r = await fetch("/api/tools");
    if (r.ok) {
      const data: ToolMetadata[] = await r.json();
      setTools(data);
      if (!selected && data.length > 0) setSelected(data[0]);
    }
  };

  useEffect(() => {
    loadTools();
  }, []);

  const toggleTool = async (tool: ToolMetadata) => {
    const r = await fetch(`/api/tools/${tool.name}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: !tool.enabled }),
    });
    if (r.ok) {
      const updated: ToolMetadata = await r.json();
      setTools((prev) => prev.map((t) => (t.name === updated.name ? updated : t)));
      if (selected?.name === updated.name) setSelected(updated);
    }
  };

  const runSelectedTool = async () => {
    if (!selected) return;
    setRunning(true);
    setExecResult("");
    try {
      const props = selected.parameters?.properties || {};
      const parsedArgs: Record<string, unknown> = {};
      for (const [k, schema] of Object.entries(props)) {
        const val = argValues[k];
        if (val !== undefined && val !== "") {
          parsedArgs[k] = schema.type === "integer" ? Number(val) : val;
        }
      }
      const r = await fetch(`/api/tools/${selected.name}/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ arguments: parsedArgs }),
      });
      const json = await r.json();
      setExecResult(JSON.stringify(json, null, 2));
    } finally {
      setRunning(false);
    }
  };

  const visible = filter === "all" ? tools : tools.filter((t) => t.category === filter);

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-5">
      <section className="lg:col-span-7 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-display font-semibold text-[#E8EDF2]">
              Object-Oriented Extension Registry
            </h2>
            <p className="text-xs text-[#7D8DA1]">
              {tools.length} modular subsystems registered in <code className="font-mono text-sky-300">extensions/registry.json</code>
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setFilter(cat)}
                className={`px-2.5 py-1 rounded text-[11px] font-mono uppercase transition-colors cursor-pointer ${
                  filter === cat
                    ? "bg-sky-400/15 text-sky-300 border border-sky-400/40"
                    : "bg-[#0D1117] text-[#7D8DA1] border hairline hover:text-[#E8EDF2]"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {visible.map((tool) => {
            const isSelected = selected?.name === tool.name;
            return (
              <div
                key={tool.name}
                onClick={() => {
                  setSelected(tool);
                  setArgValues({});
                  setExecResult("");
                }}
                className={`p-4 rounded-xl border transition-colors cursor-pointer ${
                  isSelected
                    ? "border-sky-400/50 bg-[#111722]"
                    : "hairline bg-[#0D1117] hover:border-slate-600/60"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-display font-medium text-sm text-[#E8EDF2]">
                        {tool.display_name}
                      </span>
                      {tool.requires_confirmation && (
                        <span
                          title="Confirmation gated"
                          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-[10px] font-mono text-amber-300"
                        >
                          <ShieldAlert className="w-2.5 h-2.5" />
                          GATE
                        </span>
                      )}
                    </div>
                    <p className="font-mono text-[11px] text-sky-300/80 mt-0.5">{tool.name}</p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      toggleTool(tool);
                    }}
                    className={`px-2 py-0.5 rounded text-[10px] font-mono uppercase border cursor-pointer ${
                      tool.enabled
                        ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-300"
                        : "border-slate-700 bg-slate-900 text-slate-400"
                    }`}
                  >
                    {tool.enabled ? "ON" : "OFF"}
                  </button>
                </div>
                <p className="text-xs text-[#7D8DA1] mt-2 line-clamp-2">{tool.description}</p>
              </div>
            );
          })}
        </div>
      </section>

      <aside className="lg:col-span-5">
        <div className="rounded-xl border hairline bg-[#0D1117] p-5 sticky top-18 space-y-4">
          {selected ? (
            <>
              <div className="flex items-center justify-between border-b hairline pb-3">
                <div className="flex items-center gap-2">
                  <Wrench className="w-4 h-4 text-sky-400" />
                  <h3 className="font-display font-semibold text-base text-[#E8EDF2]">
                    {selected.display_name}
                  </h3>
                </div>
                <span className="font-mono text-[11px] uppercase px-2 py-0.5 rounded bg-white/[0.04] text-[#7D8DA1]">
                  {selected.category}
                </span>
              </div>

              <p className="text-xs text-[#7D8DA1] leading-relaxed">{selected.description}</p>

              <div className="space-y-3">
                {Object.entries(selected.parameters?.properties || {}).length === 0 ? (
                  <p className="text-xs font-mono text-slate-500">No input parameters required.</p>
                ) : (
                  Object.entries(selected.parameters?.properties || {}).map(([key, schema]) => (
                    <label key={key} className="block space-y-1">
                      <span className="text-xs font-mono text-slate-300">
                        {key}
                        {selected.parameters?.required?.includes(key) && (
                          <span className="text-amber-400 ml-1">*</span>
                        )}
                      </span>
                      <input
                        type="text"
                        value={argValues[key] || ""}
                        onChange={(e) => setArgValues((prev) => ({ ...prev, [key]: e.target.value }))}
                        placeholder={schema.description || key}
                        className="w-full px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2] placeholder:text-slate-600 focus:border-sky-400"
                      />
                    </label>
                  ))
                )}
              </div>

              <button
                type="button"
                disabled={running || !selected.enabled}
                onClick={runSelectedTool}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-sky-400 text-[#07090D] font-medium text-xs hover:bg-sky-300 disabled:opacity-40 transition-colors cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                {running ? "Executing Subsystem..." : "Execute Tool Directly"}
              </button>

              {execResult && (
                <pre className="p-3 rounded-lg border hairline bg-[#07090D] font-mono text-[11px] text-slate-300 overflow-x-auto max-h-80">
                  {execResult}
                </pre>
              )}
            </>
          ) : (
            <p className="text-xs text-[#7D8DA1]">Select a tool to inspect or execute.</p>
          )}
        </div>
      </aside>
    </div>
  );
}
