"""DataDesk web server: Console UI + JSON API + (optionally) the Fetch.ai agent, in one process.

Run locally:  make run   (http://localhost:8000)
"""

from __future__ import annotations

import asyncio
import csv
import json
import secrets
import sys
import logging
import time
from collections import OrderedDict, defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi.middleware.cors import CORSMiddleware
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
from core.states import Job, JobState
from core.store import D1Store, JobStore, MemoryStore, ResilientStore

log = logging.getLogger("datadesk")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DATASETS = ROOT / "datasets"
BOOK = ROOT.parent / "docs" / "book"
INSPECTOR = ROOT / "inspector"  # Shelled-built Job Inspector (static Vite build)

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
RATE_LIMIT = 3  # demo jobs per IP per window
RATE_WINDOW_S = 600
AGENT_DESCRIPTION = "AI data analyst with its own computer: send a question and a CSV, it runs Python in a fresh Luxor VM, fixes its own errors and returns a report with charts. First job free."
KEEP_AWAKE_EVERY_S = 600  # 10 min, under the free plan's ~15 min idle limit
CSP = (
    "default-src 'self'; script-src 'self' https://esm.sh; "
    "connect-src 'self' https://*.supabase.co wss://*.supabase.co https://esm.sh; img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
)


class DemoJobIn(BaseModel):
    dataset: str
    question: str = Field(min_length=3, max_length=300)


