"""DataDesk web server: Console UI + JSON API + (optionally) the Fetch.ai agent, in one process.

Run locally:  make run   (http://localhost:8000)
"""

from __future__ import annotations

import asyncio
import csv
import json
import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core import config
from core.charts import ChartStore, MemoryCharts, R2Charts
from core.job_runner import JobRunner, Limits
from core.local_sandbox import LocalSandbox
from core.planner import AsiPlanner, OfflinePlanner
from core.realtime import Broadcaster, NullBroadcaster, SupabaseBroadcaster
from core.states import Job
from core.store import D1Store, JobStore, MemoryStore

log = logging.getLogger("datadesk")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATASETS = ROOT / "datasets"
BOOK = ROOT.parent / "docs" / "book"

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
RATE_LIMIT = 3  # demo jobs per IP per window
RATE_WINDOW_S = 600


class DemoJobIn(BaseModel):
    dataset: str
    question: str = Field(min_length=3, max_length=300)


class Hub:
    """Live jobs in memory + persistence + fan-out to SSE listeners and Supabase."""

    def __init__(self, store: JobStore, charts: ChartStore, broadcaster: Broadcaster) -> None:
        self.store = store
        self.charts = charts
        self.broadcaster = broadcaster
        self.live: dict[str, Job] = {}
        self.private: set[str] = set()
        self._saved_charts: set[str] = set()
        self._listeners: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def update(self, job: Job) -> None:
        self.live[job.id] = job
        for name, data in list(job.charts.items()):
            key = f"{job.id}/{name}"
            if key in self._saved_charts:
                continue
            try:
                self.charts.put(job.id, name, data)
                self._saved_charts.add(key)
            except Exception:
                log.exception("chart upload failed for %s", key)
        view = job.public_view()
        if job.id not in self.private:  # uploads stay in memory only: never persisted or broadcast
            try:
                self.store.save(job)
            except Exception:
                log.exception("store save failed for %s", job.id)
            self.broadcaster.publish(view)
        if self._loop:
            for q in list(self._listeners.get(job.id, ())):
                self._loop.call_soon_threadsafe(q.put_nowait, view)

    def view(self, job_id: str) -> dict[str, Any] | None:
        job = self.live.get(job_id)
        return job.public_view() if job else None

    def subscribe(self, job_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._listeners[job_id].add(q)
        return q

    def unsubscribe(self, job_id: str, q: asyncio.Queue) -> None:
        self._listeners[job_id].discard(q)


def load_catalog(directory: Path | None = None) -> list[dict[str, Any]]:
    directory = directory or DATASETS
    path = directory / "catalog.json"
    if not path.exists():
        return []
    out = []
    for entry in json.loads(path.read_text()):
        f = directory / entry["file"]
        if not f.exists():
            continue
        with f.open(newline="") as fh:
            reader = csv.DictReader(fh)
            preview = [row for _, row in zip(range(5), reader)]
            rows = len(preview) + sum(1 for _ in reader)
        out.append({**entry, "rows": rows, "columns": list(preview[0].keys()) if preview else [], "preview": preview})
    return out


def build_app(settings: config.Settings | None = None, runner_override: JobRunner | None = None) -> FastAPI:
    settings = settings or config.load()
    if settings.is_production and not settings.luxor_api_key:
        raise RuntimeError("Production requires LUXOR_API_KEY: LLM code must only run in Luxor sandboxes.")

    store: JobStore = (
        D1Store(settings.cf_account_id, settings.d1_database_id, settings.cf_api_token) if settings.use_d1 else MemoryStore()
    )
    charts: ChartStore = (
        R2Charts(settings.cf_account_id, settings.r2_bucket, settings.r2_access_key_id, settings.r2_secret_access_key)
        if settings.use_r2
        else MemoryCharts()
    )
    broadcaster: Broadcaster = (
        SupabaseBroadcaster(settings.supabase_url, settings.supabase_service_key, settings.realtime_channel)
        if settings.use_supabase
        else NullBroadcaster()
    )
    hub = Hub(store, charts, broadcaster)
    planner = AsiPlanner(settings.asi1_api_key, settings.asi1_model, timeout_s=settings.llm_timeout_s) if settings.asi1_api_key else OfflinePlanner()

    pool = None
    if settings.luxor_api_key:
        from core.pool import WarmPool
        from core.sandbox import LuxorSandbox

        # One pre-booted VM (pandas ready) so ASI:One jobs finish well inside 20s. Still single-use.
        pool = WarmPool(LuxorSandbox, size=settings.warm_sandboxes)

    def sandbox_factory():
        return pool.take() if pool else LocalSandbox()

    runner = runner_override or JobRunner(planner, sandbox_factory, Limits(), on_update=hub.update)
    if runner_override:
        runner.on_update = hub.update
    catalog = load_catalog()
    hits: dict[str, deque] = defaultdict(deque)
    tasks: set[asyncio.Task] = set()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        hub.bind_loop(asyncio.get_running_loop())
        if pool:
            pool.start()
        if isinstance(store, D1Store):
            await asyncio.to_thread(store.migrate)
        agent_task = None
        if settings.agent_enabled and settings.agent_seed:
            from protocols.agent_factory import build_agent

            agent = build_agent(settings, runner, hub, planner)
            app.state.agent_address = agent.address
            agent_task = asyncio.create_task(agent.run_async())
            log.info("Fetch.ai agent started: %s", agent.address)
        yield
        if agent_task:
            agent_task.cancel()
        if pool:
            await asyncio.to_thread(pool.shutdown)

    app = FastAPI(title="DataDesk", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.agent_address = None
    app.state.hub = hub
    app.state.runner = runner
    app.state.tasks = tasks

    def _client_ip(request: Request) -> str:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
        return request.client.host if request.client else "?"

    def _rate_limit(request: Request) -> None:
        q = hits[_client_ip(request)]
        now = time.monotonic()
        while q and now - q[0] > RATE_WINDOW_S:
            q.popleft()
        if len(q) >= RATE_LIMIT:
            raise HTTPException(429, "You've run 3 sample jobs in 10 minutes. Take a breath, then try again.")
        q.append(now)

    def _start(job: Job, name: str, data: bytes) -> None:
        job.runtime = settings.runtime
        hub.update(job)
        task = asyncio.create_task(runner.run(job, name, data))
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config")
    async def get_config() -> dict[str, Any]:
        addr = app.state.agent_address
        return {
            "runtime": settings.runtime,
            "planner": planner.name,
            "agent_address": addr,
            "asi1_chat_url": f"https://asi1.ai/ai/{addr}" if addr else None,
            "price": f"{settings.price_fet} FET",
            "limits": {"max_attempts": 3, "run_timeout_s": 60, "max_file_mb": 20, "upload_mb": 2},
            "realtime": {
                "supabase_url": settings.supabase_url if settings.supabase_anon_key else None,
                "anon_key": settings.supabase_anon_key,
                "channel": settings.realtime_channel,
            },
        }

    @app.get("/api/datasets")
    async def datasets() -> list[dict[str, Any]]:
        return catalog

    @app.post("/api/demo-jobs", status_code=201)
    async def demo_job(body: DemoJobIn, request: Request) -> dict[str, str]:
        entry = next((d for d in catalog if d["id"] == body.dataset), None)
        if not entry:
            raise HTTPException(400, "Unknown dataset.")
        _rate_limit(request)
        job = Job.new(question=body.question.strip(), session_id="console", sender="console", demo=True)
        job.dataset = entry["id"]
        _start(job, entry["file"], (DATASETS / entry["file"]).read_bytes())
        return {"id": job.id}

    @app.post("/api/demo-jobs/upload", status_code=201)
    async def upload_job(request: Request, file: UploadFile = File(...), question: str = Form(...)) -> dict[str, str]:
        question = question.strip()
        if not 3 <= len(question) <= 300:
            raise HTTPException(400, "Question must be 3 to 300 characters.")
        name = (file.filename or "").lower()
        if not name.endswith((".csv", ".tsv")):
            raise HTTPException(400, "Only .csv or .tsv files.")
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "File is larger than 2 MB.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(400, "File must be UTF-8 text.") from None
        _rate_limit(request)
        job = Job.new(question=question, session_id="upload", sender="upload", demo=True)
        job.dataset = "upload"
        hub.private.add(job.id)
        _start(job, "upload" + Path(name).suffix, data)
        return {"id": job.id}

    @app.get("/api/jobs")
    async def jobs() -> dict[str, Any]:
        views = await asyncio.to_thread(store.list_recent, 40)
        public = [v for v in views if v["id"] not in hub.private and v.get("dataset") != "upload"]
        return {"jobs": public[:30]}

    async def _view(job_id: str) -> dict[str, Any] | None:
        return hub.view(job_id) or await asyncio.to_thread(store.get, job_id)

    @app.get("/api/jobs/{job_id}")
    async def job(job_id: str) -> dict[str, Any]:
        view = await _view(job_id)
        if not view:
            raise HTTPException(404, "Job not found.")
        return view

    @app.get("/api/jobs/{job_id}/events")
    async def job_events(job_id: str, request: Request) -> StreamingResponse:
        first = await _view(job_id)
        if not first:
            raise HTTPException(404, "Job not found.")

        async def stream():
            q = hub.subscribe(job_id)
            try:
                view = hub.view(job_id) or first
                yield f"event: job\ndata: {json.dumps(view)}\n\n"
                while not view.get("terminal"):
                    if await request.is_disconnected():
                        return
                    try:
                        view = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"event: job\ndata: {json.dumps(view)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keep-alive\n\n"
            finally:
                hub.unsubscribe(job_id, q)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/jobs/{job_id}/charts/{name}")
    async def chart(job_id: str, name: str) -> Response:
        # Job ids are random (48 bits), so a chart URL works like an unlisted link.
        view = await _view(job_id)
        if not view:
            raise HTTPException(404, "Chart not found.")
        try:
            data = await asyncio.to_thread(charts.get, job_id, name)
        except ValueError:
            raise HTTPException(400, "Bad chart name.") from None
        if not data:
            raise HTTPException(404, "Chart not found.")
        return Response(data, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/api/stats")
    async def stats() -> dict[str, Any]:
        return await asyncio.to_thread(store.stats)

    @app.get("/job/{job_id}")
    async def job_page(job_id: str) -> Response:
        index = STATIC / "index.html"
        if not index.exists():
            raise HTTPException(404, "Console not built yet.")
        return FileResponse(index)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        return resp

    if BOOK.exists():
        app.mount("/book", StaticFiles(directory=BOOK, html=True), name="book")
    if STATIC.exists():
        app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    else:

        @app.get("/")
        async def root() -> JSONResponse:
            return JSONResponse({"status": "ok", "detail": "Console UI not built yet."})

    return app


app = build_app()
