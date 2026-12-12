"""Fetch.ai uAgent for DataDesk (ASI:One chat + payment protocols).

Follows the official Merry Shipmas starter pattern:
- immediate ChatAcknowledgement on every ChatMessage
- hashed telemetry ping only on real user text (fetch_users_ping)
- hard SLA guard: if the job isn't finished in AGENT_SLA_SECONDS, reply right away with a
  "still working" note + live link, then send the final report as a second message.
Pricing: each user's first job is free; after that a full report costs PRICE_FET testnet FET,
paid with the Fetch.ai payment protocol (RequestPayment -> CommitPayment -> verified on-chain).
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import os
import re
import socket
import time
from collections import OrderedDict, defaultdict, deque
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx

from core.states import Job, JobState

log = logging.getLogger("datadesk.agent")

AGENT_NAME = "DataDesk"
SLA_SECONDS = float(os.getenv("AGENT_SLA_SECONDS", "15"))
SLA_MIN_BUDGET_S = 3.0  # always give the job a few seconds before sending "still crunching"
MAX_URL_BYTES = 20 * 1024 * 1024
SENDER_LIMIT = 6  # jobs per sender per window
SENDER_WINDOW_S = 600
_URL = re.compile(r"https://[^\s<>()\"']+", re.IGNORECASE)

SAMPLE_KEYWORDS = {
    "sales": ("sales", "revenue", "retail", "march"),
    "saas": ("saas", "churn", "mrr", "subscription"),
    "support": ("support", "ticket", "csat", "helpdesk"),
}
SAMPLE_FILES = {"sales": "sales.csv", "saas": "saas.csv", "support": "support.csv"}

PRIVACY_NOTE = (
    "Your file runs in a single-use Luxor VM that is destroyed after the job. A small preview "
    "(column names and first rows) and the analysis output are sent to the ASI:One model to write the code and report."
)

HELP_TEXT = (
    "### DataDesk: your data analyst, with its own computer\n\n"
    "Send me a question plus your data, and I'll write Python, run it in a fresh Luxor Linux VM, "
    "fix my own errors, and send back a short report with charts.\n\n"
    "**Try one of these:**\n"
    "1. `Why did revenue drop in March?` (sample retail sales data)\n"
    "2. `Which customers are most likely to churn?` (sample SaaS data)\n"
    "3. `What hurts our CSAT the most?` (sample support tickets)\n"
    "4. Paste a public **https** link to your CSV with your question.\n\n"
    f"Your first job is free. {PRIVACY_NOTE}"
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
    if not infos:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            return False
    return True


async def fetch_csv(url: str) -> tuple[str, bytes]:
    """Download a user's CSV. https on port 443 only, public hosts only (SSRF guard), no redirects, size-capped."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Only https links are supported.")
    if parsed.port not in (None, 443):
        raise ValueError("Only standard https links (port 443) are supported.")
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


