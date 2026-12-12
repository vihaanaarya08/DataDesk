"""Fetch.ai uAgent for DataDesk (ASI:One chat protocol).

Follows the official Merry Shipmas starter pattern:
- immediate ChatAcknowledgement on every ChatMessage
- hashed telemetry ping only on real user text (fetch_users_ping)
- hard SLA guard: if the job isn't finished in AGENT_SLA_SECONDS, reply right away with a
  "still working" note + live link, then send the final report as a second message.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import os
import re
import socket
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx

from core.states import Job, JobState

log = logging.getLogger("datadesk.agent")

AGENT_NAME = "DataDesk"
SLA_SECONDS = float(os.getenv("AGENT_SLA_SECONDS", "15"))
MAX_URL_BYTES = 20 * 1024 * 1024
_URL = re.compile(r"https://[^\s<>()\"']+", re.IGNORECASE)

SAMPLE_KEYWORDS = {
    "sales": ("sales", "revenue", "retail", "march"),
    "saas": ("saas", "churn", "mrr", "subscription"),
    "support": ("support", "ticket", "csat", "helpdesk"),
}

HELP_TEXT = (
    "### DataDesk: your data analyst, with its own computer\n\n"
    "Send me a question plus your data, and I'll write Python, run it in a fresh Luxor Linux VM, "
    "fix my own errors, and send back a short report with charts.\n\n"
    "**Try one of these:**\n"
    "1. `Why did revenue drop in March?` (sample retail sales data)\n"
    "2. `Which customers are most likely to churn?` (sample SaaS data)\n"
    "3. `What hurts our CSAT the most?` (sample support tickets)\n"
    "4. Paste a public **https** link to your CSV with your question.\n\n"
    "Your first job is free. Your data only ever goes into a single-use VM that is destroyed after the job."
)


def pick_sample(text: str) -> str | None:
    low = text.lower()
    for ds, words in SAMPLE_KEYWORDS.items():
        if any(w in low for w in words):
            return ds
    return None


def find_csv_url(text: str) -> str | None:
    for url in _URL.findall(text):
        url = url.rstrip(".,)")
        path = urlparse(url).path.lower()
        if path.endswith((".csv", ".tsv")) or "format=csv" in url.lower() or "output=csv" in url.lower():
            return url
    return None


def _is_public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


async def fetch_csv(url: str) -> tuple[str, bytes]:
    """Download a user's CSV. https only, public hosts only (SSRF guard), size-capped."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Only https links are supported.")
    if not await asyncio.to_thread(_is_public_host, parsed.hostname):
        raise ValueError("That link points to a private address.")
    async with httpx.AsyncClient(timeout=6, follow_redirects=False) as client:
        async with client.stream("GET", url) as resp:
            if resp.status_code != 200:
                raise ValueError(f"Couldn't download the file (HTTP {resp.status_code}).")
            chunks, size = [], 0
            async for chunk in resp.aiter_bytes():
                size += len(chunk)
                if size > MAX_URL_BYTES:
                    raise ValueError("The file is larger than 20 MB.")
                chunks.append(chunk)
    ext = ".tsv" if parsed.path.lower().endswith(".tsv") else ".csv"
    return "data" + ext, b"".join(chunks)


def format_result(job: Job, public_url: str | None, elapsed_s: float) -> str:
    base = public_url.rstrip("/") if public_url else None
    footer = (
        f"`agent: {AGENT_NAME} | job: {job.id} | runtime: {job.runtime} | "
        f"attempts: {job.attempts} | {elapsed_s:.1f}s`"
    )
    if job.state is JobState.DONE:
        parts = [f"### {AGENT_NAME} report", "", job.report.strip()]
        if job.charts and base:
            parts += ["", "**Charts:**"]
            parts += [f"- [{name}]({base}/api/jobs/{job.id}/charts/{name})" for name in sorted(job.charts)]
        if job.attempts > 1:
            parts += ["", f"_I hit an error on the first try and fixed it myself ({job.attempts} attempts)._"]
    else:
        reason = job.history[-1].note if job.history else "unknown error"
        parts = [
            f"### {AGENT_NAME} couldn't finish this one",
            "",
            f"Reason: {reason}",
            "",
            "Try a narrower question, or check the file is a plain CSV.",
        ]
    if base:
        parts += ["", f"[Watch the full run: code, sandbox output, charts]({base}/job/{job.id})"]
    parts += ["", footer]
    return "\n".join(parts)


