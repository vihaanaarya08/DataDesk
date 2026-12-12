"""Live job updates to the Console via Supabase Realtime broadcast.

Best-effort: a failed broadcast never breaks a job. The Console falls back to SSE or polling.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

import httpx

log = logging.getLogger(__name__)


class Broadcaster(Protocol):
    def publish(self, view: dict[str, Any]) -> None: ...


class NullBroadcaster:
    def publish(self, view: dict[str, Any]) -> None:
        return None


class SupabaseBroadcaster:
    def __init__(
        self,
        url: str,
        service_key: str,
        channel: str = "datadesk-jobs",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.channel = channel
        self._endpoint = f"{url.rstrip('/')}/realtime/v1/api/broadcast"
        self._client = httpx.Client(
            headers={"apikey": service_key, "Authorization": f"Bearer {service_key}"},
            timeout=5,
            transport=transport,
        )

    def publish(self, view: dict[str, Any]) -> None:
        msg = {"messages": [{"topic": self.channel, "event": "job", "payload": view}]}
        try:
            resp = self._client.post(self._endpoint, json=msg)
            if resp.status_code >= 300:
                log.warning("supabase broadcast returned %s", resp.status_code)
        except httpx.HTTPError as exc:
            log.warning("supabase broadcast failed: %s", exc)
