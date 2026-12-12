"""Job record storage.

Only the *public view* of a job is ever persisted. For jobs hired through ASI:One that view
contains no question, data, code or output, so user data is never written to the database.

- MemoryStore: local dev and tests.
- D1Store: Cloudflare D1 through the Cloudflare REST API (production).
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Protocol

import httpx

from core.states import Job

CF_API = "https://api.cloudflare.com"
D1_RETRIES = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  source TEXT NOT NULL,
  state TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  view TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS jobs_created_at ON jobs(created_at DESC);
""".strip()


class JobStore(Protocol):
    def save(self, job: Job) -> None: ...
    def get(self, job_id: str) -> dict[str, Any] | None: ...
    def list_recent(self, limit: int = 30) -> list[dict[str, Any]]: ...
    def stats(self) -> dict[str, Any]: ...


def compute_stats(views: list[dict[str, Any]]) -> dict[str, Any]:
    from datetime import datetime

    done = [v for v in views if v.get("state") == "done"]
    durations = []
    for v in done:
        hist = v.get("history") or []
        if len(hist) >= 2:
            try:
                start = datetime.fromisoformat(hist[0]["at"])
                end = datetime.fromisoformat(hist[-1]["at"])
                durations.append((end - start).total_seconds())
            except (KeyError, ValueError):
                pass
    return {
        "jobs_total": len(views),
        "jobs_done": len(done),
        "sandboxes_started": sum(
            1 for v in views if any(h.get("state") == "sandbox_starting" for h in v.get("history") or [])
        ),
        "self_fixes": sum(
            sum(1 for h in v.get("history") or [] if h.get("state") == "fixing") for v in views
        ),
        "avg_seconds": round(sum(durations) / len(durations), 1) if durations else None,
    }


class MemoryStore:
    def __init__(self) -> None:
        self._views: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def save(self, job: Job) -> None:
        with self._lock:
            self._views[job.id] = job.public_view()

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._views.get(job_id)

    def list_recent(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            views = sorted(self._views.values(), key=lambda v: v["created_at"], reverse=True)
        return views[:limit]

    def stats(self) -> dict[str, Any]:
        return compute_stats(self.list_recent(500))


class D1Store:
    """Cloudflare D1 over the REST API. Needs an API token with D1 edit permission."""

    def __init__(
        self,
        account_id: str,
        database_id: str,
        api_token: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._url = f"/client/v4/accounts/{account_id}/d1/database/{database_id}/query"
        self._client = httpx.Client(
            base_url=CF_API,
            headers={"Authorization": f"Bearer {api_token}"},
            timeout=15,
            transport=transport,
        )

    def _query(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        payload = {"sql": sql, "params": params or []}
        resp = None
        for attempt in range(D1_RETRIES):
            try:
                resp = self._client.post(self._url, json=payload)
            except httpx.TransportError:
                if attempt == D1_RETRIES - 1:
                    raise
                time.sleep(0.5 * (attempt + 1))
                continue
            if resp.status_code < 500 and resp.status_code != 429:
                break
            time.sleep(0.5 * (attempt + 1))
        try:
            data = resp.json()
        except ValueError:
            raise RuntimeError(f"D1 query failed: HTTP {resp.status_code}") from None
        if not data.get("success"):
            msgs = "; ".join(e.get("message", "?") for e in data.get("errors", []))
            raise RuntimeError(f"D1 query failed: {msgs or resp.status_code}")
        result = data.get("result") or [{}]
        return result[0].get("results") or []

    def migrate(self) -> None:
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                self._query(stmt.strip())

    def save(self, job: Job) -> None:
        view = job.public_view()
        updated = view["history"][-1]["at"] if view["history"] else view["created_at"]
        self._query(
            "INSERT INTO jobs (id, created_at, updated_at, source, state, attempts, view) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET updated_at=excluded.updated_at, state=excluded.state, "
            "attempts=excluded.attempts, view=excluded.view",
            [view["id"], view["created_at"], updated, view["source"], view["state"], view["attempts"], json.dumps(view)],
        )

    def get(self, job_id: str) -> dict[str, Any] | None:
        rows = self._query("SELECT id, view FROM jobs WHERE id = ?", [job_id])
        return json.loads(rows[0]["view"]) if rows else None

    def list_recent(self, limit: int = 30) -> list[dict[str, Any]]:
        rows = self._query("SELECT id, view FROM jobs ORDER BY created_at DESC LIMIT ?", [int(limit)])
        return [json.loads(r["view"]) for r in rows]

    def stats(self) -> dict[str, Any]:
        return compute_stats(self.list_recent(500))


class ResilientStore:
    """D1 with a memory copy: a D1 outage or bad token never breaks the site.

    Every save lands in memory first, then D1. Reads come from D1 and fall back to memory.
    `last_error` holds the latest D1 error (Cloudflare's message, never the token) for /api/config.
    """

    def __init__(self, primary: D1Store, fallback: MemoryStore | None = None) -> None:
        self.primary = primary
        self.fallback = fallback or MemoryStore()
        self.last_error: str | None = None
        self.ok_once = False

    def _try(self, op, fallback_op):
        try:
            result = op()
        except Exception as exc:  # network, auth or SQL error: degrade to memory
            self.last_error = f"{type(exc).__name__}: {str(exc)[:200]}"
            return fallback_op()
        self.last_error = None
        self.ok_once = True
        return result

    @property
    def status(self) -> str:
        if self.last_error:
            return f"d1 error, using memory ({self.last_error})"
        return "d1" if self.ok_once else "d1 (not used yet)"

    def migrate(self) -> None:
        self._try(self.primary.migrate, lambda: None)

    def save(self, job: Job) -> None:
        self.fallback.save(job)
        self._try(lambda: self.primary.save(job), lambda: None)

    def get(self, job_id: str) -> dict[str, Any] | None:
        found = self._try(lambda: self.primary.get(job_id), lambda: None)
        return found or self.fallback.get(job_id)

    def list_recent(self, limit: int = 30) -> list[dict[str, Any]]:
        return self._try(lambda: self.primary.list_recent(limit), lambda: self.fallback.list_recent(limit))

    def stats(self) -> dict[str, Any]:
        return compute_stats(self.list_recent(500))
