import threading
import time

from core.pool import WarmPool


class Box:
    made = 0
    lock = threading.Lock()

    def __init__(self, delay=0.0):
        time.sleep(delay)
        with Box.lock:
            Box.made += 1
            self.n = Box.made
        self.closed = False

    def close(self):
        self.closed = True


def _wait(cond, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_take_returns_prewarmed_instantly_and_refills():
    pool = WarmPool(lambda: Box(delay=0.05), size=1)
    pool.start()
    assert _wait(lambda: pool.ready_count == 1)
    t0 = time.monotonic()
    box = pool.take()
    assert time.monotonic() - t0 < 0.03  # no creation wait
    assert _wait(lambda: pool.ready_count == 1)  # refilled in background
    assert pool.take() is not box  # single-use: never handed out twice
    pool.shutdown()


def test_take_creates_on_demand_when_empty():
    pool = WarmPool(lambda: Box(), size=0)
    box = pool.take()
    assert isinstance(box, Box)


def test_stale_sandboxes_are_closed_and_replaced():
    pool = WarmPool(lambda: Box(), size=1, max_idle_s=0.05)
    pool.start()
    assert _wait(lambda: pool.ready_count == 1)
    first = pool._ready[0][1]
    time.sleep(0.08)
    fresh = pool.take()
    assert first.closed and fresh is not first
    pool.shutdown()


def test_factory_errors_do_not_crash_and_take_still_works():
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("capacity")
        return Box()

    pool = WarmPool(flaky, size=1)
    pool.start()
    assert isinstance(pool.take(), Box)
    pool.shutdown()


def test_shutdown_closes_ready_sandboxes():
    pool = WarmPool(lambda: Box(), size=2)
    pool.start()
    assert _wait(lambda: pool.ready_count == 2)
    boxes = [b for _, b in pool._ready]
    pool.shutdown()
    assert all(b.closed for b in boxes)


def test_refresher_replaces_stale_without_a_take():
    pool = WarmPool(lambda: Box(), size=1, max_idle_s=0.05)
    pool.start(refresh_every_s=0.03)
    assert _wait(lambda: pool.ready_count == 1)
    first = pool._ready[0][1]
    assert _wait(lambda: first.closed and pool.ready_count == 1)
    pool.shutdown()
