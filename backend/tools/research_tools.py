"""Live web search, webpage reader, and YouTube transcript summarization tools."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup
from youtube_transcript_api import YouTubeTranscriptApi

from backend.tools.base import OrvionTool, ToolResult

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}


def _extract_ddg_url(raw_href: str) -> str:
    if "uddg=" in raw_href:
        parsed = urlparse(raw_href)
        qs = parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(qs["uddg"][0])
    if raw_href.startswith("//"):
        return f"https:{raw_href}"
    return raw_href


def _extract_youtube_id(url_or_id: str) -> str | None:
    text = url_or_id.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text):
        return text
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", text)
    return match.group(1) if match else None


class WebSearchTool(OrvionTool):
    name = "web_search"
    display_name = "Web Search"
    category = "research"
    description = "Search the live web using DuckDuckGo and return top results with titles, URLs, and snippets."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query string."},
            "max_results": {"type": "integer", "description": "Maximum results to return (default 5)."},
        },
        "required": ["query"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        query = str(kwargs.get("query", "")).strip()
        max_results = min(max(int(kwargs.get("max_results", 5) or 5), 1), 10)
        if not query:
            return ToolResult(success=False, summary="Search query cannot be empty.", data={})

        try:
            async with httpx.AsyncClient(timeout=12.0, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
                resp = await client.post("https://html.duckduckgo.com/html/", data={"q": query})
                resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            for item in soup.select(".result"):
                a_tag = item.select_one("a.result__a")
                snip_tag = item.select_one(".result__snippet")
                if not a_tag:
                    continue
                title = a_tag.get_text(" ", strip=True)
                url = _extract_ddg_url(a_tag.get("href", ""))
                snippet = snip_tag.get_text(" ", strip=True) if snip_tag else ""
                if title and url:
                    results.append({"title": title, "url": url, "snippet": snippet})
                if len(results) >= max_results:
                    break

            return ToolResult(
                success=True,
                summary=f"Retrieved {len(results)} live web results for '{query}'.",
                data={"query": query, "results": results},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Web search failed: {exc}",
                data={"query": query, "error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )


class WebFetchTool(OrvionTool):
    name = "fetch_webpage"
    display_name = "Webpage Reader"
    category = "research"
    description = "Fetch a webpage URL and extract clean readable text content."
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "HTTP or HTTPS URL to fetch."}
        },
        "required": ["url"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        url = str(kwargs.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        try:
            async with httpx.AsyncClient(timeout=12.0, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
                resp = await client.get(url)
                resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg"]):
                tag.decompose()
            title = soup.title.get_text(strip=True) if soup.title else url
            text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
            excerpt = text[:4000]
            return ToolResult(
                success=True,
                summary=f"Extracted {len(excerpt)} characters from '{title}'.",
                data={"url": url, "title": title, "content": excerpt},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Failed to fetch '{url}': {exc}",
                data={"url": url, "error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )


class YouTubeSummaryTool(OrvionTool):
    name = "youtube_transcript"
    display_name = "YouTube Briefing"
    category = "research"
    description = "Fetch a YouTube video's transcript and extract key spoken highlights."
    parameters = {
        "type": "object",
        "properties": {
            "url_or_id": {"type": "string", "description": "YouTube video URL or 11-character video ID."}
        },
        "required": ["url_or_id"],
    }
    requires_confirmation = False

    async def run(self, **kwargs: Any) -> ToolResult:
        t0 = time.perf_counter()
        raw = str(kwargs.get("url_or_id", "")).strip()
        video_id = _extract_youtube_id(raw)
        if not video_id:
            return ToolResult(
                success=False,
                summary="Could not extract a valid 11-character YouTube video ID.",
                data={"input": raw},
            )

        def _fetch_transcript() -> list[dict[str, Any]]:
            # Support both youtube-transcript-api >= 1.0 (instance .fetch) and 0.6.x (class .get_transcript)
            if hasattr(YouTubeTranscriptApi, "get_transcript"):
                return YouTubeTranscriptApi.get_transcript(video_id)
            api = YouTubeTranscriptApi()
            fetched = api.fetch(video_id)
            return [{"text": getattr(s, "text", str(s))} for s in fetched]

        try:
            segments = await asyncio.to_thread(_fetch_transcript)
            full_text = " ".join(seg.get("text", "") for seg in segments).strip()
            words = full_text.split()
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", full_text) if len(s.strip()) > 20]
            highlights = sentences[:6] if sentences else [full_text[:600]]
            return ToolResult(
                success=True,
                summary=f"Fetched transcript for {video_id} ({len(words)} words).",
                data={
                    "video_id": video_id,
                    "word_count": len(words),
                    "highlights": highlights,
                    "transcript_excerpt": full_text[:3500],
                },
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                summary=f"Transcript unavailable for video '{video_id}': {exc}",
                data={"video_id": video_id, "error": str(exc)},
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