def _clean_markdown(text: str) -> str:
    """LLM output can be steered by a hostile CSV: strip links and images before it reaches the chat."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)


def _links(job: Job, public_url: str | None) -> tuple[str | None, list[tuple[str, str]]]:
    if not public_url:
        return None, []
    base = public_url.rstrip("/")
    charts = [(n, f"{base}/api/jobs/{job.id}/charts/{n}?t={job.share_token}") for n in sorted(job.charts)]
    return f"{base}/job/{job.id}", charts


FREE_NOTE = "free first job"


def _was_free(job: Job) -> bool:
    return any(h.state is JobState.PAID and h.note == FREE_NOTE for h in job.history)


def format_result(job: Job, public_url: str | None, elapsed_s: float) -> str:
    footer = (
        f"`agent: {AGENT_NAME} | job: {job.id} | runtime: {job.runtime} | "
        f"attempts: {job.attempts} | {elapsed_s:.1f}s`"
    )
    page, charts = _links(job, public_url)
    if job.state is JobState.DONE:
        parts = [f"### {AGENT_NAME} report", "", _clean_markdown(job.report.strip())]
        if charts:
            parts += ["", "**Charts:**"] + [f"- [{name}]({url})" for name, url in charts]
        if job.attempts > 1:
            parts += ["", f"_I hit an error on the first try and fixed it myself ({job.attempts} attempts)._"]
    else:
        failed = [h.note for h in job.history if h.state is JobState.FAILED]
        reason = failed[-1] if failed else (job.history[-1].note if job.history else "unknown error")
        parts = [
            f"### {AGENT_NAME} couldn't finish this one",
            "",
            f"Reason: {reason}",
            "",
            "Try a narrower question, or check the file is a plain CSV.",
        ]
        if job.paid and job.state is JobState.REFUNDED:
            parts += ["", f"Your payment has been sent back to your wallet ({job.history[-1].note})."]
        elif job.paid and not _was_free(job):
            parts += ["", "The automatic refund didn't go through. Your payment will be returned manually; "
                          f"quote job `{job.id}` if you need to follow up."]
    if page and job.demo:
        parts += ["", f"[Watch the full run: code, sandbox output, charts]({page})"]
    parts += ["", footer]
    return "\n".join(parts)


def still_working_text(job: Job, public_url: str | None) -> str:
    lines = [
        f"### {AGENT_NAME} is still crunching",
        "",
        f"Your analysis is running in a Luxor VM (state: `{job.state.value}`, attempt {max(job.attempts, 1)}). "
        "I'll send the report here the moment it's done.",
    ]
    return "\n".join(lines)


def quote_text(price: str) -> str:
    return (
        f"### {AGENT_NAME}: full report for {price} FET\n\n"
        "You've used your free job. I'll run this analysis in a fresh Luxor VM, fixing my own errors, and send "
        f"the report with charts. Approve the **{price} FET** (Dorado testnet) payment request to start. "
        "If the job fails, I send the FET back to your wallet."
    )


class SenderLimiter:
    def __init__(self, limit: int = SENDER_LIMIT, window_s: float = SENDER_WINDOW_S) -> None:
        self.limit, self.window = limit, window_s
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, sender: str) -> bool:
        now = time.monotonic()
        if len(self._hits) > 5000:
            for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                self._hits.pop(k, None)
        q = self._hits[sender]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


class SeenIds:
    """Drop redelivered ASI:One messages so one request never starts two sandboxes."""

    def __init__(self, size: int = 2000) -> None:
        self._ids: OrderedDict[str, None] = OrderedDict()
        self._size = size

    def first_time(self, msg_id: str) -> bool:
        if msg_id in self._ids:
            return False
        self._ids[msg_id] = None
        if len(self._ids) > self._size:
            self._ids.popitem(last=False)
        return True


def build_agent(settings: Any, runner: Any, hub: Any, planner: Any, tasks: set | None = None):
    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        TextContent,
        chat_protocol_spec,
    )
    from uagents_core.contrib.protocols.payment import (
        CancelPayment,
        CommitPayment,
        CompletePayment,
        Funds,
        RejectPayment,
        RequestPayment,
        payment_protocol_spec,
    )

    from core.payments import FetVerifier
    from protocols.fetch_users_ping import track_shipmas_user
    from web import app as webapp

    agent = Agent(
        name=os.getenv("AGENT_NAME", "datadesk"),
        seed=settings.agent_seed,
        port=settings.agent_port,
        mailbox=os.getenv("AGENT_MAILBOX", "true").lower() == "true",
        publish_agent_details=True,
        # Handlers await whole jobs (up to minutes); handled one at a time, a single job would block every
        # other user's ack, quote and payment until it finished.
        handle_messages_concurrently=True,
        loop=asyncio.get_running_loop(),  # share uvicorn's loop; the policy loop differs under uvloop
    )
    wallet = str(agent.wallet.address())
    price = settings.price_fet
    verifier = FetVerifier(lcd_url=os.getenv("FET_LCD_URL", "https://rest-dorado.fetch.ai"))
    limiter = SenderLimiter()
    seen = SeenIds()
    pending: OrderedDict[str, tuple[Job, str, bytes, str]] = OrderedDict()  # job id -> (job, file, data, sender)
    free_used: set[str] = set()
    tasks = tasks if tasks is not None else set()

    chat = Protocol(spec=chat_protocol_spec)
    payments = Protocol(spec=payment_protocol_spec, role="seller")

    def text_msg(text: str) -> ChatMessage:
        return ChatMessage(
            timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=[TextContent(type="text", text=text)]
        )

    def track(task: asyncio.Task) -> asyncio.Task:
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return task

    def used_free(ctx: Context, sender: str) -> bool:
        if sender in free_used:
            return True
        try:
            return bool(ctx.storage.get(f"free:{sender}"))
        except Exception:
            return False

    def mark_free(ctx: Context, sender: str) -> None:
        free_used.add(sender)
        try:
            ctx.storage.set(f"free:{sender}", True)
        except Exception:
            log.warning("could not persist free-job flag")

    async def resolve_data(text: str) -> tuple[str, bytes, str] | None:
        url = find_csv_url(text)
        if url:
            name, data = await fetch_csv(url)
            return name, data, "user file"
        ds = pick_sample(text)
        if ds:
            return SAMPLE_FILES[ds], (webapp.DATASETS / SAMPLE_FILES[ds]).read_bytes(), f"sample:{ds}"
        return None

    async def refund(tx_hash: str) -> str | None:
        """Send a failed paid job's FET back to the payer on Dorado testnet. Returns the refund tx hash."""
        receipt = verifier.receipt(tx_hash)
        if not receipt or not receipt.payer:
            return None

        def _send() -> str:
            from uagents.network import get_ledger

            ledger = get_ledger(settings.fet_network if settings.fet_network in ("testnet", "mainnet") else "testnet")
            tx = ledger.send_tokens(receipt.payer, receipt.amount_afet, receipt.denom, agent.wallet, memo="DataDesk refund")
            tx.wait_to_complete()
            return tx.tx_hash

        try:
            return await asyncio.wait_for(asyncio.to_thread(_send), timeout=45)
        except Exception:
            log.exception("refund failed for tx %s", tx_hash[:12])
            return None

    async def run_and_reply(
        ctx: Context, sender: str, job: Job, name: str, data: bytes, started: float, tx_hash: str = ""
    ) -> None:
        task = track(asyncio.create_task(runner.run(job, name, data)))
        budget = max(SLA_SECONDS - (time.perf_counter() - started), SLA_MIN_BUDGET_S)
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=budget)
        except asyncio.TimeoutError:
            await ctx.send(sender, text_msg(still_working_text(job, settings.public_url)))
            await task
        if job.state is JobState.FAILED and job.paid and tx_hash and job.can_advance(JobState.REFUNDED):
            refund_tx = await refund(tx_hash)
            if refund_tx:
                job.advance(JobState.REFUNDED, f"refund tx {refund_tx[:12]}…")
                hub.update(job)
        elapsed = time.perf_counter() - started
        ctx.logger.info("job %s finished as %s in %.1fs", job.id, job.state.value, elapsed)
        await ctx.send(sender, text_msg(format_result(job, settings.public_url, elapsed)))

    @chat.on_message(ChatMessage)
    async def on_message(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
        if not seen.first_time(str(msg.msg_id)):
            return
        text = "\n".join(
            c.text.strip() for c in msg.content if getattr(c, "type", "") == "text" and getattr(c, "text", "").strip()
        ).strip()
        if not text:
            return
        track_shipmas_user(sender)
        started = time.perf_counter()
        try:
            try:
                resolved = await asyncio.wait_for(resolve_data(text), timeout=7)
            except (ValueError, asyncio.TimeoutError, httpx.HTTPError, OSError) as exc:
                reason = str(exc) if isinstance(exc, ValueError) else "I couldn't download that file in time."
                await ctx.send(sender, text_msg(f"### {AGENT_NAME}\n\n{reason}\n\n{HELP_TEXT}"))
                return
            if resolved is None:
                await ctx.send(sender, text_msg(HELP_TEXT))
                return
            if not limiter.allow(sender) or runner.busy:
                await ctx.send(sender, text_msg(f"### {AGENT_NAME} is busy\n\nPlease try again in a few minutes."))
                return

            name, data, label = resolved
            job = Job.new(question=text[:300], session_id=str(ctx.session), sender=sender, demo=False)
            job.runtime = settings.runtime
            job.dataset = "asi1"
            if not used_free(ctx, sender):
                mark_free(ctx, sender)
                job.advance(JobState.QUOTED, "first job free")
                job.advance(JobState.AWAITING_PAYMENT, "waived")
                job.advance(JobState.PAID, FREE_NOTE)
                hub.update(job)
                ctx.logger.info("free job %s (%s)", job.id, label)
                await run_and_reply(ctx, sender, job, name, data, started)
                return

            job.advance(JobState.QUOTED, f"{price} FET")
            job.advance(JobState.AWAITING_PAYMENT, "payment requested")
            hub.update(job)
            pending[job.id] = (job, name, data, sender)
            while len(pending) > 50:
                _, (old, *_rest) = pending.popitem(last=False)
                if old.can_advance(JobState.CANCELLED):
                    old.advance(JobState.CANCELLED, "payment request expired")
                    hub.update(old)
            await ctx.send(sender, text_msg(quote_text(price)))
            await ctx.send(
                sender,
                RequestPayment(
                    accepted_funds=[Funds(currency="FET", amount=price, payment_method="fet_direct")],
                    recipient=str(agent.address),
                    deadline_seconds=600,
                    reference=job.id,
                    description=f"DataDesk analysis: {job.question[:80]}",
                    metadata={"provider_agent_wallet": wallet, "network": settings.fet_network},
                ),
            )
        except Exception:
            log.exception("chat handler failed")
            await ctx.send(sender, text_msg(f"### {AGENT_NAME}\n\nSomething went wrong on my side. Please try again."))

    @chat.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        return None

    @payments.on_message(CommitPayment)
    async def on_commit(ctx: Context, sender: str, msg: CommitPayment):
        started = time.perf_counter()
        entry = pending.get(msg.reference or "")
        if not entry or entry[3] != sender:
            await ctx.send(sender, CancelPayment(transaction_id=msg.transaction_id, reason="Unknown or expired job."))
            return
        job, name, data, _ = entry
        if msg.funds.payment_method != "fet_direct" or msg.funds.currency != "FET":
            await ctx.send(sender, CancelPayment(transaction_id=msg.transaction_id, reason="Only FET (fet_direct) is accepted."))
            return
        # Claim the job before the (slow) ledger check so a redelivered or concurrent CommitPayment can't
        # start it twice; put it back if verification fails so the user can retry.
        pending.pop(job.id, None)
        ok, reason = await verifier.verify(msg.transaction_id, wallet, price)
        if not ok:
            if job.can_advance(JobState.PAID):
                pending[job.id] = entry
            await ctx.send(sender, CancelPayment(transaction_id=msg.transaction_id, reason=reason))
            await ctx.send(sender, text_msg(f"### {AGENT_NAME}\n\nI couldn't verify that payment: {reason}."))
            return
        job.advance(JobState.PAID, f"tx {msg.transaction_id[:10]}…")
        hub.update(job)
        await ctx.send(sender, CompletePayment(transaction_id=msg.transaction_id))
        await run_and_reply(ctx, sender, job, name, data, started, tx_hash=msg.transaction_id)

    @payments.on_message(RejectPayment)
    async def on_reject(ctx: Context, sender: str, msg: RejectPayment):
        for jid, (job, _n, _d, who) in list(pending.items()):
            if who == sender:
                pending.pop(jid, None)
                if job.can_advance(JobState.CANCELLED):
                    job.advance(JobState.CANCELLED, "payment declined")
                    hub.update(job)
        await ctx.send(sender, text_msg(f"### {AGENT_NAME}\n\nNo problem, I've cancelled that job."))

    agent.include(chat, publish_manifest=True)
    agent.include(payments, publish_manifest=True)
    return agent
