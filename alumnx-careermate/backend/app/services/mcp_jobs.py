import json
import logging
import os
import re
import urllib.error
import urllib.request
from uuid import uuid4
from urllib.parse import urlparse

from fastapi import HTTPException


ALLOWED_JOB_TOOLS = {"search_jobs_by_keyword", "search_jobs_by_resume"}


def _send_request(url: str, payload: dict, session_id: str | None = None):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode("utf-8")
            returned_session = response.headers.get("Mcp-Session-Id")
    except urllib.error.HTTPError as exc:
        exc.close()
        logger.warning("Alumnx Jobs MCP returned HTTP %s", exc.code)
        raise HTTPException(
            status_code=502,
            detail=f"Alumnx Jobs MCP returned HTTP {exc.code}",
        ) from exc
    except Exception as exc:
        logger.warning("Alumnx Jobs MCP request failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Alumnx Jobs MCP request failed") from exc

    events = []
    for line in raw.splitlines():
        if line.startswith("data:"):
            line = line[5:].strip()
        if line:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    try:
        data = events[-1] if events else (json.loads(raw) if raw else {})
    except json.JSONDecodeError as exc:
        logger.warning("Alumnx Jobs MCP returned invalid JSON")
        raise HTTPException(
            status_code=502,
            detail="Alumnx Jobs MCP returned an invalid response",
        ) from exc
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=502,
            detail="Alumnx Jobs MCP returned an invalid response",
        )
    return data, returned_session


def call_jobs_tool(tool_name: str, arguments: dict):
    if tool_name not in ALLOWED_JOB_TOOLS:
        raise HTTPException(status_code=400, detail="Unsupported Alumnx Jobs operation")
    mcp_url = os.getenv("ALUMNX_MCP_URL")
    if not mcp_url:
        raise HTTPException(
            status_code=503,
            detail="Alumnx Jobs MCP is not configured. Set ALUMNX_MCP_URL locally.",
        )

    initialized, session_id = _send_request(mcp_url, {
        "jsonrpc": "2.0",
        "id": str(uuid4()),
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "Alumnx AI CareerMate", "version": "1.0"},
        },
    })
    if "error" in initialized:
        logger.warning("Alumnx Jobs MCP initialization failed")
        raise HTTPException(status_code=502, detail="Alumnx Jobs MCP initialization failed")

    _send_request(mcp_url, {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
        "params": {},
    }, session_id)
    result, _ = _send_request(mcp_url, {
        "jsonrpc": "2.0",
        "id": str(uuid4()),
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }, session_id)
    if "error" in result:
        logger.warning("Alumnx Jobs MCP tool call failed for %s", tool_name)
        raise HTTPException(status_code=502, detail="Alumnx Jobs MCP search failed")
    tool_result = result.get("result", result)
    if isinstance(tool_result, dict) and tool_result.get("isError"):
        logger.warning("Alumnx Jobs MCP reported a tool error for %s", tool_name)
        raise HTTPException(status_code=502, detail="Alumnx Jobs MCP search failed")
    return tool_result


def normalize_jobs(result) -> list[dict]:
    if isinstance(result, dict) and "content" in result:
        text_parts = []
        content = result["content"] if isinstance(result["content"], list) else [result["content"]]
        for item in content:
            if isinstance(item, dict) and "text" in item:
                text_parts.append(item["text"])
            elif isinstance(item, str):
                text_parts.append(item)
        if text_parts:
            text = "\n".join(text_parts)
            if "No active jobs found" in text:
                return []
            jobs = []
            for block in re.split(r"\n(?=\d+\.\s)", text):
                title = re.search(r"\d+\.\s+\*\*(.+?)\*\*", block)
                if not title:
                    continue
                url = re.search(r"https?://[^\s]+", block)
                details = re.search(
                    r"Mode:\s*(.+?)\s*\|\s*Location:\s*(.+?)\s*\|\s*Experience:\s*(.+)",
                    block,
                )
                description = ""
                if details:
                    mode, location, experience = details.groups()
                    description = (
                        f"Mode: {mode.strip()} | Location: {location.strip()} "
                        f"| Experience: {experience.strip()}"
                    )
                jobs.append({
                    "title": title.group(1).strip(),
                    "company": "Company not provided",
                    "description": description,
                    "url": url.group(0).rstrip(".") if url else "",
                })
            if jobs:
                return jobs

    if isinstance(result, dict):
        result = result.get("structuredContent", result)
    if isinstance(result, dict):
        for key in ("jobs", "items", "results", "data"):
            if isinstance(result.get(key), list):
                result = result[key]
                break
    if not isinstance(result, list):
        return []

    jobs = []
    for item in result:
        if not isinstance(item, dict):
            continue
        title = item.get("title") or item.get("job_title") or item.get("name")
        company = item.get("company") or item.get("company_name") or item.get("organization")
        description = item.get("description") or item.get("summary") or item.get("job_description")
        url = item.get("url") or item.get("job_url") or item.get("apply_url") or item.get("link")
        if isinstance(title, str) or isinstance(company, str):
            safe_url = ""
            if isinstance(url, str):
                parsed_url = urlparse(url)
                if parsed_url.scheme in {"http", "https"} and parsed_url.netloc:
                    safe_url = url
            jobs.append({
                "title": title if isinstance(title, str) and title else "Job title unavailable",
                "company": company if isinstance(company, str) and company else "Company not provided",
                "description": description if isinstance(description, str) else "",
                "url": safe_url,
            })
    return jobs
logger = logging.getLogger(__name__)

