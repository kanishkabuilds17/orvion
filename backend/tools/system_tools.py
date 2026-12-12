"""System telemetry, URL/app launching, clipboard, and confirmation-gated shell tools."""

from __future__ import annotations

import asyncio
import os
import platform
import time
import webbrowser
from typing import Any

import psutil
import pyperclip

from backend.core.config import BASE_DIR
from backend.tools.base import OrvionTool, ToolResult

ALLOWED_APPS: dict[str, str] = {
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "code": "code",
    "vscode": "code",
    "chrome": "chrome",
    "edge": "msedge",
    "msedge": "msedge",
}

KNOWN_SITES: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "chatgpt": "https://chatgpt.com",
    "wikipedia": "https://www.wikipedia.org",
}


class SystemTelemetryTool(OrvionTool):
    name = "get_system_telemetry"
    display_name = "System Telemetry"
    category = "system"
    description = "Collect live CPU, RAM, disk, battery, network, and OS diagnostics for the host workstation."
    parameters = {
        "type": "object",
        "properties": {},
        "required": [],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        cpu_pct = await asyncio.to_thread(psutil.cpu_percent, 0.15)
        mem = psutil.virtual_memory()
        disk_root = "C:\\" if platform.system() == "Windows" else "/"
        disk = psutil.disk_usage(disk_root)
        battery = psutil.sensors_battery()
        boot_ts = psutil.boot_time()
        uptime_sec = max(0, int(time.time() - boot_ts))
        hours, rem = divmod(uptime_sec, 3600)
        minutes, _ = divmod(rem, 60)

        data = {
            "cpu_percent": round(cpu_pct, 1),
            "cpu_cores": psutil.cpu_count(logical=True) or 0,
            "ram_percent": round(mem.percent, 1),
            "ram_used_gb": round(mem.used / (1024**3), 2),
            "ram_total_gb": round(mem.total / (1024**3), 2),
            "disk_percent": round(disk.percent, 1),
            "disk_free_gb": round(disk.free / (1024**3), 1),
            "disk_total_gb": round(disk.total / (1024**3), 1),
            "battery_percent": round(battery.percent, 0) if battery else None,
            "power_plugged": bool(battery.power_plugged) if battery else None,
            "os": f"{platform.system()} {platform.release()}",
            "hostname": platform.node(),
            "uptime": f"{hours}h {minutes}m",
        }
        summary = (
            f"CPU {data['cpu_percent']}% ({data['cpu_cores']} threads) | "
            f"RAM {data['ram_percent']}% ({data['ram_used_gb']}/{data['ram_total_gb']} GB) | "
            f"Disk {data['disk_percent']}% ({data['disk_free_gb']} GB free)"
        )
        return ToolResult(
            success=True,
            summary=summary,
            data=data,
            duration_ms=int((time.perf_counter() - t0) * 1000),
        )


class OpenTargetTool(OrvionTool):
    name = "open_application_or_url"
    display_name = "Open App / URL"
    category = "system"
    description = "Open an HTTPS URL in the browser or launch a whitelisted local Windows application (notepad, calc, explorer, code, chrome, msedge)."
    parameters = {
        "type": "object",
        "properties": {
            "target": {
                "type": "string",
                "description": "URL (e.g. https://github.com), site name (youtube, github, google), or app name (notepad, calc, explorer, code).",
            }
        },
        "required": ["target"],
    }
    requires_confirmation = True

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        raw = str(kwargs.get("target", "")).strip()
        if not raw:
            return ToolResult(success=False, summary="No target specified.", data={})

        lower = raw.lower()
        if lower in KNOWN_SITES:
            url = KNOWN_SITES[lower]
            await asyncio.to_thread(webbrowser.open, url)
            return ToolResult(
                success=True,
                summary=f"Opened {url} in default browser.",
                data={"target": url, "kind": "url"},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )

        if lower.startswith("http://") or lower.startswith("https://") or ("." in lower and " " not in lower):
            url = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
            await asyncio.to_thread(webbrowser.open, url)
            return ToolResult(
                success=True,
                summary=f"Opened {url} in default browser.",
                data={"target": url, "kind": "url"},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )

        app_cmd = ALLOWED_APPS.get(lower)
        if not app_cmd:
            return ToolResult(
                success=False,
                summary=f"Target '{raw}' is not in the safe application whitelist ({', '.join(sorted(ALLOWED_APPS))}).",
                data={"target": raw, "allowed_apps": sorted(ALLOWED_APPS)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )

        try:
            if platform.system() == "Windows":
                os.startfile(app_cmd)  # noqa: S606
            else:
                await asyncio.create_subprocess_exec(app_cmd)
            return ToolResult(
                success=True,
                summary=f"Launched application '{app_cmd}'.",
                data={"target": app_cmd, "kind": "application"},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Failed to launch '{app_cmd}': {exc}",
                data={"error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )


class ClipboardTool(OrvionTool):
    name = "clipboard_action"
    display_name = "Clipboard Bridge"
    category = "system"
    description = "Read the current Windows clipboard text or copy new text to the clipboard."
    parameters = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["read", "write"],
                "description": "Whether to read from or write to the clipboard.",
            },
            "text": {
                "type": "string",
                "description": "Text to copy when action is 'write'.",
            },
        },
        "required": ["action"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        action = str(kwargs.get("action", "read")).lower()
        try:
            if action == "write":
                text = str(kwargs.get("text", ""))
                await asyncio.to_thread(pyperclip.copy, text)
                return ToolResult(
                    success=True,
                    summary=f"Copied {len(text)} characters to clipboard.",
                    data={"action": "write", "length": len(text)},
                    duration_ms=int((time.perf_counter() - t0) * 1000),
                )
            clip_text = await asyncio.to_thread(pyperclip.paste)
            preview = clip_text[:1500]
            return ToolResult(
                success=True,
                summary=f"Read {len(clip_text)} characters from clipboard." if clip_text else "Clipboard is currently empty.",
                data={"action": "read", "content": preview, "length": len(clip_text)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Clipboard unavailable: {exc}",
                data={"error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )


class SafeShellTool(OrvionTool):
    name = "run_system_command"
    display_name = "Command Runner"
    category = "system"
    description = "Execute a diagnostic or workspace shell command (requires operator approval when confirmation gate is active)."
    parameters = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Shell command to execute inside the ORVION workspace.",
            }
        },
        "required": ["command"],
    }
    requires_confirmation = True

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        command = str(kwargs.get("command", "")).strip()
        if not command:
            return ToolResult(success=False, summary="No command provided.", data={})

        blocked_tokens = ["format ", "del /s", "rm -rf /", "shutdown", "restart-computer"]
        if any(tok in command.lower() for tok in blocked_tokens):
            return ToolResult(
                success=False,
                summary="Command blocked by ORVION safety policy.",
                data={"command": command},
            )

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                cwd=str(BASE_DIR),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15.0)
            out_text = stdout.decode("utf-8", errors="replace").strip()
            err_text = stderr.decode("utf-8", errors="replace").strip()
            return ToolResult(
                success=proc.returncode == 0,
                summary=f"Command exited with code {proc.returncode}.",
                data={
                    "command": command,
                    "returncode": proc.returncode,
                    "stdout": out_text[:3000],
                    "stderr": err_text[:1500],
                },
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                summary="Command timed out after 15 seconds.",
                data={"command": command},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Command failed: {exc}",
                data={"error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