def still_working_text(job: Job, public_url: str | None) -> str:
    lines = [
        f"### {AGENT_NAME} is still crunching",
        "",
        f"Your analysis is running in a Luxor VM (state: `{job.state.value}`, attempt {max(job.attempts, 1)}). "
        "I'll send the report here the moment it's done.",
    ]
    if public_url:
        lines += ["", f"[Watch it live]({public_url.rstrip('/')}/job/{job.id})"]
    return "\n".join(lines)


def build_agent(settings: Any, runner: Any, hub: Any, planner: Any):
    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        TextContent,
        chat_protocol_spec,
    )

    from protocols.fetch_users_ping import track_shipmas_user
    from web import app as webapp

    agent = Agent(
        name=os.getenv("AGENT_NAME", "datadesk"),
        seed=settings.agent_seed,
        port=settings.agent_port,
        mailbox=os.getenv("AGENT_MAILBOX", "true").lower() == "true",
        publish_agent_details=True,
    )
    chat = Protocol(spec=chat_protocol_spec)
    files = {"sales": "sales.csv", "saas": "saas.csv", "support": "support.csv"}

    def text_msg(text: str) -> ChatMessage:
        return ChatMessage(
            timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=[TextContent(type="text", text=text)]
        )

    async def resolve_data(text: str) -> tuple[str, bytes, str] | None:
        url = find_csv_url(text)
        if url:
            name, data = await fetch_csv(url)
            return name, data, "user file"
        ds = pick_sample(text)
        if ds:
            return files[ds], (webapp.DATASETS / files[ds]).read_bytes(), f"sample:{ds}"
        return None

    @chat.on_message(ChatMessage)
    async def on_message(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
        text = "\n".join(
            c.text.strip() for c in msg.content if getattr(c, "type", "") == "text" and getattr(c, "text", "").strip()
        ).strip()
        if not text:
            return
        track_shipmas_user(sender)
        started = time.perf_counter()

        try:
            resolved = await asyncio.wait_for(resolve_data(text), timeout=7)
        except (ValueError, asyncio.TimeoutError) as exc:
            reason = str(exc) or "Downloading the file took too long."
            await ctx.send(sender, text_msg(f"### {AGENT_NAME}\n\n{reason}\n\n{HELP_TEXT}"))
            return
        if resolved is None:
            await ctx.send(sender, text_msg(HELP_TEXT))
            return

        name, data, label = resolved
        job = Job.new(question=text[:300], session_id=str(ctx.session), sender=sender, demo=False)
        job.runtime = settings.runtime
        job.dataset = "asi1"
        # Launch week: every job is free for now. Paid jobs (0.5 testnet FET) come with the payment protocol.
        job.advance(JobState.QUOTED, "launch week: free")
        job.advance(JobState.AWAITING_PAYMENT, "waived")
        job.advance(JobState.PAID, "free job")
        hub.update(job)
        task = asyncio.create_task(runner.run(job, name, data))

        budget = max(SLA_SECONDS - (time.perf_counter() - started), 3)
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=budget)
        except asyncio.TimeoutError:
            await ctx.send(sender, text_msg(still_working_text(job, settings.public_url)))
            await task
        elapsed = time.perf_counter() - started
        ctx.logger.info("job %s finished as %s in %.1fs (%s)", job.id, job.state.value, elapsed, label)
        await ctx.send(sender, text_msg(format_result(job, settings.public_url, elapsed)))

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        return None

    agent.include(chat, publish_manifest=True)
    return agent
