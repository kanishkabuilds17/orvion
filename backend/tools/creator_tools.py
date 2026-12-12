"""Creative studio tools: Presentation Forge (PPTX), Code Forge, and Image Forge."""

from __future__ import annotations

import asyncio
import base64
import json
import re
import time
from datetime import datetime
from typing import Any

import httpx
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from backend.core.config import OUTPUTS_DIR, config_manager
from backend.tools.base import OrvionTool, ToolResult

PPT_DIR = OUTPUTS_DIR / "presentations"
CODE_DIR = OUTPUTS_DIR / "code"
IMAGES_DIR = OUTPUTS_DIR / "images"


def _slugify(text: str, default: str = "orvion_artifact") -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return (slug[:42] or default)


async def _llm_text(prompt: str) -> str | None:
    cfg = config_manager.get()
    active = config_manager.resolve_active_provider()
    if active == "gemini" and cfg.gemini_api_key:
        try:
            from google import genai

            def _call() -> str:
                client = genai.Client(api_key=cfg.gemini_api_key)
                if hasattr(client, "interactions"):
                    inter = client.interactions.create(
                        model=cfg.gemini_model or "gemini-4-hydrogen",
                        input=prompt,
                    )
                    return inter.output_text or ""
                resp = client.models.generate_content(model=cfg.gemini_model or "gemini-4-hydrogen", contents=prompt)
                return getattr(resp, "text", "") or ""

            return await asyncio.wait_for(asyncio.to_thread(_call), timeout=25.0)
        except Exception:
            return None

    if active in {"openai", "ollama"}:
        base_url = cfg.openai_base_url if active == "openai" else cfg.ollama_base_url
        model = cfg.openai_model if active == "openai" else cfg.ollama_model
        headers = {"Content-Type": "application/json"}
        if active == "openai" and cfg.openai_api_key:
            headers["Authorization"] = f"Bearer {cfg.openai_api_key}"
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                r = await client.post(
                    f"{base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json={"model": model, "messages": [{"role": "user", "content": prompt}]},
                )
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
        except Exception:
            return None
    return None


def _build_default_slides(topic: str, slide_count: int) -> list[dict[str, Any]]:
    clean = topic.strip().title() or "ORVION Briefing"
    templates = [
        {
            "title": "Executive Overview",
            "bullets": [
                f"Strategic scope and core objectives for {clean}.",
                "Key operational drivers, target stakeholders, and immediate priorities.",
                "How unified orchestration compresses cycle time from ideation to execution.",
            ],
        },
        {
            "title": "System Architecture & Core Pillars",
            "bullets": [
                "Modular object-oriented decomposition separating reasoning, context, and action.",
                "Low-latency telemetry feedback loops with deterministic safety guardrails.",
                "Scalable integration across local compute, web intelligence, and multimodal vision.",
            ],
        },
        {
            "title": "Think · Understand · Execute Workflow",
            "bullets": [
                "Think: Ingest prompt context, persistent memory, and live environment signals.",
                "Understand: Resolve user intent into verifiable, structured tool invocations.",
                "Execute: Deliver measurable artifacts with audit logs and human-in-the-loop control.",
            ],
        },
        {
            "title": "Key Metrics & Performance Targets",
            "bullets": [
                "Sub-second telemetry visibility across CPU, memory, and subsystem health.",
                "Zero-friction artifact generation for briefings, code modules, and visual captures.",
                "100% traceability via structured SQLite execution records.",
            ],
        },
        {
            "title": "Implementation Roadmap",
            "bullets": [
                f"Phase 1: Core foundation and baseline validation for {clean}.",
                "Phase 2: Automated workflows, domain extensions, and external API integrations.",
                "Phase 3: Production hardening, packaging, and continuous telemetry tuning.",
            ],
        },
        {
            "title": "Summary & Next Actions",
            "bullets": [
                f"{clean} is structured for rapid iteration and reliable operational delivery.",
                "Prioritize high-leverage pilot modules before scaling across environments.",
                "Review generated artifacts and confirm next execution milestone.",
            ],
        },
    ]
    while len(templates) < max(3, slide_count - 1):
        idx = len(templates) + 1
        templates.append(
            {
                "title": f"Deep Dive Module {idx}",
                "bullets": [
                    f"Technical considerations and design trade-offs for {clean}.",
                    "Validation criteria, risk mitigation, and operational readiness.",
                    "Recommended tooling and instrumentation checkpoints.",
                ],
            }
        )
    return templates[: max(3, slide_count - 1)]


