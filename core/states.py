"""Job state machine for a DataDesk analysis job.

The Console shows these states live, so every allowed transition is spelled out here.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class JobState(str, Enum):
    RECEIVED = "received"
    QUOTED = "quoted"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    SANDBOX_STARTING = "sandbox_starting"
    RUNNING = "running"
    FIXING = "fixing"
    REPORTING = "reporting"
    DONE = "done"
    FAILED = "failed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


TERMINAL = {JobState.DONE, JobState.REFUNDED, JobState.CANCELLED}

_TRANSITIONS: dict[JobState, set[JobState]] = {
    JobState.RECEIVED: {JobState.QUOTED, JobState.FAILED, JobState.CANCELLED},
    JobState.QUOTED: {JobState.AWAITING_PAYMENT, JobState.CANCELLED, JobState.FAILED},
    JobState.AWAITING_PAYMENT: {JobState.PAID, JobState.CANCELLED, JobState.FAILED},
    JobState.PAID: {JobState.SANDBOX_STARTING, JobState.FAILED},
    JobState.SANDBOX_STARTING: {JobState.RUNNING, JobState.FAILED},
    JobState.RUNNING: {JobState.FIXING, JobState.REPORTING, JobState.FAILED},
    JobState.FIXING: {JobState.RUNNING, JobState.FAILED},
    JobState.REPORTING: {JobState.DONE, JobState.FAILED},
    JobState.FAILED: {JobState.REFUNDED},
}

# Demo jobs (from the Console's "Run a sample job" button) are free.
_DEMO_EXTRA = {JobState.RECEIVED: {JobState.SANDBOX_STARTING}}


class InvalidTransition(ValueError):
    pass


@dataclass(frozen=True)
class StateChange:
    state: JobState
    at: str
    note: str = ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Job:
    id: str
    question: str
    session_id: str
    sender: str
    demo: bool = False
    state: JobState = JobState.RECEIVED
    history: list[StateChange] = field(default_factory=list)
    attempts: int = 0
    code: str = ""
    stdout: str = ""
    last_error: str = ""
    report: str = ""
    charts: dict[str, bytes] = field(default_factory=dict)
    sandbox_id: str = ""
    runtime: str = ""
    dataset: str = ""
    paid: bool = False
    share_token: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    created_at: str = field(default_factory=_now)

    @classmethod
    def new(cls, question: str, session_id: str, sender: str, demo: bool = False) -> Job:
        job = cls(id=secrets.token_hex(12), question=question, session_id=session_id, sender=sender, demo=demo)
        job.history.append(StateChange(JobState.RECEIVED, job.created_at))
        return job

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL

    def can_advance(self, to: JobState) -> bool:
        allowed = set(_TRANSITIONS.get(self.state, set()))
        if self.demo:
            allowed |= _DEMO_EXTRA.get(self.state, set())
        if to is JobState.REFUNDED and not self.paid:
            return False
        return to in allowed

    def advance(self, to: JobState, note: str = "") -> None:
        if not self.can_advance(to):
            raise InvalidTransition(f"{self.state.value} -> {to.value}")
        if to is JobState.PAID:
            self.paid = True
        self.state = to
        self.history.append(StateChange(to, _now(), note))

    def public_view(self) -> dict[str, Any]:
        """What the public Console may show. Real users' data stays private."""
        view: dict[str, Any] = {
            "id": self.id,
            "demo": self.demo,
            "state": self.state.value,
            "terminal": self.is_terminal or self.state is JobState.FAILED,
            "attempts": self.attempts,
            "created_at": self.created_at,
            "history": [{"state": h.state.value, "at": h.at, "note": h.note} for h in self.history],
            "chart_names": [],
            "sandbox_id": "",
            "runtime": self.runtime,
            "source": "console" if self.demo else "asi1",
        }
        if self.demo:
            view.update(
                chart_names=sorted(self.charts),
                sandbox_id=self.sandbox_id,
                question=self.question,
                dataset=self.dataset,
                code=self.code,
                stdout=self.stdout,
                last_error=self.last_error,
                report=self.report,
            )
        return view
