import json

import httpx
import pytest

from core.realtime import SupabaseBroadcaster
from core.states import Job, JobState
from core.store import D1Store, MemoryStore


def _done_job(demo=True):
    job = Job.new(question="q", session_id="s", sender="agent1qsecret", demo=demo)
    job.advance(JobState.SANDBOX_STARTING) if demo else None
    return job


def test_memory_store_roundtrip_and_newest_first():
    store = MemoryStore()
    a, b = _done_job(), _done_job()
    store.save(a)
    store.save(b)
    assert store.get(a.id)["id"] == a.id
    assert [v["id"] for v in store.list_recent(10)] == [b.id, a.id]
    assert store.get("nope") is None


def test_stats_counts_done_and_self_fixes():
    store = MemoryStore()
    j = _done_job()
    j.advance(JobState.RUNNING)
    j.advance(JobState.FIXING)
    j.advance(JobState.RUNNING)
    j.advance(JobState.REPORTING)
    j.advance(JobState.DONE)
    store.save(j)
    s = store.stats()
    assert s["jobs_total"] == 1
    assert s["jobs_done"] == 1
    assert s["self_fixes"] == 1
    assert s["sandboxes_started"] == 1


class RecordingTransport(httpx.MockTransport):
    def __init__(self, responder):
        self.requests = []

        def handler(request):
            self.requests.append(request)
            return responder(request)

        super().__init__(handler)


def test_d1_store_sends_parameterised_upsert_and_never_private_data():
    transport = RecordingTransport(lambda r: httpx.Response(200, json={"success": True, "result": [{"results": []}]}))
    store = D1Store(account_id="acc", database_id="db", api_token="tok", transport=transport)
    job = Job.new(question="secret q", session_id="s", sender="agent1qsecret")
    store.save(job)

    req = transport.requests[-1]
    assert req.url.path == "/client/v4/accounts/acc/d1/database/db/query"
    assert req.headers["authorization"] == "Bearer tok"
    body = json.loads(req.content)
    assert "INSERT INTO jobs" in body["sql"] and "ON CONFLICT(id)" in body["sql"]
    assert "?" in body["sql"] and job.id in body["params"]
    assert "agent1qsecret" not in req.content.decode()
    assert "secret q" not in req.content.decode()


def test_d1_store_reads_rows():
    view = {"id": "abc", "state": "done", "history": [], "attempts": 1}
    rows = [{"id": "abc", "view": json.dumps(view)}]
    transport = RecordingTransport(lambda r: httpx.Response(200, json={"success": True, "result": [{"results": rows}]}))
    store = D1Store(account_id="acc", database_id="db", api_token="tok", transport=transport)
    assert store.get("abc") == view
    assert store.list_recent(5) == [view]


def test_d1_store_raises_on_api_error():
    transport = RecordingTransport(lambda r: httpx.Response(200, json={"success": False, "errors": [{"message": "bad"}]}))
    store = D1Store(account_id="acc", database_id="db", api_token="tok", transport=transport)
    with pytest.raises(RuntimeError, match="bad"):
        store.get("x")


def test_supabase_broadcast_posts_job_view():
    transport = RecordingTransport(lambda r: httpx.Response(202))
    b = SupabaseBroadcaster(url="https://p.supabase.co", service_key="svc", channel="datadesk-jobs", transport=transport)
    b.publish({"id": "abc", "state": "running"})
    req = transport.requests[-1]
    assert str(req.url) == "https://p.supabase.co/realtime/v1/api/broadcast"
    assert req.headers["apikey"] == "svc"
    msg = json.loads(req.content)["messages"][0]
    assert msg == {"topic": "datadesk-jobs", "event": "job", "payload": {"id": "abc", "state": "running"}}


def test_supabase_broadcast_failure_is_swallowed():
    def boom(r):
        raise httpx.ConnectError("down")

    b = SupabaseBroadcaster(url="https://p.supabase.co", service_key="k", channel="c", transport=RecordingTransport(boom))
    b.publish({"id": "x"})  # must not raise: live updates are best-effort


def test_resilient_store_falls_back_to_memory_and_reports_error():
    import httpx
    from core.store import D1Store, ResilientStore
    from core.states import Job

    def deny(request):
        return httpx.Response(403, json={"success": False, "errors": [{"message": "Authentication error"}]})

    store = ResilientStore(D1Store("acct", "db", "tok", transport=httpx.MockTransport(deny)))
    job = Job.new("q", "s1", "web-user")
    if job is None:
        return
    store.save(job)
    assert store.get(job.id)["id"] == job.id
    assert store.list_recent()[0]["id"] == job.id
    assert "Authentication error" in store.status
    assert "tok" not in store.status