def _render_pptx(topic: str, slides_data: list[dict[str, Any]], out_path) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    bg_color = RGBColor(10, 14, 22)
    panel_color = RGBColor(17, 24, 36)
    cyan = RGBColor(56, 189, 248)
    amber = RGBColor(245, 158, 11)
    text_primary = RGBColor(232, 237, 242)
    text_muted = RGBColor(139, 157, 178)

    def _style_bg(slide) -> None:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = bg_color
        # Top accent hairline
        bar = slide.shapes.add_shape(1, Inches(0.6), Inches(0.45), Inches(12.133), Inches(0.03))
        bar.fill.solid()
        bar.fill.fore_color.rgb = cyan
        bar.line.fill.background()

    # Title Slide
    s0 = prs.slides.add_slide(blank)
    _style_bg(s0)
    kicker = s0.shapes.add_textbox(Inches(0.8), Inches(1.4), Inches(10), Inches(0.4))
    p = kicker.text_frame.paragraphs[0]
    p.text = "ORVION // EXECUTIVE BRIEFING"
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = cyan

    title_box = s0.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.6), Inches(2.1))
    tf = title_box.text_frame
    tf.word_wrap = True
    tp = tf.paragraphs[0]
    tp.text = topic.strip().title() or "ORVION Briefing"
    tp.font.size = Pt(44)
    tp.font.bold = True
    tp.font.color.rgb = text_primary

    sub_box = s0.shapes.add_textbox(Inches(0.8), Inches(4.5), Inches(11.0), Inches(1.0))
    sp = sub_box.text_frame.paragraphs[0]
    sp.text = "Think. Understand. Execute. — Generated by ORVION Presentation Forge"
    sp.font.size = Pt(18)
    sp.font.color.rgb = text_muted

    # Content Slides
    for idx, item in enumerate(slides_data, start=1):
        slide = prs.slides.add_slide(blank)
        _style_bg(slide)

        num_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.68), Inches(4), Inches(0.35))
        np_p = num_box.text_frame.paragraphs[0]
        np_p.text = f"SECTION {idx:02d}"
        np_p.font.size = Pt(11)
        np_p.font.bold = True
        np_p.font.color.rgb = amber

        hdr_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.02), Inches(11.6), Inches(0.9))
        hf = hdr_box.text_frame
        hf.word_wrap = True
        hp = hf.paragraphs[0]
        hp.text = str(item.get("title", f"Slide {idx}"))
        hp.font.size = Pt(30)
        hp.font.bold = True
        hp.font.color.rgb = text_primary

        card = slide.shapes.add_shape(1, Inches(0.8), Inches(2.1), Inches(11.7), Inches(4.65))
        card.fill.solid()
        card.fill.fore_color.rgb = panel_color
        card.line.color.rgb = RGBColor(40, 56, 76)

        body_box = slide.shapes.add_textbox(Inches(1.15), Inches(2.4), Inches(11.0), Inches(4.1))
        bf = body_box.text_frame
        bf.word_wrap = True
        bullets = item.get("bullets") or []
        for b_idx, bullet in enumerate(bullets[:5]):
            bp = bf.paragraphs[0] if b_idx == 0 else bf.add_paragraph()
            bp.text = f"▸  {bullet}"
            bp.font.size = Pt(20)
            bp.font.color.rgb = text_primary
            bp.space_after = Pt(16)

    prs.save(str(out_path))


