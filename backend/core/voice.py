"""Voice synthesis engine for ORVION using Edge TTS."""

from __future__ import annotations

import re
import edge_tts


def _clean_for_speech(text: str) -> str:
    """Strip markdown syntax and code fences so TTS sounds natural."""
    cleaned = re.sub(r"```[\s\S]*?```", " Code block generated. ", text)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[#*_~>|]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1200] if len(cleaned) > 1200 else cleaned


async def synthesize_speech(text: str, voice: str = "en-GB-RyanNeural") -> bytes:
    """Synthesize text to MP3 bytes via edge-tts."""
    spoken = _clean_for_speech(text)
    if not spoken:
        return b""
    communicate = edge_tts.Communicate(spoken, voice=voice, rate="+6%")
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)
