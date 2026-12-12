"""Central tool registry, extensions/registry.json synchronization, and approval gates."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.core.config import EXTENSIONS_DIR, config_manager
from backend.core.memory import memory_store
from backend.tools.base import OrvionTool, ToolResult
from backend.tools.creator_tools import CodeForgeTool, ImageForgeTool, PresentationForgeTool
from backend.tools.memory_tools import ListArtifactsTool, RecallMemoryTool, RememberFactTool
from backend.tools.research_tools import WebFetchTool, WebSearchTool, YouTubeSummaryTool
from backend.tools.system_tools import ClipboardTool, OpenTargetTool, SafeShellTool, SystemTelemetryTool
from backend.tools.vision_tools import ImageAnalysisTool, ScreenCaptureTool

REGISTRY_JSON_PATH = EXTENSIONS_DIR / "registry.json"


@dataclass
class PendingApproval:
    approval_id: str
    session_id: str
    tool_name: str
    arguments: dict[str, Any]
    reason: str
    user_prompt: str


class ToolRegistry:
    """Manages ORVION's 13 object-oriented tools and confirmation gates."""

    def __init__(self, manifest_path: Path = REGISTRY_JSON_PATH) -> None:
        self.manifest_path = manifest_path
        self.tools: dict[str, OrvionTool] = {}
        self.pending_approvals: dict[str, PendingApproval] = {}
        self._register_defaults()
        self._sync_manifest()

    def _register_defaults(self) -> None:
        default_tools: list[OrvionTool] = [
            SystemTelemetryTool(),
            OpenTargetTool(),
            ClipboardTool(),
            SafeShellTool(),
            WebSearchTool(),
            WebFetchTool(),
            YouTubeSummaryTool(),
            ScreenCaptureTool(),
            ImageAnalysisTool(),
            PresentationForgeTool(),
            CodeForgeTool(),
            ImageForgeTool(),
            RememberFactTool(),
            RecallMemoryTool(),
            ListArtifactsTool(),
        ]
        for tool in default_tools:
            self.tools[tool.name] = tool

    def _sync_manifest(self) -> None:
        """Load enabled flags from extensions/registry.json and persist full metadata."""
        saved_states: dict[str, bool] = {}
        if self.manifest_path.exists():
            try:
                raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
                for item in raw.get("extensions", []):
                    if "name" in item and "enabled" in item:
                        saved_states[item["name"]] = bool(item["enabled"])
            except Exception:
                pass

        for name, tool in self.tools.items():
            if name in saved_states:
                tool.enabled = saved_states[name]

        self.write_manifest()

    def write_manifest(self) -> None:
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"extensions": [tool.to_metadata() for tool in self.tools.values()]}
        self.manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def list_tools(self) -> list[dict[str, Any]]:
        return [tool.to_metadata() for tool in self.tools.values()]

    def get(self, name: str) -> OrvionTool | None:
        return self.tools.get(name)

    def set_enabled(self, name: str, enabled: bool) -> dict[str, Any] | None:
        tool = self.tools.get(name)
        if not tool:
            return None
        tool.enabled = bool(enabled)
        self.write_manifest()
        return tool.to_metadata()

    def enabled_tools(self) -> list[OrvionTool]:
        return [t for t in self.tools.values() if t.enabled]

    def openai_schemas(self) -> list[dict[str, Any]]:
        return [t.to_openai_schema() for t in self.enabled_tools()]

    def gemini_schemas(self) -> list[dict[str, Any]]:
        return [t.to_gemini_schema() for t in self.enabled_tools()]

    def requires_approval(self, tool_name: str) -> bool:
        tool = self.tools.get(tool_name)
        if not tool:
            return False
        cfg = config_manager.get()
        return bool(tool.requires_confirmation and cfg.require_confirmation_for_os)

    def create_approval(self, session_id: str, tool_name: str, arguments: dict[str, Any], user_prompt: str) -> PendingApproval:
        approval_id = f"apr_{uuid.uuid4().hex[:10]}"
        reason = f"'{tool_name}' modifies OS/window state or runs a shell command."
        pending = PendingApproval(
            approval_id=approval_id,
            session_id=session_id,
            tool_name=tool_name,
            arguments=arguments,
            reason=reason,
            user_prompt=user_prompt,
        )
        self.pending_approvals[approval_id] = pending
        return pending

    async def execute(self, tool_name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        tool = self.tools.get(tool_name)
        args = arguments or {}
        if not tool:
            return ToolResult(success=False, summary=f"Unknown tool '{tool_name}'.", data={})
        if not tool.enabled:
            return ToolResult(success=False, summary=f"Tool '{tool_name}' is currently disabled.", data={})

        res = await tool.run(**args)
        memory_store.log_action(
            tool_name=tool_name,
            arguments=args,
            status="success" if res.success else "error",
            duration_ms=res.duration_ms,
            output_preview=res.summary,
        )
        return res


tool_registry = ToolRegistry()
