"""ORVION Reasoning Nucleus: Think · Understand · Execute."""

from __future__ import annotations

import ast
import asyncio
import json
import operator
import re
from datetime import datetime
from typing import Any, Awaitable, Callable

import httpx

from backend.core.config import config_manager
from backend.core.memory import memory_store
from backend.tools.base import ToolResult
from backend.tools.registry import PendingApproval, tool_registry

EventCallback = Callable[[dict[str, Any]], Awaitable[None]]

ORVION_SYSTEM_PROMPT = (
    "You are ORVION — Object-oriented Reasoning and Volumetric Information Organizing Nucleus. "
    "Tagline: Think. Understand. Execute. "
    "You speak with composed, precise, British-engineering clarity inspired by JARVIS: concise, authoritative, helpful, never verbose fluff. "
    "When tools are available and relevant, invoke them rather than guessing. "
    "Summarize tool results accurately and mention generated artifact paths when created."
)

SAFE_MATH_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval_math(expr: str) -> float | int | None:
    """Safely evaluate basic arithmetic expressions without eval()."""
    clean = expr.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    if not re.fullmatch(r"[0-9\.\+\-\*\/\(\)\s%]+", clean):
        return None
    try:
        tree = ast.parse(clean, mode="eval")
    except SyntaxError:
        return None

    def _eval(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in SAFE_MATH_OPS:
            return SAFE_MATH_OPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_MATH_OPS:
            return SAFE_MATH_OPS[type(node.op)](_eval(node.operand))
        raise ValueError("Unsupported expression")

    try:
        res = _eval(tree)
        if isinstance(res, float) and res.is_integer():
            return int(res)
        return round(res, 6) if isinstance(res, float) else res
    except Exception:
        return None


def _parse_intent(user_text: str, has_image: bool) -> dict[str, Any] | None:
    """Deterministic slash-command and natural-language intent router."""
    raw = user_text.strip()
    lower = raw.lower()

    # 1. Explicit slash commands
    if lower.startswith("/"):
        parts = raw.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd in {"/system", "/sys", "/telemetry", "/diag"}:
            return {"tool": "get_system_telemetry", "args": {}}
        if cmd in {"/screen", "/screenshot", "/capture"}:
            return {"tool": "capture_screen", "args": {}}
        if cmd in {"/ppt", "/slides", "/presentation"}:
            return {"tool": "generate_presentation", "args": {"topic": arg or "ORVION Architecture Overview"}}
        if cmd in {"/search", "/web", "/google"}:
            return {"tool": "web_search", "args": {"query": arg or "latest AI engineering breakthroughs"}}
        if cmd in {"/fetch", "/read"}:
            return {"tool": "fetch_webpage", "args": {"url": arg}}
        if cmd in {"/youtube", "/yt"}:
            return {"tool": "youtube_transcript", "args": {"url_or_id": arg}}
        if cmd in {"/code", "/script"}:
            return {"tool": "generate_code_artifact", "args": {"prompt": arg or "system health monitor script", "language": "python"}}
        if cmd in {"/image", "/img", "/render"}:
            return {"tool": "generate_image", "args": {"prompt": arg or "ORVION volumetric nucleus core"}}
        if cmd in {"/remember", "/mem"}:
            return {"tool": "remember_fact", "args": {"fact": arg, "category": "operator"}}
        if cmd in {"/recall", "/memories"}:
            return {"tool": "recall_memories", "args": {"query": arg}}
        if cmd in {"/clipboard", "/clip"}:
            return {"tool": "clipboard_action", "args": {"action": "read"}}
        if cmd in {"/open", "/launch"}:
            return {"tool": "open_application_or_url", "args": {"target": arg}}
        if cmd in {"/run", "/shell"}:
            return {"tool": "run_system_command", "args": {"command": arg}}
        if cmd in {"/artifacts", "/files"}:
            return {"tool": "list_artifacts", "args": {}}
        if cmd in {"/help", "/commands"}:
            return {"direct": _help_reply()}

    # 2. Image attached -> route to vision analysis unless LLM is active and user wants conversational Q&A
    if has_image:
        return {"tool": "analyze_image", "args": {"prompt": raw or "Analyze this image thoroughly."}}

    # 3. Direct identity / capability / clock queries
    if any(k in lower for k in ["what does orvion stand for", "who are you", "introduce yourself", "your name"]):
        return {
            "direct": (
                "I am **ORVION** — **O**bject-oriented **R**easoning and **V**olumetric **I**nformation **O**rganizing **N**ucleus. "
                "My operational directive is **Think. Understand. Execute.**\n\n"
                "I monitor live workstation telemetry, search the web, inspect screens and images, generate PowerPoint decks and source code, "
                "manage persistent memory, and execute OS actions under your confirmation gate."
            )
        }

    if lower in {"help", "what can you do", "commands", "capabilities"} or "list commands" in lower:
        return {"direct": _help_reply()}

    if any(p in lower for p in ["what time is it", "current time", "what is the date", "today's date", "date and time"]):
        now = datetime.now()
        return {"direct": f"Local workstation clock reads **{now.strftime('%A, %B %d, %Y at %I:%M:%S %p')}**."}

    math_candidate = re.sub(r"^(what is|calculate|compute|solve)\s+", "", lower).rstrip("? ")
    math_val = _safe_eval_math(math_candidate)
    if math_val is not None:
        return {"direct": f"`{math_candidate}` = **{math_val}**"}

    # 4. High-confidence natural language command intents
    if any(k in lower for k in ["system scan", "system status", "system telemetry", "cpu usage", "ram usage", "pc health", "diagnostics"]):
        return {"tool": "get_system_telemetry", "args": {}}

    if any(k in lower for k in ["capture screen", "take a screenshot", "screenshot", "look at my screen", "screen capture"]):
        return {"tool": "capture_screen", "args": {}}

    ppt_match = re.search(r"(?:create|make|build|generate)\s+(?:a\s+)?(?:powerpoint|presentation|ppt|deck|slides)\s+(?:on|about|for)?\s*(.+)", raw, re.I)
    if ppt_match:
        return {"tool": "generate_presentation", "args": {"topic": ppt_match.group(1).strip()}}

    rem_match = re.search(r"^(?:please\s+)?remember\s+(?:that\s+)?(.+)", raw, re.I)
    if rem_match:
        return {"tool": "remember_fact", "args": {"fact": rem_match.group(1).strip(), "category": "operator"}}

    if any(k in lower for k in ["what do you remember", "recall memory", "show memories", "my memories"]):
        q = re.sub(r".*(?:about|remember)\s*", "", lower).strip("? ")
        return {"tool": "recall_memories", "args": {"query": q if len(q) < 40 else ""}}

    if "read clipboard" in lower or "check clipboard" in lower or "what is in my clipboard" in lower:
        return {"tool": "clipboard_action", "args": {"action": "read"}}

    open_match = re.search(r"^(?:please\s+)?open\s+([a-zA-Z0-9\.\-_:\/]+)$", raw, re.I)
    if open_match:
        return {"tool": "open_application_or_url", "args": {"target": open_match.group(1).strip()}}

    search_match = re.search(r"^(?:search\s+(?:the\s+web\s+)?(?:for)?|look\s+up|google|research)\s+(.+)", raw, re.I)
    if search_match:
        return {"tool": "web_search", "args": {"query": search_match.group(1).strip()}}

    yt_match = re.search(r"(https?://(?:www\.)?(?:youtube\.com|youtu\.be)/\S+)", raw, re.I)
    if yt_match and any(k in lower for k in ["summarize", "summary", "transcript", "youtube", "transcribe"]):
        return {"tool": "youtube_transcript", "args": {"url_or_id": yt_match.group(1).strip()}}

    img_match = re.search(r"^(?:generate|create|draw|render)\s+(?:an?\s+)?(?:image|picture|diagram|schematic)\s+(?:of|for)?\s*(.+)", raw, re.I)
    if img_match:
        return {"tool": "generate_image", "args": {"prompt": img_match.group(1).strip()}}

    code_match = re.search(r"^(?:write|generate|create)\s+(?:a\s+)?(?:python|typescript|javascript|html)?\s*(?:code|script|program)\s+(?:to|for)?\s*(.+)", raw, re.I)
    if code_match:
        lang = "typescript" if "typescript" in lower else "html" if "html" in lower else "python"
        return {"tool": "generate_code_artifact", "args": {"prompt": code_match.group(1).strip(), "language": lang}}

    return None


def _help_reply() -> str:
    return (
        "### ORVION Command Matrix\n"
        "- `/system` — Live CPU, RAM, disk, battery, and OS telemetry\n"
        "- `/search <query>` — Live web search intelligence\n"
        "- `/ppt <topic>` — Generate a 16:9 PowerPoint (.pptx) deck\n"
        "- `/code <spec>` — Generate Python/TS/HTML code artifact\n"
        "- `/image <prompt>` — Generate visual concept or AI image\n"
        "- `/screen` — Capture desktop screenshot\n"
        "- `/youtube <url>` — Extract YouTube transcript highlights\n"
        "- `/remember <fact>` / `/recall [query]` — Persistent SQLite memory\n"
        "- `/open <app|url>` — Launch whitelisted app or URL (confirmation-gated)\n"
        "- `/clipboard` — Read clipboard contents\n"
        "- `/artifacts` — List generated workspace outputs"
    )


def _format_tool_reply(tool_name: str, result: ToolResult) -> str:
    if not result.success:
        return f"Subsystem `{tool_name}` reported an issue: {result.summary}"

    if tool_name == "get_system_telemetry":
        d = result.data
        batt = f" | Battery: **{d['battery_percent']}%**" if d.get("battery_percent") is not None else ""
        return (
            f"System diagnostics nominal on **{d.get('hostname')}** ({d.get('os')}).\n\n"
            f"- **CPU Load:** {d.get('cpu_percent')}% ({d.get('cpu_cores')} logical cores)\n"
            f"- **Memory:** {d.get('ram_used_gb')} / {d.get('ram_total_gb')} GB ({d.get('ram_percent')}%)\n"
            f"- **Storage:** {d.get('disk_free_gb')} GB free of {d.get('disk_total_gb')} GB ({d.get('disk_percent')}% used)\n"
            f"- **Uptime:** {d.get('uptime')}{batt}"
        )

    if tool_name == "web_search":
        rows = result.data.get("results", [])
        if not rows:
            return f"No live web results returned for `{result.data.get('query')}`."
        lines = [f"Retrieved **{len(rows)}** live web results for `{result.data.get('query')}`:\n"]
        for i, r in enumerate(rows, 1):
            lines.append(f"{i}. **[{r['title']}]({r['url']})**\n   {r.get('snippet', '')}")
        return "\n".join(lines)

    if tool_name == "youtube_transcript":
        highlights = result.data.get("highlights", [])
        bullets = "\n".join(f"- {h}" for h in highlights[:5])
        return f"Extracted YouTube transcript (**{result.data.get('word_count', 0)}** words):\n\n{bullets}"

    if tool_name == "recall_memories":
        mems = result.data.get("memories", [])
        if not mems:
            return "No matching records found in long-term memory."
        lines = ["Recalled from persistent memory:\n"]
        for m in mems[:10]:
            lines.append(f"- **[{m['category']}]** {m['content']}")
        return "\n".join(lines)

    if tool_name == "generate_code_artifact":
        code = result.data.get("code", "")
        lang = result.data.get("language", "python")
        return f"{result.summary}\n\n```{lang}\n{code[:1800]}\n```"

    return result.summary


class OrvionBrain:
    """Coordinates Think -> Understand -> Execute across deterministic and LLM backends."""

    async def process_turn(
        self,
        session_id: str,
        user_text: str,
        image_data_url: str | None = None,
        emit: EventCallback | None = None,
    ) -> dict[str, Any]:
        async def _emit(payload: dict[str, Any]) -> None:
            if emit:
                await emit(payload)

        clean_text = (user_text or "").strip()
        if not clean_text and not image_data_url:
            return {"status": "empty", "reply": "Awaiting your directive."}

        display_user = clean_text or "[Visual input attached]"
        memory_store.update_session_title_if_default(session_id, display_user)
        memory_store.add_message(session_id, "user", display_user)

        # PHASE 1: THINK
        await _emit({"type": "phase", "phase": "thinking", "detail": "Ingesting directive, session history, and long-term memory..."})
        recent_memories = memory_store.search_memories(limit=6)
        history = memory_store.get_messages(session_id, limit=14)

        # PHASE 2: UNDERSTAND
        await _emit({"type": "phase", "phase": "understanding", "detail": "Resolving intent and orchestration path..."})
        intent = _parse_intent(clean_text, has_image=bool(image_data_url))

        tool_traces: list[dict[str, Any]] = []
        reply_text = ""

        if intent and "direct" in intent:
            await _emit({"type": "phase", "phase": "responding", "detail": "Synthesizing response..."})
            reply_text = intent["direct"]

        elif intent and "tool" in intent:
            tool_name = intent["tool"]
            args = dict(intent.get("args") or {})
            if tool_name == "analyze_image" and image_data_url:
                args["image_data_url"] = image_data_url

            if tool_registry.requires_approval(tool_name):
                pending = tool_registry.create_approval(session_id, tool_name, args, display_user)
                await _emit({
                    "type": "approval_required",
                    "approval_id": pending.approval_id,
                    "tool_name": pending.tool_name,
                    "arguments": pending.arguments,
                    "reason": pending.reason,
                })
                reply_text = (
                    f"Confirmation required before executing `{pending.tool_name}` with `{json.dumps(pending.arguments)}`. "
                    "Please click **Approve** or **Deny** in the HUD."
                )
                msg = memory_store.add_message(session_id, "assistant", reply_text, tool_traces=[], phase_summary={"pending_approval_id": pending.approval_id})
                await _emit({"type": "assistant_message", "message": msg, "approval_id": pending.approval_id})
                await _emit({"type": "phase", "phase": "idle", "detail": "Awaiting operator confirmation."})
                return {"status": "requires_approval", "approval_id": pending.approval_id, "message": msg}

            # PHASE 3: EXECUTE
            await _emit({"type": "phase", "phase": "executing", "detail": f"Running {tool_name}..."})
            await _emit({"type": "tool_start", "tool_name": tool_name, "arguments": args})
            res = await tool_registry.execute(tool_name, args)
            trace = {"tool_name": tool_name, "arguments": args, **res.model_dump()}
            tool_traces.append(trace)
            await _emit({"type": "tool_result", **trace})

            await _emit({"type": "phase", "phase": "responding", "detail": "Composing briefing..."})
            reply_text = _format_tool_reply(tool_name, res)

        else:
            # Route to configured LLM (Gemini Interactions API, OpenAI/Ollama, or Local Nucleus)
            active = config_manager.resolve_active_provider()
            if active == "gemini":
                res_obj = await self._run_gemini(session_id, clean_text, recent_memories, history, _emit)
            elif active in {"openai", "ollama"}:
                res_obj = await self._run_openai_compat(active, session_id, clean_text, recent_memories, history, _emit)
            else:
                res_obj = self._run_local_fallback(clean_text, recent_memories)

            if res_obj.get("status") == "requires_approval":
                return res_obj

            reply_text = res_obj["reply"]
            tool_traces = res_obj.get("tool_traces", [])

        await _emit({"type": "phase", "phase": "responding", "detail": "Delivering output..."})
        msg = memory_store.add_message(
            session_id,
            "assistant",
            reply_text,
            tool_traces=tool_traces,
            phase_summary={"provider": config_manager.resolve_active_provider(), "tools_used": len(tool_traces)},
        )
        await _emit({"type": "assistant_message", "message": msg})
        await _emit({"type": "phase", "phase": "idle", "detail": "Standing by."})
        return {"status": "completed", "message": msg}

    async def resolve_approval(
        self,
        approval_id: str,
        approved: bool,
        emit: EventCallback | None = None,
    ) -> dict[str, Any]:
        async def _emit(payload: dict[str, Any]) -> None:
            if emit:
                await emit(payload)

        pending: PendingApproval | None = tool_registry.pending_approvals.pop(approval_id, None)
        if not pending:
            return {"status": "not_found", "reply": "Approval request expired or already resolved."}

        if not approved:
            memory_store.log_action(pending.tool_name, pending.arguments, "denied", 0, "Denied by operator")
            msg = memory_store.add_message(
                pending.session_id,
                "assistant",
                f"Execution of `{pending.tool_name}` was denied by operator.",
            )
            await _emit({"type": "assistant_message", "message": msg})
            await _emit({"type": "phase", "phase": "idle", "detail": "Action cancelled."})
            return {"status": "denied", "message": msg}

        await _emit({"type": "phase", "phase": "executing", "detail": f"Authorized: executing {pending.tool_name}..."})
        await _emit({"type": "tool_start", "tool_name": pending.tool_name, "arguments": pending.arguments})
        res = await tool_registry.execute(pending.tool_name, pending.arguments)
        trace = {"tool_name": pending.tool_name, "arguments": pending.arguments, **res.model_dump()}
        await _emit({"type": "tool_result", **trace})

        reply_text = _format_tool_reply(pending.tool_name, res)
        msg = memory_store.add_message(pending.session_id, "assistant", reply_text, tool_traces=[trace])
        await _emit({"type": "assistant_message", "message": msg})
        await _emit({"type": "phase", "phase": "idle", "detail": "Standing by."})
        return {"status": "executed", "message": msg}

    async def _run_gemini(
        self,
        session_id: str,
        user_text: str,
        memories: list[dict[str, Any]],
        history: list[dict[str, Any]],
        _emit: EventCallback,
    ) -> dict[str, Any]:
        cfg = config_manager.get()
        mem_block = "\n".join(f"- [{m['category']}] {m['content']}" for m in memories) or "None stored yet."
        hist_block = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-8:-1])
        system_inst = f"{ORVION_SYSTEM_PROMPT}\n\nStored Operator Memory:\n{mem_block}\n\nRecent Context:\n{hist_block}"
        tool_traces: list[dict[str, Any]] = []

        try:
            from google import genai

            client = genai.Client(api_key=cfg.gemini_api_key)
            model_name = cfg.gemini_model or "gemini-4-hydrogen"

            if hasattr(client, "interactions"):
                gemini_tools = tool_registry.gemini_schemas()
                interaction = await asyncio.to_thread(
                    client.interactions.create,
                    model=model_name,
                    input=user_text,
                    system_instruction=system_inst,
                    tools=gemini_tools,
                )

                # Up to 3 tool-calling hops
                for _ in range(3):
                    steps = getattr(interaction, "steps", None) or []
                    calls = [s for s in steps if getattr(s, "type", None) == "function_call"]
                    if not calls:
                        break
                    result_inputs = []
                    for call in calls:
                        fname = call.name
                        fargs = dict(call.arguments or {})
                        if tool_registry.requires_approval(fname):
                            pending = tool_registry.create_approval(session_id, fname, fargs, user_text)
                            await _emit({
                                "type": "approval_required",
                                "approval_id": pending.approval_id,
                                "tool_name": pending.tool_name,
                                "arguments": pending.arguments,
                                "reason": pending.reason,
                            })
                            msg = memory_store.add_message(
                                session_id,
                                "assistant",
                                f"Confirmation required to run `{pending.tool_name}` with `{json.dumps(pending.arguments)}`.",
                            )
                            await _emit({"type": "assistant_message", "message": msg, "approval_id": pending.approval_id})
                            await _emit({"type": "phase", "phase": "idle", "detail": "Awaiting confirmation."})
                            return {"status": "requires_approval", "approval_id": pending.approval_id, "message": msg}

                        await _emit({"type": "phase", "phase": "executing", "detail": f"Executing {fname}..."})
                        await _emit({"type": "tool_start", "tool_name": fname, "arguments": fargs})
                        res = await tool_registry.execute(fname, fargs)
                        trace = {"tool_name": fname, "arguments": fargs, **res.model_dump()}
                        tool_traces.append(trace)
                        await _emit({"type": "tool_result", **trace})
                        result_inputs.append({
                            "type": "function_result",
                            "call_id": call.id,
                            "name": fname,
                            "result": res.model_dump(),
                        })

                    interaction = await asyncio.to_thread(
                        client.interactions.create,
                        model=model_name,
                        input=result_inputs,
                        previous_interaction_id=interaction.id,
                        system_instruction=system_inst,
                        tools=gemini_tools,
                    )

                reply = getattr(interaction, "output_text", None) or "Task completed."
                return {"status": "completed", "reply": reply, "tool_traces": tool_traces}

            # Fallback for older google-genai builds without client.interactions
            resp = await asyncio.to_thread(
                client.models.generate_content,
                model=model_name,
                contents=f"{system_inst}\n\nUSER: {user_text}",
            )
            return {"status": "completed", "reply": getattr(resp, "text", "") or "Completed.", "tool_traces": tool_traces}

        except Exception as exc:
            fallback = self._run_local_fallback(user_text, memories)
            fallback["reply"] = f"*(Gemini API unavailable: {exc})*\n\n{fallback['reply']}"
            return fallback

    async def _run_openai_compat(
        self,
        provider: str,
        session_id: str,
        user_text: str,
        memories: list[dict[str, Any]],
        history: list[dict[str, Any]],
        _emit: EventCallback,
    ) -> dict[str, Any]:
        cfg = config_manager.get()
        base_url = cfg.openai_base_url if provider == "openai" else cfg.ollama_base_url
        model = cfg.openai_model if provider == "openai" else cfg.ollama_model
        headers = {"Content-Type": "application/json"}
        if provider == "openai" and cfg.openai_api_key:
            headers["Authorization"] = f"Bearer {cfg.openai_api_key}"

        mem_block = "\n".join(f"- [{m['category']}] {m['content']}" for m in memories) or "None."
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": f"{ORVION_SYSTEM_PROMPT}\n\nStored Memory:\n{mem_block}"}
        ]
        for h in history[-8:-1]:
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": user_text})

        tool_traces: list[dict[str, Any]] = []
        tools = tool_registry.openai_schemas()

        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                for _ in range(3):
                    payload = {"model": model, "messages": messages, "tools": tools}
                    r = await client.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload)
                    r.raise_for_status()
                    choice = r.json()["choices"][0]["message"]
                    tool_calls = choice.get("tool_calls") or []
                    if not tool_calls:
                        return {"status": "completed", "reply": choice.get("content") or "Done.", "tool_traces": tool_traces}

                    messages.append(choice)
                    for tc in tool_calls:
                        fname = tc["function"]["name"]
                        try:
                            fargs = json.loads(tc["function"].get("arguments") or "{}")
                        except Exception:
                            fargs = {}

                        if tool_registry.requires_approval(fname):
                            pending = tool_registry.create_approval(session_id, fname, fargs, user_text)
                            await _emit({
                                "type": "approval_required",
                                "approval_id": pending.approval_id,
                                "tool_name": pending.tool_name,
                                "arguments": pending.arguments,
                                "reason": pending.reason,
                            })
                            msg = memory_store.add_message(
                                session_id,
                                "assistant",
                                f"Confirmation required to execute `{pending.tool_name}`.",
                            )
                            await _emit({"type": "assistant_message", "message": msg, "approval_id": pending.approval_id})
                            await _emit({"type": "phase", "phase": "idle", "detail": "Awaiting confirmation."})
                            return {"status": "requires_approval", "approval_id": pending.approval_id, "message": msg}

                        await _emit({"type": "phase", "phase": "executing", "detail": f"Executing {fname}..."})
                        await _emit({"type": "tool_start", "tool_name": fname, "arguments": fargs})
                        res = await tool_registry.execute(fname, fargs)
                        trace = {"tool_name": fname, "arguments": fargs, **res.model_dump()}
                        tool_traces.append(trace)
                        await _emit({"type": "tool_result", **trace})
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": json.dumps(res.model_dump()),
                        })

            return {"status": "completed", "reply": "Tool execution finished.", "tool_traces": tool_traces}
        except Exception as exc:
            fallback = self._run_local_fallback(user_text, memories)
            fallback["reply"] = f"*({provider.title()} backend unreachable: {exc})*\n\n{fallback['reply']}"
            return fallback

    def _run_local_fallback(self, user_text: str, memories: list[dict[str, Any]]) -> dict[str, Any]:
        reply = (
            f"Received: *\"{user_text}\"*. "
            "I am currently operating on the **Local Deterministic Nucleus** (no cloud API key configured). "
            "All 15 local/web tools remain operational via natural commands or slash triggers:\n\n"
            "- Try `/system`, `/search <topic>`, `/ppt <topic>`, `/code <spec>`, `/screen`, or `/remember <fact>`.\n"
            "- To unlock open-ended neural reasoning, add a **Gemini** or **OpenAI** key (or connect **Ollama**) in **Settings**."
        )
        return {"status": "completed", "reply": reply, "tool_traces": []}


orvion_brain = OrvionBrain()
