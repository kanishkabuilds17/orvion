# ORVION

**Object-oriented Reasoning & Volumetric Information Organizing Nucleus**  
*Think. Understand. Execute.*

ORVION is a local-first AI operating assistant and volumetric HUD platform built with a FastAPI + WebSocket reasoning backend and a React 19 + TypeScript + Three.js frontend.

## Architecture

- **Backend (ackend/)**: FastAPI REST + WebSocket (/ws/orvion) server, SQLite session & long-term memory store (ackend/core/memory.py), Edge-TTS speech synthesis (ackend/core/voice.py), multi-provider reasoning nucleus (ackend/core/brain.py: Google Gemini Interactions API, OpenAI-compatible, local Ollama, and deterministic fallback), and a modular tool registry (ackend/tools/).
- **Frontend (rontend/)**: Vite + React 19 + Tailwind CSS v4 HUD with a Three.js VolumetricNucleus, CommandDeck, TelemetryBar, MemoryPanel, ToolsPanel, StudioPanel, VisionPanel, and SettingsPanel.
- **Extensions (extensions/registry.json)**: Declarative schema registry for system, research, creator, vision, and memory tools with confirmation-gate controls.

## Quick Start

### 1. Backend
`ash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
python run_orvion.py
`

### 2. Frontend
`ash
cd frontend
npm install
npm run build
`

Then open http://localhost:8765 in your browser.
