"""End-to-end tests for the uAgent's chat + payment handlers (no network: ledger, telemetry and Almanac are faked)."""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import socket
import time
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from uagents import Model
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, TextContent
from uagents_core.contrib.protocols.payment import (
    CancelPayment,
    CommitPayment,
    CompletePayment,
    Funds,
    RejectPayment,
    RequestPayment,
)

import protocols.agent_factory as af
from core import config
from core.job_runner import JobRunner, Limits
from core.payments import FetVerifier, Receipt
from core.sandbox import RunResult
from core.states import JobState
from tests.test_job_runner import FakePlanner, FakeSandbox
from web import app as webapp

USER = "agent1quser000000000000000000000000000000000000000000000000000000"
TX = "AB" * 32
OK_RUN = RunResult(ok=True, stdout="march revenue -17.4%", stderr="", charts={"revenue.png": b"PNG"})
BAD_RUN = RunResult(ok=False, stdout="", stderr="KeyError: 'date'", charts={})


# --- fakes -----------------------------------------------------------------------------------------


class FakeStorage:
    def __init__(self) -> None:
        self.data: dict = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value) -> None:
        self.data[key] = value


class FakeCtx:
    def __init__(self) -> None:
        self.sent: list[tuple[str, Model]] = []
        self.storage = FakeStorage()
        self.logger = logging.getLogger("test.agent")
        self.session = uuid4()

    async def send(self, dest: str, msg: Model) -> None:
        self.sent.append((dest, msg))

    def of(self, kind: type) -> list:
        return [m for _, m in self.sent if isinstance(m, kind)]

    def texts(self) -> list[str]:
        return [m.content[0].text for m in self.of(ChatMessage)]


class FakeHub:
    def __init__(self) -> None:
        self.jobs: dict = {}

    def update(self, job) -> None:
        self.jobs[job.id] = job


class SlowSandbox(FakeSandbox):
    def run_python(self, code, timeout):
        time.sleep(0.4)
        return super().run_python(code, timeout)


class FakeTx:
    tx_hash = "REFUND0123456789ABCDEF"

    def wait_to_complete(self):
        return self


class FakeLedger:
    def __init__(self) -> None:
        self.sends: list[tuple] = []

    def send_tokens(self, dest, amount, denom, sender, memo=None):
        self.sends.append((dest, amount, denom, memo))
        return FakeTx()


# --- fixtures --------------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setenv("AGENT_MAILBOX", "false")
    monkeypatch.setattr("protocols.fetch_users_ping.track_shipmas_user", lambda sender: None)

    async def no_manifest(self, manifest):
        return None

    monkeypatch.setattr("uagents.Agent.publish_manifest", no_manifest)
    # Agent() checks the Almanac contract version over gRPC (C core, not Python sockets): skip it.
    monkeypatch.setattr("uagents.agent.get_almanac_contract", lambda network="testnet": None)

    def blocked(*args, **kwargs):
        raise AssertionError("tests must not touch the network")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Harness:
    def __init__(self, sandbox_factory, limits: Limits | None = None) -> None:
        self.hub = FakeHub()
        self.sandboxes: list[FakeSandbox] = []

        def factory():
            sbx = sandbox_factory()
            self.sandboxes.append(sbx)
            return sbx

        self.runner = JobRunner(FakePlanner(["print(1)"] * 20), factory, limits or Limits(), on_update=self.hub.update)
        settings = dataclasses.replace(
            config.load(),
            agent_seed=f"datadesk test seed {uuid4()}",
            agent_port=_free_port(),
            public_url="https://d.app",
            price_fet="0.5",
        )
        self.agent = af.build_agent(settings, self.runner, self.hub, planner=None, tasks=set())
        handlers: dict = {}
        for proto in self.agent.protocols.values():
            handlers |= proto.signed_message_handlers | proto.unsigned_message_handlers
        self._handlers = handlers
        self.ctx = FakeCtx()

    def handler(self, model: type[Model]):
        return self._handlers[Model.build_schema_digest(model)]

    async def chat(self, text: str, msg_id=None, sender: str = USER) -> ChatMessage:
        msg = ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=msg_id or uuid4(),
            content=[TextContent(type="text", text=text)],
        )
        await self.handler(ChatMessage)(self.ctx, sender, msg)
        return msg

    async def commit(self, reference: str, tx: str = TX, sender: str = USER) -> None:
        msg = CommitPayment(
            funds=Funds(currency="FET", amount="0.5", payment_method="fet_direct"),
            recipient=str(self.agent.address),
            transaction_id=tx,
            reference=reference,
        )
        await self.handler(CommitPayment)(self.ctx, sender, msg)

    def use_free_job(self, sender: str = USER) -> None:
        self.ctx.storage.set(f"free:{sender}", True)

    async def quoted_job(self) -> str:
        self.use_free_job()
        await self.chat("Why did revenue drop in March?")
        return self.ctx.of(RequestPayment)[-1].reference


