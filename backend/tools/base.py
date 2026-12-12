"""Base classes for ORVION object-oriented tools."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """Structured result returned by every ORVION tool."""

    success: bool
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    artifact_url: str | None = None
    duration_ms: int = 0


class OrvionTool(ABC):
    """Abstract base class for all ORVION tools."""

    name: str
    display_name: str
    category: Literal["system", "research", "vision", "creator", "memory"]
    description: str
    parameters: dict[str, Any]
    requires_confirmation: bool = False
    enabled: bool = True

    @abstractmethod
    async def run(self, **kwargs: Any) -> ToolResult:
        """Execute the tool with keyword arguments."""

    def to_metadata(self) -> dict[str, Any]:
        """Return tool metadata for frontend UI and extension registry."""
        return {
            "name": self.name,
            "display_name": self.display_name,
            "category": self.category,
            "description": self.description,
            "parameters": self.parameters,
            "requires_confirmation": self.requires_confirmation,
            "enabled": self.enabled,
        }

    def to_openai_schema(self) -> dict[str, Any]:
        """Return OpenAI / Ollama function-calling schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def to_gemini_schema(self) -> dict[str, Any]:
        """Return Gemini Interactions API function tool declaration."""
        return {
            "type": "function",
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }
