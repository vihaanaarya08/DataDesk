"""The analysis loop: write code -> run in Luxor -> fix on error -> write report."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Callable, Protocol

from core.sandbox import Sandbox
from core.states import Job, JobState

log = logging.getLogger(__name__)

PREVIEW_BYTES = 2_000


@dataclass(frozen=True)
class Limits:
    max_attempts: int = 3
    run_timeout_s: float = 60
    max_file_bytes: int = 20 * 1024 * 1024


class Planner(Protocol):
    async def write_code(self, question: str, data_preview: str) -> str: ...
    async def fix_code(self, question: str, data_preview: str, code: str, error: str) -> str: ...
    async def write_report(self, question: str, stdout: str) -> str: ...


def _preview(data: bytes) -> str:
    return data[:PREVIEW_BYTES].decode("utf-8", errors="replace")


class JobRunner:
    def __init__(
        self,
        planner: Planner,
        sandbox_factory: Callable[[], Sandbox],
        limits: Limits,
        on_update: Callable[[Job], None] | None = None,
    ) -> None:
        self.planner = planner
        self.sandbox_factory = sandbox_factory
        self.limits = limits
        self.on_update = on_update or (lambda job: None)

    def _set(self, job: Job, state: JobState, note: str = "") -> None:
        job.advance(state, note)
        self.on_update(job)

    async def run(self, job: Job, data_name: str, data: bytes) -> Job:
        if len(data) > self.limits.max_file_bytes:
            self._set(job, JobState.FAILED, f"File too large (max {self.limits.max_file_bytes // 1_000_000} MB).")
            return job

        sandbox: Sandbox | None = None
        try:
            self._set(job, JobState.SANDBOX_STARTING)
            sandbox = await asyncio.to_thread(self.sandbox_factory)
            job.sandbox_id = getattr(sandbox, "id", "") or ""
            await asyncio.to_thread(sandbox.upload, data_name, data)

            preview = f"File: {data_name}\n{_preview(data)}"
            job.code = await self.planner.write_code(job.question, preview)

            while True:
                job.attempts += 1
                self._set(job, JobState.RUNNING, f"attempt {job.attempts}")
                result = await asyncio.to_thread(sandbox.run_python, job.code, self.limits.run_timeout_s)
                job.stdout = result.stdout
                if result.ok:
                    job.charts = dict(result.charts)
                    break
                job.last_error = result.stderr[-4_000:]
                if job.attempts >= self.limits.max_attempts:
                    self._set(job, JobState.FAILED, f"Code still failing after {job.attempts} attempts.")
                    return job
                self._set(job, JobState.FIXING, job.last_error.strip().splitlines()[-1] if job.last_error.strip() else "")
                job.code = await self.planner.fix_code(job.question, preview, job.code, job.last_error)

            self._set(job, JobState.REPORTING)
            job.report = await self.planner.write_report(job.question, job.stdout)
            self._set(job, JobState.DONE)
            return job
        except Exception as exc:  # any crash -> FAILED with a reason, never silence
            log.exception("job %s crashed", job.id)
            if not job.is_terminal and job.state is not JobState.FAILED:
                self._set(job, JobState.FAILED, f"{type(exc).__name__}: {exc}")
            return job
        finally:
            if sandbox is not None:
                await asyncio.to_thread(sandbox.close)
