"""Persistent memory and workspace artifact inspection tools."""

from __future__ import annotations

import time
from typing import Any

from backend.core.config import OUTPUTS_DIR
from backend.core.memory import memory_store
from backend.tools.base import OrvionTool, ToolResult


class RememberFactTool(OrvionTool):
    name = "remember_fact"
    display_name = "Memory Writer"
    category = "memory"
    description = "Store an important user preference, project detail, or fact in ORVION's persistent SQLite memory."
    parameters = {
        "type": "object",
        "properties": {
            "fact": {"type": "string", "description": "The information to remember."},
            "category": {"type": "string", "description": "Category tag (e.g. preference, project, identity, general)."},
        },
        "required": ["fact"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        fact = str(kwargs.get("fact", "")).strip()
        category = str(kwargs.get("category", "general")).strip() or "general"
        if not fact:
            return ToolResult(success=False, summary="No fact provided to store.", data={})
        entry = memory_store.add_memory(fact, category=category)
        return ToolResult(
            success=True,
            summary=f"Stored memory #{entry['id']} under [{entry['category']}]: {entry['content']}",
            data={"memory": entry},
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )


class RecallMemoryTool(OrvionTool):
    name = "recall_memories"
    display_name = "Memory Recall"
    category = "memory"
    description = "Search ORVION's persistent SQLite memory for stored facts and user preferences."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Optional search filter; leave empty for recent memories."}
        },
        "required": [],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        query = str(kwargs.get("query", "")).strip()
        items = memory_store.search_memories(query=query, limit=25)
        return ToolResult(
            success=True,
            summary=f"Found {len(items)} matching memory record(s)." if items else "No matching memories found.",
            data={"query": query, "memories": items},
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )


class ListArtifactsTool(OrvionTool):
    name = "list_artifacts"
    display_name = "Artifact Index"
    category = "memory"
    description = "List all presentations, screenshots, code files, and generated images in ORVION workspace outputs."
    parameters = {
        "type": "object",
        "properties": {},
        "required": [],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        items: list[dict[str, Any]] = []
        for category in ("presentations", "captures", "code", "images"):
            folder = OUTPUTS_DIR / category
            if not folder.exists():
                continue
            for file in sorted(folder.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if file.is_file():
                    stat = file.stat()
                    items.append(
                        {
                            "category": category,
                            "filename": file.name,
                            "size_bytes": stat.st_size,
                            "modified_ts": stat.st_mtime,
                            "url": f"/outputs/{category}/{file.name}",
                        }
                    )
        return ToolResult(
            success=True,
            summary=f"Indexed {len(items)} workspace artifact(s).",
            data={"artifacts": items},
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
