"""Local subprocess sandbox for development ONLY.

Used when LUXOR_API_KEY is not set. The UI labels these jobs "local-dev", never "Luxor".
In production (DATADESK_ENV=production) the app refuses to start without Luxor, so
LLM-written code never runs on the server itself.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from core.sandbox import MAX_CHART_BYTES, MAX_CHARTS, RunResult, _PRELUDE, is_safe_chart

MAX_OUTPUT = 200_000
# One local run at a time: two pandas/matplotlib processes can exhaust a small free-tier instance.
_LOCAL_RUN_SLOT = threading.Semaphore(1)


class LocalSandbox:
    runtime = "local-dev"

    def __init__(self) -> None:
        self._dir = Path(tempfile.mkdtemp(prefix="datadesk-"))
        (self._dir / "charts").mkdir()
        self.id = ""

    def upload(self, name: str, data: bytes) -> None:
        target = (self._dir / name).resolve()
        if self._dir.resolve() not in target.parents:
            raise ValueError("invalid file name")
        target.write_bytes(data)

    def run_python(self, code: str, timeout: float) -> RunResult:
        script = self._dir / "analysis.py"
        script.write_text(_PRELUDE + code)
        with _LOCAL_RUN_SLOT:
            return self._run(timeout)

    def _run(self, timeout: float) -> RunResult:
        try:
            proc = subprocess.run(  # noqa: S603 - dev-only, fixed argv, no shell
                [sys.executable, "analysis.py"],
                cwd=self._dir,
                capture_output=True,
                text=True,
                timeout=timeout,
                # scrubbed environment: never expose server secrets to analysis code
                env={"PATH": os.environ.get("PATH", os.defpath), "HOME": str(self._dir), "MPLBACKEND": "Agg",
                     "MPLCONFIGDIR": str(self._dir), "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except subprocess.TimeoutExpired as exc:
            return RunResult(ok=False, stdout=str(exc.stdout or ""), stderr=f"Timed out after {timeout}s.")
        charts = {}
        if proc.returncode == 0:
            for p in sorted((self._dir / "charts").glob("*.png")):
                if is_safe_chart(p.name) and p.stat().st_size <= MAX_CHART_BYTES and len(charts) < MAX_CHARTS:
                    charts[p.name] = p.read_bytes()
        return RunResult(
            ok=proc.returncode == 0,
            stdout=proc.stdout[-MAX_OUTPUT:],
            stderr=proc.stderr[-MAX_OUTPUT:],
            charts=charts,
        )

    def close(self) -> None:
        shutil.rmtree(self._dir, ignore_errors=True)
