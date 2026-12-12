"""ORVION FastAPI backend: REST API, live WebSocket telemetry/reasoning stream, and HUD static host."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.core.brain import orvion_brain
from backend.core.config import BASE_DIR, OUTPUTS_DIR, config_manager
from backend.core.memory import memory_store
from backend.core.voice import synthesize_speech
from backend.tools.registry import tool_registry

FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    for sub in ("presentations", "captures", "code", "images"):
        (OUTPUTS_DIR / sub).mkdir(parents=True, exist_ok=True)
    tool_registry.write_manifest()
    yield


app = FastAPI(title="ORVION Core API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")

if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


# --- Request Models ---
class ChatRequest(BaseModel):
    session_id: str = "default"
    message: str = ""
    image_data_url: str | None = None


class SessionCreate(BaseModel):
    title: str = "New Command Session"


class ApprovalRequest(BaseModel):
    approved: bool


class ToolToggleRequest(BaseModel):
    enabled: bool


class ToolExecuteRequest(BaseModel):
    arguments: dict[str, Any] = {}


class PresentationRequest(BaseModel):
    topic: str
    slide_count: int = 6


class CodeRequest(BaseModel):
    prompt: str
    language: str = "python"


class ImageGenRequest(BaseModel):
    prompt: str


class VisionAnalyzeRequest(BaseModel):
    prompt: str = "Analyze this image clearly and concisely."
    image_data_url: str | None = None
    image_path: str | None = None


class MemoryCreate(BaseModel):
    content: str
    category: str = "general"


class VoiceTTSRequest(BaseModel):
    text: str
    voice: str | None = None


# --- Core Health & Telemetry ---
@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "online",
        "system": "ORVION",
        "tagline": "Think. Understand. Execute.",
        "active_provider": config_manager.resolve_active_provider(),
        "tools_count": len(tool_registry.tools),
    }


@app.get("/api/telemetry")
async def get_telemetry() -> dict[str, Any]:
    res = await tool_registry.execute("get_system_telemetry", {})
    return res.data


# --- Sessions & Chat ---
@app.get("/api/sessions")
async def list_sessions() -> list[dict[str, Any]]:
    return memory_store.list_sessions()


@app.post("/api/sessions")
async def create_session(payload: SessionCreate) -> dict[str, Any]:
    return memory_store.create_session(payload.title)


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str) -> dict[str, Any]:
    deleted = memory_store.delete_session(session_id)
    return {"deleted": deleted}


@app.get("/api/sessions/{session_id}/messages")
async def get_session_messages(session_id: str) -> list[dict[str, Any]]:
    return memory_store.get_messages(session_id)


@app.post("/api/chat")
async def chat(payload: ChatRequest) -> dict[str, Any]:
    return await orvion_brain.process_turn(
        session_id=payload.session_id,
        user_text=payload.message,
        image_data_url=payload.image_data_url,
    )


@app.post("/api/approvals/{approval_id}")
async def resolve_approval(approval_id: str, payload: ApprovalRequest) -> dict[str, Any]:
    return await orvion_brain.resolve_approval(approval_id, payload.approved)


# --- Tools & Extensions ---
@app.get("/api/tools")
async def list_tools() -> list[dict[str, Any]]:
    return tool_registry.list_tools()


@app.patch("/api/tools/{tool_name}")
async def toggle_tool(tool_name: str, payload: ToolToggleRequest) -> dict[str, Any]:
    updated = tool_registry.set_enabled(tool_name, payload.enabled)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    return updated


@app.post("/api/tools/{tool_name}/execute")
async def execute_tool_direct(tool_name: str, payload: ToolExecuteRequest) -> dict[str, Any]:
    res = await tool_registry.execute(tool_name, payload.arguments)
    return res.model_dump()


# --- Vision ---
@app.get("/api/vision/capture")
async def vision_capture() -> dict[str, Any]:
    res = await tool_registry.execute("capture_screen", {})
    return res.model_dump()


@app.post("/api/vision/analyze")
async def vision_analyze(payload: VisionAnalyzeRequest) -> dict[str, Any]:
    res = await tool_registry.execute(
        "analyze_image",
        {
            "prompt": payload.prompt,
            "image_data_url": payload.image_data_url or "",
            "image_path": payload.image_path or "",
        },
    )
    return res.model_dump()


@app.post("/api/vision/upload")
async def vision_upload(
    file: UploadFile = File(...),
    prompt: str = Form("Analyze this image thoroughly."),
) -> dict[str, Any]:
    raw = await file.read()
    mime = file.content_type or "image/png"
    b64 = base64.b64encode(raw).decode("ascii")
    data_url = f"data:{mime};base64,{b64}"
    res = await tool_registry.execute("analyze_image", {"prompt": prompt, "image_data_url": data_url})
    return res.model_dump()


# --- Studio & Artifacts ---
@app.post("/api/studio/presentation")
async def create_presentation(payload: PresentationRequest) -> dict[str, Any]:
    res = await tool_registry.execute(
        "generate_presentation",
        {"topic": payload.topic, "slide_count": payload.slide_count},
    )
    return res.model_dump()


@app.post("/api/studio/code")
async def create_code(payload: CodeRequest) -> dict[str, Any]:
    res = await tool_registry.execute(
        "generate_code_artifact",
        {"prompt": payload.prompt, "language": payload.language},
    )
    return res.model_dump()


@app.post("/api/studio/image")
async def create_image(payload: ImageGenRequest) -> dict[str, Any]:
    res = await tool_registry.execute("generate_image", {"prompt": payload.prompt})
    return res.model_dump()


@app.get("/api/artifacts")
async def list_artifacts() -> dict[str, Any]:
    res = await tool_registry.execute("list_artifacts", {})
    return res.data


@app.delete("/api/artifacts/{category}/{filename}")
async def delete_artifact(category: str, filename: str) -> dict[str, Any]:
    if category not in {"presentations", "captures", "code", "images"}:
        raise HTTPException(status_code=400, detail="Invalid artifact category")
    target = (OUTPUTS_DIR / category / filename).resolve()
    if OUTPUTS_DIR.resolve() not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="Artifact not found")
    target.unlink()
    return {"deleted": True, "filename": filename}


# --- Memory & Logs ---
@app.get("/api/memory")
async def list_memories(q: str = "") -> list[dict[str, Any]]:
    return memory_store.search_memories(query=q, limit=100)


@app.post("/api/memory")
async def add_memory(payload: MemoryCreate) -> dict[str, Any]:
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="Memory content cannot be empty")
    return memory_store.add_memory(payload.content, payload.category)


@app.delete("/api/memory/{memory_id}")
async def delete_memory(memory_id: int) -> dict[str, Any]:
    return {"deleted": memory_store.delete_memory(memory_id)}


@app.get("/api/logs")
async def get_action_logs() -> list[dict[str, Any]]:
    return memory_store.get_action_logs(limit=40)


# --- Settings ---
@app.get("/api/settings")
async def get_settings() -> dict[str, Any]:
    return config_manager.get_public()


@app.put("/api/settings")
async def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    return config_manager.update(payload)


# --- Voice Synthesis ---
@app.post("/api/voice/tts")
async def tts_endpoint(payload: VoiceTTSRequest) -> Response:
    cfg = config_manager.get()
    voice = payload.voice or cfg.tts_voice or "en-GB-RyanNeural"
    try:
        audio = await synthesize_speech(payload.text, voice=voice)
        if not audio:
            return Response(status_code=204)
        return Response(content=audio, media_type="audio/mpeg")
    except Exception as exc:
        return JSONResponse(status_code=503, content={"error": str(exc)})


# --- WebSocket Stream ---
@app.websocket("/ws/orvion")
async def orvion_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    send_lock = asyncio.Lock()

    async def safe_send(data: dict[str, Any]) -> None:
        async with send_lock:
            await websocket.send_text(json.dumps(data, default=str))

    async def telemetry_loop() -> None:
        tool = tool_registry.get("get_system_telemetry")
        while True:
            try:
                if tool and tool.enabled:
                    res = await tool.run()
                    await safe_send({"type": "telemetry", "data": res.data})
            except Exception:
                break
            await asyncio.sleep(2.5)

    telem_task = asyncio.create_task(telemetry_loop())

    try:
        await safe_send({"type": "phase", "phase": "idle", "detail": "Nucleus online."})
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            kind = msg.get("type")
            if kind == "chat":
                await orvion_brain.process_turn(
                    session_id=msg.get("session_id", "default"),
                    user_text=msg.get("message", ""),
                    image_data_url=msg.get("image_data_url"),
                    emit=safe_send,
                )
            elif kind == "approval":
                await orvion_brain.resolve_approval(
                    approval_id=msg.get("approval_id", ""),
                    approved=bool(msg.get("approved", False)),
                    emit=safe_send,
                )
            elif kind == "ping":
                await safe_send({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        with contextlib.suppress(Exception):
            await safe_send({"type": "error", "detail": str(exc)})
    finally:
        telem_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await telem_task


# --- SPA Frontend Serving ---
@app.get("/{full_path:path}")
async def serve_spa(full_path: str) -> Response:
    if full_path.startswith(("api/", "outputs/", "ws/")):
        raise HTTPException(status_code=404, detail="Not found")
    index_file = FRONTEND_DIST / "index.html"
    if not index_file.exists():
        return JSONResponse(
            status_code=200,
            content={
                "system": "ORVION",
                "tagline": "Think. Understand. Execute.",
                "message": "Backend is running. Build frontend/dist to view the HUD at http://localhost:8765",
            },
        )
    candidate = (FRONTEND_DIST / full_path).resolve()
    if full_path and FRONTEND_DIST.resolve() in candidate.parents and candidate.is_file():
        return FileResponse(candidate)
    return FileResponse(index_file)
