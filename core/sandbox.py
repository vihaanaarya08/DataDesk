"""Thin wrapper around a Luxor sandbox (luxor-ai SDK).

All LLM-written code runs here, inside an isolated microVM, never on the agent host.
LUXOR_API_KEY is read from the server environment by the SDK.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Protocol

log = logging.getLogger(__name__)

WORKDIR = "job"
SCRIPT = f"{WORKDIR}/analysis.py"
CHART_DIR = f"{WORKDIR}/charts"
MAX_OUTPUT_BYTES = 200_000
MAX_CHARTS = 5
MAX_CHART_BYTES = 2 * 1024 * 1024
_SAFE_CHART = re.compile(r"^[A-Za-z0-9_-]{1,80}\.png$")


def is_safe_chart(name: str) -> bool:
    return bool(_SAFE_CHART.match(name or ""))

# Runs before the analysis so headless matplotlib works and charts land in one folder.
_PRELUDE = (
    "import os, matplotlib\n"
    "matplotlib.use('Agg')\n"
    f"os.makedirs('{CHART_DIR.split('/', 1)[1]}', exist_ok=True)\n"
)


@dataclass(frozen=True)
class RunResult:
    ok: bool
    stdout: str
    stderr: str
    charts: dict[str, bytes] = field(default_factory=dict)


class Sandbox(Protocol):
    def upload(self, name: str, data: bytes) -> None: ...
    def run_python(self, code: str, timeout: float) -> RunResult: ...
    def close(self) -> None: ...


class LuxorSandbox:
    """One fresh Luxor VM per job. Always call close()."""

    runtime = "luxor"

    def __init__(self, cpu_cores: int = 2, memory_mb: int = 2048, max_minutes: int = 10) -> None:
        from luxor_ai import Sandbox as _LuxorSandbox  # imported lazily so tests need no key

        self._sb = _LuxorSandbox.create(
            name="datadesk-job",
            cpu_cores=cpu_cores,
            memory_mb=memory_mb,
            idle_timeout_minutes=max_minutes,
            max_duration=max_minutes * 60,
            allow_inbound=False,
            # LLM-written code runs here: the only network it may reach is PyPI (for pandas/matplotlib).
            allow_domains=["pypi.org", "files.pythonhosted.org"],
            tags=["datadesk"],
            wait_for_runtime=True,  # the VM's guest agent must be up before we touch files or run commands
        )
        self.id = getattr(self._sb, "id", "")
        try:
            self._retry_until_ready(lambda: self._sb.fs.mkdir(CHART_DIR))
            self._ensure_libs()
        except BaseException:
            self.close()  # never leak a half-set-up VM
            raise

    def _retry_until_ready(self, op, attempts: int = 6, delay_s: float = 2.0):
        """Luxor answers FAILED_PRECONDITION (InvalidStateError) while a fresh VM is still booting: wait and retry."""
        for attempt in range(attempts):
            try:
                return op()
            except Exception as exc:
                if type(exc).__name__ != "InvalidStateError" or attempt == attempts - 1:
                    raise
                log.info("sandbox %s not ready yet (%s); retrying", self.id, exc)
                time.sleep(delay_s)

    def _ensure_libs(self) -> None:
        check = self._sb.exec("python3", "-c", "import pandas, matplotlib", timeout=30)
        if check.ok:
            return
        log.info("installing pandas/matplotlib in sandbox %s", self.id)
        self._sb.exec(
            "python3", "-m", "pip", "install", "-q", "pandas", "matplotlib", "seaborn",
            timeout=240, check=True,
        )

    def upload(self, name: str, data: bytes) -> None:
        self._sb.fs.write_bytes(f"{WORKDIR}/{name}", data)

    def run_python(self, code: str, timeout: float) -> RunResult:
        self._sb.fs.write_text(SCRIPT, _PRELUDE + code)
        res = self._sb.exec(
            "python3", "analysis.py",
            cwd=WORKDIR, timeout=timeout, max_output_bytes=MAX_OUTPUT_BYTES,
        )
        charts: dict[str, bytes] = {}
        if res.ok:
            for info in self._sb.fs.list(CHART_DIR):
                name = getattr(info, "name", "")
                size = getattr(info, "size", 0) or 0
                if is_safe_chart(name) and size <= MAX_CHART_BYTES and len(charts) < MAX_CHARTS:
                    data = self._sb.fs.read_bytes(f"{CHART_DIR}/{name}")
                    if len(data) <= MAX_CHART_BYTES:
                        charts[name] = data
        stderr = res.stderr_text
        if res.timed_out:
            stderr = f"Timed out after {timeout}s.\n{stderr}"
        return RunResult(ok=bool(res.ok), stdout=res.stdout_text, stderr=stderr, charts=charts)

    def close(self) -> None:
        try:
            self._sb.close()
        except Exception:  # closing must never mask the job's real outcome
            log.exception("failed to close sandbox %s", self.id)
