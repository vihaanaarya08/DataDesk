import json
import time

import pytest
from fastapi.testclient import TestClient

from core import config
from core.job_runner import JobRunner, Limits
from core.sandbox import RunResult
from tests.test_job_runner import FakePlanner, FakeSandbox


def _settings(**over):
    base = config.load()
    fields = {f: getattr(base, f) for f in base.__dataclass_fields__}
    fields.update(
        env="development", luxor_api_key=None, asi1_api_key=None, agent_seed=None, agent_enabled=False,
        cf_account_id=None, cf_api_token=None, d1_database_id=None, r2_bucket=None,
        supabase_url=None, supabase_anon_key=None, supabase_service_key=None,
    )
    fields.update(over)
    return config.Settings(**fields)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import web.app as webapp

    ds = tmp_path / "datasets"
    ds.mkdir()
    (ds / "tiny.csv").write_text("a,b\n1,2\n3,4\n")
    (ds / "catalog.json").write_text(json.dumps([{"id": "tiny", "file": "tiny.csv", "name": "Tiny",
                                                   "description": "d", "suggested_questions": ["avg?"]}]))
    monkeypatch.setattr(webapp, "DATASETS", ds)

    def factory():
        return FakeSandbox([RunResult(ok=True, stdout="avg=2", stderr="", charts={"c.png": b"\x89PNG"})])

    runner = JobRunner(FakePlanner(["print(1)"] * 20), factory, Limits())
    app = webapp.build_app(_settings(), runner_override=runner)
    with TestClient(app) as c:
        yield c


def _wait_done(client, job_id):
    for _ in range(100):
        view = client.get(f"/api/jobs/{job_id}").json()
        if view["terminal"]:
            return view
        time.sleep(0.02)
    raise AssertionError("job never finished")


def test_health_and_config(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    cfg = client.get("/api/config").json()
    assert cfg["runtime"] == "local-dev"
    assert cfg["planner"] == "offline"
    assert cfg["price"] == "0.5 FET"
    assert cfg["realtime"]["supabase_url"] is None


def test_datasets_have_preview_and_counts(client):
    [ds] = client.get("/api/datasets").json()
    assert ds["rows"] == 2 and ds["columns"] == ["a", "b"] and len(ds["preview"]) == 2


def test_demo_job_runs_to_done_with_chart(client):
    r = client.post("/api/demo-jobs", json={"dataset": "tiny", "question": "What is the average?"})
    assert r.status_code == 201
    view = _wait_done(client, r.json()["id"])
    assert view["state"] == "done"
    assert view["report"] == "Revenue fell in March."
    assert view["runtime"] == "local-dev"
    png = client.get(f"/api/jobs/{view['id']}/charts/c.png")
    assert png.status_code == 200 and png.headers["content-type"] == "image/png"
    assert client.get("/api/jobs").json()["jobs"][0]["id"] == view["id"]
    assert client.get("/api/stats").json()["jobs_done"] == 1


def test_bad_inputs(client):
    assert client.post("/api/demo-jobs", json={"dataset": "nope", "question": "hello"}).status_code == 400
    assert client.post("/api/demo-jobs", json={"dataset": "tiny", "question": "x"}).status_code == 422
    assert client.get("/api/jobs/missing").status_code == 404
    assert client.get("/api/jobs/missing/charts/a.png").status_code == 404


def test_rate_limit(client):
    for _ in range(3):
        assert client.post("/api/demo-jobs", json={"dataset": "tiny", "question": "avg please"}).status_code == 201
    r = client.post("/api/demo-jobs", json={"dataset": "tiny", "question": "avg please"})
    assert r.status_code == 429


def test_upload_is_private_and_validated(client):
    ok = client.post("/api/demo-jobs/upload", files={"file": ("my.csv", b"x,y\n1,2\n", "text/csv")},
                     data={"question": "Summarise this"})
    assert ok.status_code == 201
    job_id = ok.json()["id"]
    _wait_done(client, job_id)
    assert job_id not in [j["id"] for j in client.get("/api/jobs").json()["jobs"]]
    assert client.get(f"/api/jobs/{job_id}").status_code == 200  # reachable via its own link
    assert client.app.state.hub.store.get(job_id) is None  # never persisted

    bad_type = client.post("/api/demo-jobs/upload", files={"file": ("a.exe", b"MZ", "application/octet-stream")},
                           data={"question": "Summarise this"})
    assert bad_type.status_code == 400
    big = client.post("/api/demo-jobs/upload", files={"file": ("a.csv", b"a" * (2 * 1024 * 1024 + 1), "text/csv")},
                      data={"question": "Summarise this"})
    assert big.status_code == 413


def test_sse_stream_ends_with_terminal_state(client):
    job_id = client.post("/api/demo-jobs", json={"dataset": "tiny", "question": "avg?!"}).json()["id"]
    _wait_done(client, job_id)
    with client.stream("GET", f"/api/jobs/{job_id}/events") as r:
        body = "".join(r.iter_text())
    assert "event: job" in body and '"state": "done"' in body


def test_production_refuses_without_luxor():
    import web.app as webapp

    with pytest.raises(RuntimeError, match="LUXOR_API_KEY"):
        webapp.build_app(_settings(env="production"))


def test_security_headers(client):
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"


def test_luxor_failure_falls_back_to_labelled_local_run(monkeypatch):
    import web.app as webapp

    class BrokenPool:
        def __init__(self, *a, **k): pass
        def start(self, *a, **k): pass
        def shutdown(self): pass
        def take(self): raise RuntimeError("luxor down")

    monkeypatch.setattr("core.pool.WarmPool", BrokenPool)
    settings = _settings()
    settings = settings.__class__(**{**settings.__dict__, "luxor_api_key": "x"})
    from fastapi.testclient import TestClient
    import time
    with TestClient(webapp.build_app(settings)) as client:
        jid = client.post("/api/demo-jobs", json={"dataset": "sales", "question": "Why did revenue drop?"}).json()["id"]
        for _ in range(100):
            job = client.get(f"/api/jobs/{jid}").json()
            if job["terminal"] or job["state"] == "failed":
                break
            time.sleep(0.1)
    assert job["state"] == "done"
    assert job["runtime"] == "local (Luxor unavailable)"


def test_jobs_feed_allows_cross_origin_get_only(client):
    r = client.get("/api/jobs", headers={"Origin": "https://app.shelled.ai"})
    assert r.headers.get("access-control-allow-origin") == "*"
    pre = client.options("/api/jobs", headers={"Origin": "https://x.test", "Access-Control-Request-Method": "POST"})
    assert "POST" not in pre.headers.get("access-control-allow-methods", "")
