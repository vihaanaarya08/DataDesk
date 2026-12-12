"""Warm pool of pre-booted sandboxes so a job starts instantly (Fetch.ai wants results in <20s).

Every sandbox is still single-use: take() hands it out once and the job closes it afterwards.
Idle sandboxes older than max_idle_s are closed and replaced so they never sit around burning credits.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any, Callable

log = logging.getLogger(__name__)


class WarmPool:
    def __init__(self, factory: Callable[[], Any], size: int = 1, max_idle_s: float = 480) -> None:
        self._factory = factory
        self._size = size
        self._max_idle = max_idle_s
        self._ready: deque[tuple[float, Any]] = deque()
        self._lock = threading.Lock()
        self._filling = 0
        self._stopped = False
        self._stop_event = threading.Event()

    @property
    def ready_count(self) -> int:
        with self._lock:
            return len(self._ready)

    def start(self, refresh_every_s: float = 60) -> None:
        self._refill()
        if self._size > 0:
            threading.Thread(target=self._refresher, args=(refresh_every_s,), daemon=True).start()

    def _refresher(self, every: float) -> None:
        """Proactively swap out stale VMs so a quiet period never leaves the next job with a cold start."""
        while not self._stop_event.wait(every):
            stale = []
            with self._lock:
                now = time.monotonic()
                fresh = deque((b, x) for b, x in self._ready if now - b <= self._max_idle)
                stale = [x for b, x in self._ready if now - b > self._max_idle]
                self._ready = fresh
            for box in stale:
                _safe_close(box)
            self._refill()

    def _refill(self) -> None:
        with self._lock:
            if self._stopped:
                return
            need = max(self._size - len(self._ready) - self._filling, 0)
            self._filling += need
        for _ in range(need):
            threading.Thread(target=self._make_one, daemon=True).start()

    def _make_one(self) -> None:
        box = None
        try:
            box = self._factory()
        except Exception:
            log.exception("warm pool: sandbox creation failed")
        with self._lock:
            self._filling -= 1
            if box is not None and not self._stopped:
                self._ready.append((time.monotonic(), box))
                box = None
        if box is not None:  # pool stopped while we were creating
            _safe_close(box)

    def take(self) -> Any:
        stale = []
        chosen = None
        with self._lock:
            now = time.monotonic()
            while self._ready:
                born, box = self._ready.popleft()
                if now - born > self._max_idle:
                    stale.append(box)
                    continue
                chosen = box
                break
        for box in stale:
            _safe_close(box)
        self._refill()
        return chosen if chosen is not None else self._factory()

    def shutdown(self) -> None:
        with self._lock:
            self._stopped = True
            self._stop_event.set()
            boxes = [b for _, b in self._ready]
            self._ready.clear()
        for box in boxes:
            _safe_close(box)


def _safe_close(box: Any) -> None:
    try:
        box.close()
    except Exception:
        log.exception("warm pool: close failed")