class Hub:
    """Live jobs in memory + persistence + fan-out to SSE listeners and Supabase.

    update() runs on the event loop and never does network I/O itself: remote writes (D1, R2,
    Supabase) go through one background worker, which also keeps each job's writes in order.
    """

    MAX_LIVE = 200

    def __init__(self, store: JobStore, charts: ChartStore, broadcaster: Broadcaster) -> None:
        self.store = store
        self.charts = charts
        self.private_charts = MemoryCharts(max_items=100)  # uploads: memory only, never R2
        self.broadcaster = broadcaster
        self.live: OrderedDict[str, Job] = OrderedDict()
        self.private: set[str] = set()
        self._saved_charts: set[str] = set()
        self._listeners: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._queue: asyncio.Queue | None = None
        self._remote = not isinstance(store, MemoryStore) or not isinstance(charts, MemoryCharts) or not isinstance(
            broadcaster, NullBroadcaster
        )

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self._queue = asyncio.Queue()

    async def worker(self) -> None:
        assert self._queue is not None
        while True:
            item = await self._queue.get()
            try:
                await asyncio.to_thread(self._persist, *item)
            except Exception:
                log.exception("persist failed")

    def _persist(self, job: Job, view: dict[str, Any], charts: dict[str, bytes]) -> None:
        private = job.id in self.private
        target = self.private_charts if private else self.charts
        for name, data in charts.items():
            key = f"{job.id}/{name}"
            if key in self._saved_charts or not data:
                continue
            try:
                target.put(job.id, name, data)
                self._saved_charts.add(key)
            except Exception:
                log.exception("chart upload failed for %s", key)
        if private:
            return
        try:
            self.store.save(job)
        except Exception:
            log.exception("store save failed for %s", job.id)
        self.broadcaster.publish(view)

    def update(self, job: Job) -> None:
        self.live[job.id] = job
        self.live.move_to_end(job.id)
        view = job.public_view()
        charts = {n: d for n, d in job.charts.items() if f"{job.id}/{n}" not in self._saved_charts}
        if self._remote and self._queue is not None:
            self._queue.put_nowait((job, view, charts))
        else:
            self._persist(job, view, charts)
        if self._loop:
            for q in list(self._listeners.get(job.id, ())):
                self._loop.call_soon_threadsafe(q.put_nowait, view)
        self._evict()

    def _evict(self) -> None:
        while len(self.live) > self.MAX_LIVE:
            oldest = next((jid for jid, j in self.live.items() if j.is_terminal or j.state is JobState.FAILED), None)
            if oldest is None:
                return
            self.live.pop(oldest)
            self.private.discard(oldest)

    def job(self, job_id: str) -> Job | None:
        return self.live.get(job_id)

    def view(self, job_id: str) -> dict[str, Any] | None:
        job = self.live.get(job_id)
        return job.public_view() if job else None

    def subscribe(self, job_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._listeners[job_id].add(q)
        return q

    def unsubscribe(self, job_id: str, q: asyncio.Queue) -> None:
        listeners = self._listeners.get(job_id)
        if listeners is not None:
            listeners.discard(q)
            if not listeners:
                self._listeners.pop(job_id, None)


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
    if settings.env != "development" and not settings.luxor_api_key:
        raise RuntimeError("Outside development, LUXOR_API_KEY is required: analysis code must only run in Luxor sandboxes.")

    store: JobStore = (
        ResilientStore(D1Store(settings.cf_account_id, settings.d1_database_id, settings.cf_api_token))
        if settings.use_d1
        else MemoryStore()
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
        if not pool:
            return LocalSandbox()
        try:
            return pool.take()
        except Exception:
            # Keep the product usable if Luxor is down: run locally, clearly labelled on the job.
            log.exception("Luxor sandbox unavailable; falling back to local runner")
            exc = sys.exc_info()[1]
            app.state.luxor_error = f"{type(exc).__name__}: {str(exc)[:240]}"
            fallback = LocalSandbox()
            fallback.runtime = "local (Luxor unavailable)"
            return fallback

    runner = runner_override or JobRunner(planner, sandbox_factory, Limits(), on_update=hub.update)
    if runner_override:
        runner.on_update = hub.update
    catalog = load_catalog()
    hits: dict[str, deque] = defaultdict(deque)
    tasks: set[asyncio.Task] = set()

    async def _keep_awake() -> None:
        """Free hosting sleeps after ~15 idle minutes, and a sleeping agent can't answer ASI:One.
        Ping our own public URL so the platform sees traffic."""
        url = settings.public_url.rstrip("/") + "/api/health"
        async with httpx.AsyncClient(timeout=20) as client:
            while True:
                await asyncio.sleep(KEEP_AWAKE_EVERY_S)
                try:
                    await client.get(url)
                except httpx.HTTPError as exc:
                    log.warning("keep-awake ping failed: %s", type(exc).__name__)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        hub.bind_loop(asyncio.get_running_loop())
        worker = asyncio.create_task(hub.worker())
        keep_awake = asyncio.create_task(_keep_awake()) if settings.public_url and settings.is_production else None
        agent_task = None
        try:
            if pool:
                pool.start()
            if isinstance(store, ResilientStore):
                try:
                    await asyncio.to_thread(store.migrate)
                except Exception:
                    log.exception("D1 migrate failed; continuing (tables may already exist)")
            if not settings.agent_enabled:
                app.state.agent_status = "disabled (DATADESK_AGENT=0)"
            elif not settings.agent_seed:
                app.state.agent_status = "disabled (AGENT_SEED is not set)"
            else:
                try:
                    agent_task = _start_agent(app)
                except Exception as exc:
                    log.exception("Fetch.ai agent failed to start")
                    app.state.agent_status = f"failed to start ({type(exc).__name__}: {str(exc)[:200]})"
            yield
        finally:
            for t in (agent_task, worker, keep_awake):
                if t:
                    t.cancel()
            await asyncio.gather(*(t for t in (agent_task, worker, keep_awake) if t), return_exceptions=True)
            if pool:
                await asyncio.to_thread(pool.shutdown)

    def _attach_profile(agent) -> None:
        """Profile shown on Agentverse and used by ASI:One to find the agent."""
        readme = ROOT.parent / "docs" / "AGENTVERSE_README.md"
        if readme.exists() and not getattr(agent, "_readme", None):
            agent._readme = readme.read_text(encoding="utf-8")
        if not getattr(agent, "_description", None):
            agent._description = AGENT_DESCRIPTION

    async def _register_in_agentverse(agent) -> None:
        """A hosted agent can't use the local inspector, so it connects its own Agentverse mailbox,
        the same calls the inspector's Connect button makes, using AGENTVERSE_API_KEY."""
        from uagents.mailbox import register_in_agentverse
        from uagents_core.registration import AgentverseConnectRequest, RegistrationRequest

        await asyncio.sleep(5)  # let the agent finish starting
        try:
            details = RegistrationRequest(
                address=agent.address, name=agent.name, handle=getattr(agent, "_handle", None), url=None,
                profile=agent._build_registration_profile(), endpoints=agent._endpoints,
                protocols=list(agent.protocols.keys()), metadata=agent.metadata,
            )
            result = await register_in_agentverse(
                request=AgentverseConnectRequest(user_token=settings.agentverse_api_key, agent_type="mailbox"),
                identity=agent._identity, prefix=agent._prefix, agentverse=agent._agentverse, agent_details=details,
            )
            app.state.agentverse_status = "connected" if result.success else f"not connected: {str(result.detail)[:200]}"
        except Exception as exc:
            log.exception("Agentverse registration failed")
            app.state.agentverse_status = f"not connected: {type(exc).__name__}: {str(exc)[:200]}"

    def _start_agent(app: FastAPI) -> asyncio.Task | None:
        import socket

        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", settings.agent_port)) == 0:
                log.error("agent port %s is busy; agent disabled (web app keeps running)", settings.agent_port)
                app.state.agent_status = "disabled (agent port busy)"
                return None
        from protocols.agent_factory import build_agent

        agent = build_agent(settings, runner, hub, planner, tasks)
        app.state.agent_address = agent.address
        app.state.agent_wallet = str(agent.wallet.address())
        log.info("agent %s wallet %s (fund it with testnet FET so refunds can pay gas)", agent.address, app.state.agent_wallet)

        async def supervised() -> None:
            try:
                await agent.run_async()
            except (Exception, SystemExit) as exc:  # uagents' server can sys.exit on bind errors: never kill the web app
                log.exception("Fetch.ai agent stopped")
                app.state.agent_status = f"stopped ({type(exc).__name__}: {str(exc)[:200]})"
            finally:
                app.state.agent_address = None

        _attach_profile(agent)
        if settings.agentverse_api_key:
            tasks.add(asyncio.create_task(_register_in_agentverse(agent)))
        log.info("Fetch.ai agent starting: %s", agent.address)
        app.state.agent_status = "running"
        return asyncio.create_task(supervised())

    app = FastAPI(title="DataDesk", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    # Read-only CORS so the Job Inspector (built on Shelled) can poll the public jobs feed.
    # GET only, no cookies: /api/jobs carries no private fields.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_credentials=False)
    app.state.agent_address = None
    app.state.agent_wallet = None
    app.state.agent_status = "starting"
    app.state.luxor_error = None
    app.state.agentverse_status = "not configured (set AGENTVERSE_API_KEY)" if not settings.agentverse_api_key else "connecting"
    app.state.hub = hub
    app.state.runner = runner
    app.state.tasks = tasks

    def _client_ip(request: Request) -> str:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:  # Render appends the real client IP last; earlier entries are client-controlled
            return fwd.split(",")[-1].strip()
        return request.client.host if request.client else "?"

    def _rate_limit(request: Request) -> None:
        if runner.busy:
            raise HTTPException(503, "DataDesk is busy with other jobs right now. Try again in a minute.")
        now = time.monotonic()
        if len(hits) > 5000:  # prune idle IPs so the table can't grow forever
            for key in [k for k, v in hits.items() if not v or now - v[-1] > RATE_WINDOW_S]:
                hits.pop(key, None)
        q = hits[_client_ip(request)]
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
            "agent_status": app.state.agent_status,
            "luxor_last_error": app.state.luxor_error,
            "storage": store.status if isinstance(store, ResilientStore) else "memory",
            "agentverse_status": app.state.agentverse_status,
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
    async def chart(job_id: str, name: str, t: str | None = None) -> Response:
        live = hub.job(job_id)
        view = live.public_view() if live else await asyncio.to_thread(store.get, job_id)
        if not view:
            raise HTTPException(404, "Chart not found.")
        if not view.get("demo"):  # ASI:One jobs: only the user's own link (with its secret token) works
            if not live or not t or not secrets.compare_digest(t, live.share_token):
                raise HTTPException(404, "Chart not found.")
        source = hub.private_charts if job_id in hub.private else charts
        try:
            data = await asyncio.to_thread(source.get, job_id, name)
        except ValueError:
            raise HTTPException(400, "Bad chart name.") from None
        if not data:
            raise HTTPException(404, "Chart not found.")
        return Response(data, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})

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
        resp.headers.setdefault("Content-Security-Policy", CSP)
        if settings.env != "development":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return resp

    if (INSPECTOR / "index.html").exists():
        app.mount("/inspector", StaticFiles(directory=INSPECTOR, html=True), name="inspector")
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
