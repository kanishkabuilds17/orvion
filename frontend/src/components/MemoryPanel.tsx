import { useEffect, useState } from "react";
import { Database, Plus, Search, Trash2 } from "lucide-react";
import type { ActionLogRecord, MemoryRecord } from "../types";

export function MemoryPanel() {
  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [logs, setLogs] = useState<ActionLogRecord[]>([]);
  const [query, setQuery] = useState("");
  const [newContent, setNewContent] = useState("");
  const [newCategory, setNewCategory] = useState("operator");

  const loadData = async (q = "") => {
    const [memRes, logRes] = await Promise.all([
      fetch(`/api/memory?q=${encodeURIComponent(q)}`),
      fetch("/api/logs"),
    ]);
    if (memRes.ok) setMemories(await memRes.json());
    if (logRes.ok) setLogs(await logRes.json());
  };

  useEffect(() => {
    loadData();
  }, []);

  const addMemory = async () => {
    if (!newContent.trim()) return;
    const r = await fetch("/api/memory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content: newContent, category: newCategory }),
    });
    if (r.ok) {
      setNewContent("");
      await loadData(query);
    }
  };

  const deleteMemory = async (id: number) => {
    await fetch(`/api/memory/${id}`, { method: "DELETE" });
    await loadData(query);
  };

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 py-6 grid grid-cols-1 lg:grid-cols-12 gap-5">
      <section className="lg:col-span-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-display font-semibold text-[#E8EDF2]">Long-Term SQLite Memory</h2>
            <p className="text-xs text-[#7D8DA1]">Facts and preferences injected into ORVION reasoning turns.</p>
          </div>
        </div>

        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-[#7D8DA1] absolute left-3 top-2.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                loadData(e.target.value);
              }}
              placeholder="Search memories..."
              className="w-full pl-8 pr-3 py-2 rounded-lg border hairline bg-[#0D1117] text-xs text-[#E8EDF2]"
            />
          </div>
        </div>

        <div className="p-4 rounded-xl border hairline bg-[#0D1117] space-y-2.5">
          <div className="flex gap-2">
            <input
              type="text"
              value={newContent}
              onChange={(e) => setNewContent(e.target.value)}
              placeholder="Store a new persistent fact..."
              className="flex-1 px-3 py-2 rounded-lg border hairline bg-[#07090D] text-xs text-[#E8EDF2]"
            />
            <input
              type="text"
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              placeholder="tag"
              className="w-24 px-2.5 py-2 rounded-lg border hairline bg-[#07090D] text-xs font-mono text-[#E8EDF2]"
            />
            <button
              type="button"
              onClick={addMemory}
              className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-sky-400 text-[#07090D] text-xs font-medium hover:bg-sky-300 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              Save
            </button>
          </div>
        </div>

        <div className="rounded-xl border hairline bg-[#0D1117] divide-y divide-white/[0.06]">
          {memories.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#7D8DA1]">
              <Database className="w-6 h-6 text-slate-600 mx-auto mb-2" />
              No memories stored yet.
            </div>
          ) : (
            memories.map((mem) => (
              <div key={mem.id} className="p-3.5 flex items-start justify-between gap-3">
                <div>
                  <span className="inline-block px-1.5 py-0.5 rounded bg-sky-400/10 border border-sky-400/30 font-mono text-[10px] uppercase text-sky-300 mb-1">
                    {mem.category}
                  </span>
                  <p className="text-xs text-[#E8EDF2] leading-relaxed">{mem.content}</p>
                </div>
                <button
                  type="button"
                  onClick={() => deleteMemory(mem.id)}
                  aria-label="Delete memory"
                  className="p-1 text-[#7D8DA1] hover:text-rose-400 cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </section>

      <section className="lg:col-span-6 space-y-4">
        <div>
          <h2 className="text-lg font-display font-semibold text-[#E8EDF2]">Execution Audit Log</h2>
          <p className="text-xs text-[#7D8DA1]">Recent subsystem tool runs, approvals, and timings.</p>
        </div>

        <div className="rounded-xl border hairline bg-[#0D1117] divide-y divide-white/[0.06] max-h-[600px] overflow-y-auto">
          {logs.length === 0 ? (
            <div className="p-8 text-center text-xs text-[#7D8DA1]">No execution logs recorded yet.</div>
          ) : (
            logs.map((log) => (
              <div key={log.id} className="p-3.5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-sky-300">{log.tool_name}</span>
                  <div className="flex items-center gap-2 font-mono text-[10px] tabular-nums">
                    <span
                      className={`px-1.5 py-0.5 rounded uppercase ${
                        log.status === "success"
                          ? "bg-emerald-500/10 text-emerald-300"
                          : "bg-amber-500/10 text-amber-300"
                      }`}
                    >
                      {log.status}
                    </span>
                    <span className="text-[#7D8DA1]">{log.duration_ms}ms</span>
                  </div>
                </div>
                <p className="text-xs text-[#7D8DA1] truncate">{log.output_preview}</p>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