def _verifier(monkeypatch, result=(True, "ok"), delay: float = 0.0):
    calls = []

    async def verify(self, tx_hash, recipient, amount_fet):
        calls.append((tx_hash, recipient, amount_fet))
        if delay:
            await asyncio.sleep(delay)
        return result

    monkeypatch.setattr(FetVerifier, "verify", verify)
    return calls


def ok_harness() -> Harness:
    return Harness(lambda: FakeSandbox([OK_RUN]))


# --- tests -----------------------------------------------------------------------------------------


async def test_first_message_is_acknowledged_then_answered_with_free_report():
    h = ok_harness()
    msg = await h.chat("Why did revenue drop in March?")

    first_dest, first = h.ctx.sent[0]
    assert first_dest == USER and isinstance(first, ChatAcknowledgement)
    assert first.acknowledged_msg_id == msg.msg_id
    assert h.ctx.of(RequestPayment) == []
    texts = h.ctx.texts()
    assert len(texts) == 1 and "DataDesk report" in texts[0] and "Revenue fell in March." in texts[0]
    assert "https://d.app/api/jobs/" in texts[0] and "revenue.png" in texts[0]
    (job,) = h.hub.jobs.values()
    assert job.state is JobState.DONE and job.sender == USER
    assert any(s.note == af.FREE_NOTE for s in job.history)
    assert h.ctx.storage.get(f"free:{USER}") is True
    sample = (webapp.DATASETS / "sales.csv").read_bytes()
    assert h.sandboxes[0].uploaded == {"sales.csv": sample}  # the real sample file was sent to the VM


async def test_second_message_gets_quote_and_payment_request():
    h = ok_harness()
    await h.chat("Why did revenue drop in March?")
    h.ctx.sent.clear()

    await h.chat("Why did revenue drop in March? Break it down by region.")

    assert isinstance(h.ctx.sent[0][1], ChatAcknowledgement)
    texts = h.ctx.texts()
    assert len(texts) == 1 and "0.5 FET" in texts[0] and "free job" in texts[0]
    (req,) = h.ctx.of(RequestPayment)
    funds = req.accepted_funds[0]
    assert (funds.amount, funds.currency, funds.payment_method) == ("0.5", "FET", "fet_direct")
    assert req.recipient == str(h.agent.address)
    job = h.hub.jobs[req.reference]
    assert job.state is JobState.AWAITING_PAYMENT
    assert len(h.sandboxes) == 1  # the quoted job has not started


async def test_verified_payment_completes_and_delivers_report(monkeypatch):
    calls = _verifier(monkeypatch, (True, "ok"))
    h = ok_harness()
    job_id = await h.quoted_job()
    h.ctx.sent.clear()

    await h.commit(job_id)

    assert calls == [(TX, str(h.agent.wallet.address()), "0.5")]
    (done,) = h.ctx.of(CompletePayment)
    assert done.transaction_id == TX
    assert h.ctx.of(CancelPayment) == []
    assert "DataDesk report" in h.ctx.texts()[-1]
    job = h.hub.jobs[job_id]
    assert job.state is JobState.DONE and job.paid
    assert any(s.state is JobState.PAID and s.note.startswith("tx ") for s in job.history)


async def test_unverified_payment_is_cancelled_with_explanation(monkeypatch):
    _verifier(monkeypatch, (False, "transaction not found on the ledger"))
    h = ok_harness()
    job_id = await h.quoted_job()
    h.ctx.sent.clear()

    await h.commit(job_id)

    (cancel,) = h.ctx.of(CancelPayment)
    assert cancel.transaction_id == TX and cancel.reason == "transaction not found on the ledger"
    assert h.ctx.of(CompletePayment) == []
    assert "couldn't verify that payment: transaction not found" in h.ctx.texts()[-1]
    assert h.hub.jobs[job_id].state is JobState.AWAITING_PAYMENT
    assert h.sandboxes == []


async def test_payment_can_be_retried_after_failed_verification(monkeypatch):
    _verifier(monkeypatch, (False, "transaction not found on the ledger"))
    h = ok_harness()
    job_id = await h.quoted_job()
    await h.commit(job_id)

    _verifier(monkeypatch, (True, "ok"))
    await h.commit(job_id)

    assert len(h.ctx.of(CompletePayment)) == 1
    assert h.hub.jobs[job_id].state is JobState.DONE


