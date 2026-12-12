"""Desktop screen capture and multimodal vision analysis tools."""

from __future__ import annotations

import asyncio
import base64
import io
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageGrab, ImageStat

from backend.core.config import OUTPUTS_DIR, config_manager
from backend.tools.base import OrvionTool, ToolResult

CAPTURES_DIR = OUTPUTS_DIR / "captures"


def _analyze_locally(img: Image.Image) -> dict[str, Any]:
    rgb = img.convert("RGB")
    stat = ImageStat.Stat(rgb)
    r, g, b = [round(v, 1) for v in stat.mean]
    luminance = round((0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 * 100, 1)
    return {
        "width": img.width,
        "height": img.height,
        "mode": img.mode,
        "aspect_ratio": f"{round(img.width / max(img.height, 1), 2)}:1",
        "mean_rgb": [r, g, b],
        "brightness_percent": luminance,
    }


async def _vision_llm_analyze(image_bytes: bytes, mime_type: str, prompt: str) -> str | None:
    cfg = config_manager.get()
    active = config_manager.resolve_active_provider()
    b64 = base64.b64encode(image_bytes).decode("ascii")

    if active == "gemini" and cfg.gemini_api_key:
        try:
            from google import genai

            def _call() -> str:
                client = genai.Client(api_key=cfg.gemini_api_key)
                if hasattr(client, "interactions"):
                    interaction = client.interactions.create(
                        model=cfg.gemini_model or "gemini-4-hydrogen",
                        input=[
                            {"type": "text", "text": prompt},
                            {"type": "image", "data": b64, "mime_type": mime_type},
                        ],
                    )
                    return interaction.output_text or ""
                resp = client.models.generate_content(
                    model=cfg.gemini_model or "gemini-4-hydrogen",
                    contents=[prompt, {"inline_data": {"mime_type": mime_type, "data": b64}}],
                )
                return getattr(resp, "text", "") or ""

            return await asyncio.wait_for(asyncio.to_thread(_call), timeout=25.0)
        except Exception as exc:
            return f"Gemini Vision call failed: {exc}"

    if active in {"openai", "ollama"}:
        base_url = cfg.openai_base_url if active == "openai" else cfg.ollama_base_url
        model = cfg.openai_model if active == "openai" else cfg.ollama_model
        headers = {"Content-Type": "application/json"}
        if active == "openai" and cfg.openai_api_key:
            headers["Authorization"] = f"Bearer {cfg.openai_api_key}"
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                    ],
                }
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload)
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
        except Exception as exc:
            return f"Vision API call failed: {exc}"

    return None


class ScreenCaptureTool(OrvionTool):
    name = "capture_screen"
    display_name = "Screen Capture"
    category = "vision"
    description = "Capture a live screenshot of the Windows desktop and save it as a workspace artifact."
    parameters = {
        "type": "object",
        "properties": {},
        "required": [],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screen_{stamp}.png"
        out_path = CAPTURES_DIR / filename

        try:
            img = await asyncio.to_thread(ImageGrab.grab)
            await asyncio.to_thread(img.save, out_path, "PNG")
            metrics = _analyze_locally(img)
            artifact_url = f"/outputs/captures/{filename}"
            return ToolResult(
                success=True,
                summary=f"Captured desktop screen ({metrics['width']}x{metrics['height']}) to {filename}.",
                data={"filename": filename, "path": str(out_path), **metrics},
                artifact_url=artifact_url,
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Screen capture failed: {exc}",
                data={"error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )


class ImageAnalysisTool(OrvionTool):
    name = "analyze_image"
    display_name = "Vision Analyzer"
    category = "vision"
    description = "Inspect a captured screenshot, webcam frame, or uploaded image using Multimodal AI or local visual telemetry."
    parameters = {
        "type": "object",
        "properties": {
            "image_path": {"type": "string", "description": "Optional path or artifact URL under workspace_outputs/."},
            "image_data_url": {"type": "string", "description": "Optional base64 data URL (data:image/...;base64,...)."},
            "prompt": {"type": "string", "description": "Question or inspection goal for the image."},
        },
        "required": [],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        prompt = str(kwargs.get("prompt") or "Analyze this image clearly and concisely.").strip()
        image_data_url = str(kwargs.get("image_data_url") or "").strip()
        image_path_raw = str(kwargs.get("image_path") or "").strip()

        raw_bytes: bytes | None = None
        mime_type = "image/png"
        artifact_url: str | None = None

        try:
            if image_data_url.startswith("data:") and "," in image_data_url:
                header, b64_part = image_data_url.split(",", 1)
                if ";" in header:
                    mime_type = header[5:].split(";")[0] or "image/png"
                raw_bytes = base64.b64decode(b64_part)
                CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
                ext = "jpg" if "jpeg" in mime_type else "png"
                fname = f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
                saved = CAPTURES_DIR / fname
                saved.write_bytes(raw_bytes)
                artifact_url = f"/outputs/captures/{fname}"
            elif image_path_raw:
                rel = image_path_raw.replace("/outputs/", "").lstrip("/\\")
                candidate = Path(image_path_raw) if Path(image_path_raw).is_absolute() else (OUTPUTS_DIR / rel)
                if candidate.exists():
                    raw_bytes = candidate.read_bytes()
                    mime_type = "image/jpeg" if candidate.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
                    if OUTPUTS_DIR in candidate.resolve().parents:
                        artifact_url = "/outputs/" + candidate.resolve().relative_to(OUTPUTS_DIR.resolve()).as_posix()

            if raw_bytes is None:
                # Fallback to capturing current screen
                cap_res = await ScreenCaptureTool().run()
                if not cap_res.success:
                    return cap_res
                raw_bytes = Path(cap_res.data["path"]).read_bytes()
                artifact_url = cap_res.artifact_url

            img = Image.open(io.BytesIO(raw_bytes))
            metrics = _analyze_locally(img)
            ai_notes = await _vision_llm_analyze(raw_bytes, mime_type, prompt)

            if ai_notes:
                summary = ai_notes
            else:
                summary = (
                    f"Local visual inspection complete ({metrics['width']}x{metrics['height']}, "
                    f"aspect {metrics['aspect_ratio']}, brightness {metrics['brightness_percent']}%). "
                    "Add a Gemini or OpenAI API key in Settings to enable full multimodal AI vision reasoning."
                )

            return ToolResult(
                success=True,
                summary=summary,
                data={"metrics": metrics, "ai_analysis": ai_notes, "prompt": prompt},
                artifact_url=artifact_url,
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Vision analysis failed: {exc}",
                data={"error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
