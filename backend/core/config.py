"""ORVION configuration management."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "backend" / "data"
CONFIG_PATH = DATA_DIR / "config.json"
OUTPUTS_DIR = BASE_DIR / "workspace_outputs"
EXTENSIONS_DIR = BASE_DIR / "extensions"


class OrvionConfig(BaseModel):
    """Persistent configuration for ORVION."""

    provider: Literal["auto", "gemini", "openai", "ollama", "local"] = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "llama3.2"
    tts_engine: Literal["edge", "browser"] = "edge"
    tts_voice: str = "en-GB-RyanNeural"
    require_confirmation_for_os: bool = True
    user_name: str = "Sir"


def _mask_secret(secret: str) -> str:
    """Return a masked representation of an API key."""
    clean = (secret or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}...{clean[-4:]}"


def _is_masked(value: str) -> bool:
    """Check whether a string looks like our masked placeholder."""
    clean = (value or "").strip()
    return ("..." in clean and len(clean) >= 11) or (bool(clean) and set(clean) == {"*"})


class ConfigManager:
    """Loads, saves, and masks ORVION configuration."""

    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._config = self._load_or_create()

    def _load_or_create(self) -> OrvionConfig:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                return OrvionConfig(**raw)
            except Exception:
                pass
        cfg = OrvionConfig()
        self._write(cfg)
        return cfg

    def _write(self, cfg: OrvionConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")

    def get(self) -> OrvionConfig:
        """Return effective configuration including env var fallbacks for keys."""
        cfg = self._config.model_copy()
        if not cfg.gemini_api_key:
            cfg.gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not cfg.openai_api_key:
            cfg.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        return cfg

    def get_public(self) -> dict:
        """Return configuration safe for frontend consumption with masked API keys."""
        effective = self.get()
        data = effective.model_dump()
        data["has_gemini_key"] = bool(effective.gemini_api_key)
        data["has_openai_key"] = bool(effective.openai_api_key)
        data["gemini_api_key"] = _mask_secret(effective.gemini_api_key)
        data["openai_api_key"] = _mask_secret(effective.openai_api_key)
        data["active_provider"] = self.resolve_active_provider()
        return data

    def resolve_active_provider(self) -> str:
        """Determine which reasoning backend is currently active."""
        cfg = self.get()
        if cfg.provider == "local":
            return "local"
        if cfg.provider == "gemini":
            return "gemini" if cfg.gemini_api_key else "local"
        if cfg.provider == "openai":
            return "openai" if cfg.openai_api_key else "local"
        if cfg.provider == "ollama":
            return "ollama"
        # Auto mode: prefer Gemini -> OpenAI -> Local deterministic nucleus
        if cfg.gemini_api_key:
            return "gemini"
        if cfg.openai_api_key:
            return "openai"
        return "local"

    def update(self, payload: dict) -> dict:
        """Update config fields while preserving existing secrets when masked/blank."""
        current = self._config.model_dump()
        for key, value in payload.items():
            if key not in current:
                continue
            if key in {"gemini_api_key", "openai_api_key"}:
                if value is None:
                    continue
                text_val = str(value).strip()
                if text_val == "" or _is_masked(text_val):
                    continue
                if text_val == "__CLEAR__":
                    current[key] = ""
                else:
                    current[key] = text_val
            else:
                current[key] = value
        self._config = OrvionConfig(**current)
        self._write(self._config)
        return self.get_public()


config_manager = ConfigManager()