async def test_commit_for_unknown_job_or_other_sender_is_cancelled(monkeypatch):
    calls = _verifier(monkeypatch, (True, "ok"))
    h = ok_harness()
    job_id = await h.quoted_job()
    h.ctx.sent.clear()

    await h.commit("no-such-job")
    await h.commit(job_id, sender="agent1qsomeoneelse")

    assert [c.reason for c in h.ctx.of(CancelPayment)] == ["Unknown or expired job."] * 2
    assert calls == []
    assert h.hub.jobs[job_id].state is JobState.AWAITING_PAYMENT


async def test_duplicate_commit_delivered_concurrently_runs_job_once(monkeypatch):
    _verifier(monkeypatch, (True, "ok"), delay=0.05)
    h = ok_harness()
    job_id = await h.quoted_job()

    await asyncio.gather(h.commit(job_id), h.commit(job_id))

    assert len(h.ctx.of(CompletePayment)) == 1
    assert len(h.sandboxes) == 1
    assert h.hub.jobs[job_id].state is JobState.DONE


async def test_reject_payment_cancels_job_and_replies():
    h = ok_harness()
    job_id = await h.quoted_job()
    h.ctx.sent.clear()

    await h.handler(RejectPayment)(h.ctx, USER, RejectPayment(reason="too expensive"))

    assert h.hub.jobs[job_id].state is JobState.CANCELLED
    assert "cancelled that job" in h.ctx.texts()[-1]
    await h.commit(job_id)  # a late payment for the cancelled job is refused
    assert h.ctx.of(CancelPayment)[-1].reason == "Unknown or expired job."


async def test_redelivered_message_starts_only_one_job():
    h = ok_harness()
    msg_id = uuid4()
    await h.chat("Why did revenue drop in March?", msg_id=msg_id)
    await h.chat("Why did revenue drop in March?", msg_id=msg_id)

    assert len(h.ctx.of(ChatAcknowledgement)) == 2  # every delivery is acknowledged
    assert len(h.hub.jobs) == 1 and len(h.sandboxes) == 1
    assert len(h.ctx.texts()) == 1


async def test_message_without_dataset_gets_help_text():
    h = ok_harness()
    await h.chat("hello, what can you do?")

    assert isinstance(h.ctx.sent[0][1], ChatAcknowledgement)
    assert h.ctx.texts() == [af.HELP_TEXT]
    assert h.hub.jobs == {}
    assert h.ctx.storage.get(f"free:{USER}") is None  # the free job is not used up


async def test_failed_paid_job_is_refunded_on_chain(monkeypatch):
    _verifier(monkeypatch, (True, "ok"))
    payer = "fetch1payer0000000000000000000000000000"
    monkeypatch.setattr(
        FetVerifier, "receipt", lambda self, tx: Receipt(payer=payer, amount_afet=5 * 10**17, denom="atestfet")
    )
    ledger = FakeLedger()
    monkeypatch.setattr("uagents.network.get_ledger", lambda network: ledger)
    h = Harness(lambda: FakeSandbox([BAD_RUN] * 3), Limits(max_attempts=3))
    job_id = await h.quoted_job()

    await h.commit(job_id)

    job = h.hub.jobs[job_id]
    assert job.state is JobState.REFUNDED
    assert ledger.sends == [(payer, 5 * 10**17, "atestfet", "DataDesk refund")]
    final = h.ctx.texts()[-1]
    assert "couldn't finish this one" in final
    assert "payment has been sent back to your wallet" in final and "REFUND012345" in final


async def test_failed_paid_job_without_refund_says_it_will_be_returned_manually(monkeypatch):
    _verifier(monkeypatch, (True, "ok"))
    monkeypatch.setattr(FetVerifier, "receipt", lambda self, tx: None)
    h = Harness(lambda: FakeSandbox([BAD_RUN] * 3), Limits(max_attempts=3))
    job_id = await h.quoted_job()

    await h.commit(job_id)

    assert h.hub.jobs[job_id].state is JobState.FAILED
    assert "returned manually" in h.ctx.texts()[-1]


async def test_slow_job_sends_still_crunching_then_final_report(monkeypatch):
    monkeypatch.setattr(af, "SLA_SECONDS", 0.05)
    monkeypatch.setattr(af, "SLA_MIN_BUDGET_S", 0.05)
    h = Harness(lambda: SlowSandbox([OK_RUN]))

    await h.chat("Why did revenue drop in March?")

    texts = h.ctx.texts()
    assert len(texts) == 2
    assert "still crunching" in texts[0]
    assert "DataDesk report" in texts[1]
    assert next(iter(h.hub.jobs.values())).state is JobState.DONE


async def test_agent_handles_messages_concurrently():
    # Handlers await whole jobs; sequential handling would stall every other user's ack and payment.
    h = ok_harness()
    assert h.agent._handle_messages_concurrently is True