class PresentationForgeTool(OrvionTool):
    name = "generate_presentation"
    display_name = "Presentation Forge"
    category = "creator"
    description = "Generate a styled 16:9 PowerPoint (.pptx) presentation deck on any topic."
    parameters = {
        "type": "object",
        "properties": {
            "topic": {"type": "string", "description": "Presentation topic or title."},
            "slide_count": {"type": "integer", "description": "Target total slide count (4 to 10, default 6)."},
        },
        "required": ["topic"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        topic = str(kwargs.get("topic", "ORVION Overview")).strip()
        slide_count = min(max(int(kwargs.get("slide_count", 6) or 6), 4), 10)
        PPT_DIR.mkdir(parents=True, exist_ok=True)

        slides_data: list[dict[str, Any]] | None = None
        llm_prompt = (
            f"Create a {slide_count - 1}-slide structured outline for a professional presentation on '{topic}'. "
            'Return ONLY valid JSON array of objects: [{"title": "...", "bullets": ["...", "...", "..."]}].'
        )
        raw_llm = await _llm_text(llm_prompt)
        if raw_llm:
            match = re.search(r"\[[\s\S]*\]", raw_llm)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                    if isinstance(parsed, list) and parsed:
                        slides_data = parsed[: slide_count - 1]
                except Exception:
                    slides_data = None

        if not slides_data:
            slides_data = _build_default_slides(topic, slide_count)

        filename = f"{_slugify(topic)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pptx"
        out_path = PPT_DIR / filename
        await asyncio.to_thread(_render_pptx, topic, slides_data, out_path)
        artifact_url = f"/outputs/presentations/{filename}"

        return ToolResult(
            success=True,
            summary=f"Generated {len(slides_data) + 1}-slide presentation '{filename}' for '{topic}'.",
            data={
                "topic": topic,
                "filename": filename,
                "slide_count": len(slides_data) + 1,
                "slides": slides_data,
            },
            artifact_url=artifact_url,
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )


class CodeForgeTool(OrvionTool):
    name = "generate_code_artifact"
    display_name = "Code Forge"
    category = "creator"
    description = "Generate a clean source code file (.py, .ts, .html, .json, .md) and save it to workspace outputs."
    parameters = {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "What the code should do."},
            "language": {"type": "string", "description": "Target language: python, typescript, html, json, or markdown."},
        },
        "required": ["prompt"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        prompt = str(kwargs.get("prompt", "utility script")).strip()
        lang = str(kwargs.get("language", "python")).strip().lower()
        ext_map = {"python": "py", "py": "py", "typescript": "ts", "ts": "ts", "javascript": "js", "js": "js", "html": "html", "json": "json", "markdown": "md", "md": "md"}
        ext = ext_map.get(lang, "py")

        code_text = await _llm_text(
            f"Write clean, production-ready {lang} code for: {prompt}. Return ONLY the code without explanation."
        )
        if code_text:
            fence = re.search(r"```[a-zA-Z0-9]*\n([\s\S]*?)```", code_text)
            if fence:
                code_text = fence.group(1).strip()
        else:
            if ext == "py":
                code_text = (
                    f'"""Generated by ORVION Code Forge.\nTask: {prompt}\n"""\n\n'
                    "from datetime import datetime\n\n\n"
                    "def main() -> None:\n"
                    f'    print("[ORVION] Executing blueprint: {prompt}")\n'
                    '    print(f"Timestamp: {datetime.now().isoformat()}")\n\n\n'
                    'if __name__ == "__main__":\n'
                    "    main()\n"
                )
            elif ext == "html":
                code_text = (
                    "<!doctype html>\n<html lang=\"en\">\n<head><meta charset=\"utf-8\">"
                    f"<title>{prompt}</title></head>\n<body style=\"background:#07090d;color:#e8edf2;font-family:sans-serif;padding:2rem\">"
                    f"<h1>{prompt}</h1><p>Generated by ORVION Code Forge.</p></body></html>\n"
                )
            else:
                code_text = f"// Generated by ORVION Code Forge\n// Task: {prompt}\nexport const task = {json.dumps(prompt)};\n"

        CODE_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{_slugify(prompt, 'snippet')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
        out_path = CODE_DIR / filename
        out_path.write_text(code_text, encoding="utf-8")
        artifact_url = f"/outputs/code/{filename}"

        return ToolResult(
            success=True,
            summary=f"Generated {ext.upper()} artifact '{filename}' ({len(code_text.splitlines())} lines).",
            data={"filename": filename, "language": lang, "code": code_text},
            artifact_url=artifact_url,
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )


def _render_procedural_blueprint(prompt: str, out_path) -> None:
    w, h = 1024, 576
    img = Image.new("RGB", (w, h), (7, 9, 13))
    draw = ImageDraw.Draw(img)
    # Technical grid
    for x in range(0, w, 48):
        draw.line([(x, 0), (x, h)], fill=(20, 30, 44), width=1)
    for y in range(0, h, 48):
        draw.line([(0, y), (w, y)], fill=(20, 30, 44), width=1)
    cx, cy = w // 2, h // 2
    for radius, col in [(210, (24, 72, 102)), (150, (56, 189, 248)), (90, (245, 158, 11)), (38, (56, 189, 248))]:
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=col, width=2)
    draw.line([(cx - 250, cy), (cx + 250, cy)], fill=(35, 65, 90), width=1)
    draw.line([(cx, cy - 250), (cx, cy + 250)], fill=(35, 65, 90), width=1)
    draw.rectangle([28, 28, w - 28, h - 28], outline=(48, 70, 96), width=2)
    draw.text((48, 44), "ORVION // VOLUMETRIC CONCEPT RENDER", fill=(56, 189, 248))
    draw.text((48, h - 64), f"PROMPT: {prompt[:84]}", fill=(232, 237, 242))
    img.save(str(out_path), "PNG")


class ImageForgeTool(OrvionTool):
    name = "generate_image"
    display_name = "Visual Forge"
    category = "creator"
    description = "Generate an image with Gemini Nano Banana 2.1 (when Gemini API key is configured) or an offline volumetric schematic PNG."
    parameters = {
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Visual description to generate."}
        },
        "required": ["prompt"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        prompt = str(kwargs.get("prompt", "ORVION holographic core")).strip()
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{_slugify(prompt, 'render')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        out_path = IMAGES_DIR / filename

        cfg = config_manager.get()
        generated_via_ai = False
        if cfg.gemini_api_key and cfg.provider in {"auto", "gemini"}:
            try:
                from google import genai

                def _gen() -> bytes | None:
                    client = genai.Client(api_key=cfg.gemini_api_key)
                    if hasattr(client, "interactions"):
                        inter = client.interactions.create(
                            model="gemini-nano-banana-2.1",
                            input=prompt,
                            response_modalities=["image"],
                        )
                        if getattr(inter, "output_image", None) and getattr(inter.output_image, "data", None):
                            return base64.b64decode(inter.output_image.data)
                    return None

                img_bytes = await asyncio.to_thread(_gen)
                if img_bytes:
                    out_path.write_bytes(img_bytes)
                    generated_via_ai = True
            except Exception:
                generated_via_ai = False

        if not generated_via_ai:
            await asyncio.to_thread(_render_procedural_blueprint, prompt, out_path)

        artifact_url = f"/outputs/images/{filename}"
        mode_note = "Gemini Nano Banana 2.1" if generated_via_ai else "local schematic synthesizer (configure Gemini key for photorealistic AI imagery)"
        return ToolResult(
            success=True,
            summary=f"Generated visual artifact '{filename}' via {mode_note}.",
            data={"filename": filename, "prompt": prompt, "ai_generated": generated_via_ai},
            artifact_url=artifact_url,
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )
