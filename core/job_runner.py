"""The analysis loop: write code -> run in Luxor -> fix on error -> write report."""

from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from core.sandbox import Sandbox
from core.states import Job, JobState

log = logging.getLogger(__name__)

PREVIEW_BYTES = 2_000


@dataclass(frozen=True)
class Limits:
    max_attempts: int = 3
    run_timeout_s: float = 60
    max_file_bytes: int = 20 * 1024 * 1024
    job_deadline_s: float = 240
    max_concurrent: int = 4


class Planner(Protocol):
    async def write_code(self, question: str, data_preview: str) -> str: ...
    async def fix_code(self, question: str, data_preview: str, code: str, error: str) -> str: ...
    async def write_report(self, question: str, stdout: str) -> str: ...


class Busy(RuntimeError):
    """Raised by try_reserve() when every job slot is taken."""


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
        self._slots = asyncio.Semaphore(limits.max_concurrent)
        self._active = 0
        # Sandbox calls get their own threads so slow VMs never starve the web API's thread pool.
        self._executor = ThreadPoolExecutor(max_workers=limits.max_concurrent * 2, thread_name_prefix="sandbox")

    @property
    def busy(self) -> bool:
        return self._active >= self.limits.max_concurrent

    def _set(self, job: Job, state: JobState, note: str = "") -> None:
        job.advance(state, note)
        self.on_update(job)

    def _fail(self, job: Job, note: str) -> None:
        if job.can_advance(JobState.FAILED):
            self._set(job, JobState.FAILED, note)

    async def _call(self, fn: Callable[..., Any], *args: Any) -> Any:
        return await asyncio.get_running_loop().run_in_executor(self._executor, fn, *args)

    async def run(self, job: Job, data_name: str, data: bytes) -> Job:
        if len(data) > self.limits.max_file_bytes:
            self._fail(job, f"File too large (max {self.limits.max_file_bytes // 1_000_000} MB).")
            return job
        self._active += 1
        try:
            async with self._slots:
                async with asyncio.timeout(self.limits.job_deadline_s):
                    await self._run(job, data_name, data)
        except TimeoutError:
            self._fail(job, f"Took longer than {int(self.limits.job_deadline_s)}s, so I stopped it.")
        except asyncio.CancelledError:
            self._fail(job, "Cancelled.")
            raise
        finally:
            self._active -= 1
        return job

    async def _run(self, job: Job, data_name: str, data: bytes) -> None:
        sandbox: Sandbox | None = None
        try:
            self._set(job, JobState.SANDBOX_STARTING)
            sandbox = await self._call(self.sandbox_factory)
            job.sandbox_id = getattr(sandbox, "id", "") or ""
            job.runtime = getattr(sandbox, "runtime", "") or job.runtime
            await self._call(sandbox.upload, data_name, data)

            preview = f"File: {data_name}\n{_preview(data)}"
            job.code = await self.planner.write_code(job.question, preview)

            while True:
                job.attempts += 1
                self._set(job, JobState.RUNNING, f"attempt {job.attempts}")
                if not job.code.strip():
                    result_ok, stderr, stdout, charts = False, "The model returned no code.", "", {}
                else:
                    result = await self._call(sandbox.run_python, job.code, self.limits.run_timeout_s)
                    result_ok, stderr, stdout, charts = result.ok, result.stderr, result.stdout, result.charts
                job.stdout = stdout
                if result_ok and not stdout.strip():
                    result_ok, stderr = False, "The script ran but printed nothing. Print the findings."
                if result_ok:
                    job.charts = dict(charts)
                    break
                job.last_error = stderr[-4_000:]
                if job.attempts >= self.limits.max_attempts:
                    self._fail(job, f"Code still failing after {job.attempts} attempts.")
                    return
                last_line = job.last_error.strip().splitlines()[-1] if job.last_error.strip() else ""
                self._set(job, JobState.FIXING, last_line[:300])
                job.code = await self.planner.fix_code(job.question, preview, job.code, job.last_error)

            self._set(job, JobState.REPORTING)
            job.report = await self.planner.write_report(job.question, job.stdout)
            self._set(job, JobState.DONE)
        except (TimeoutError, asyncio.CancelledError):
            raise
        except Exception as exc:  # any crash -> FAILED; only the error class is public, details stay in server logs
            log.exception("job %s crashed", job.id)
            detail = f"{type(exc).__name__} during {job.state.value}"
            if type(exc).__module__.startswith(("tenki_sandbox", "luxor_ai")):
                detail += f": {str(exc)[:160]}"  # sandbox-provider errors describe the VM, never user data
            self._fail(job, f"Something went wrong on our side ({detail}). Please try again.")
        finally:
            if sandbox is not None:
                try:
                    await asyncio.shield(self._call(sandbox.close))
                except Exception:
                    log.exception("sandbox close failed for job %s", job.id)
