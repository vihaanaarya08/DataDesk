# DataDesk

**Hire a data analyst in ASI:One. It gets its own computer, runs the real numbers, and shows its work.**

DataDesk is a [Fetch.ai](https://fetch.ai) agent you hire in **ASI:One**. For every job it opens a fresh, single-use
**Luxor** Linux microVM, writes and runs Python (pandas + matplotlib), fixes its own errors, and sends back a
plain-English report with charts. The **DataDesk Console** is the public live site where anyone can run a sample job
and watch the agent work: the state machine, the code, the sandbox output, the self-fix, the charts and the report.

Built for Merry Shipmas: **Fetch.ai "Get your agent hired"** + **Luxor "Give your agent a computer"** + **Shelled AI**.

## How it works

```
ASI:One user ──Chat Protocol──► Agentverse mailbox ──► DataDesk agent (uAgents)
Console visitor ──HTTPS──► FastAPI (same process) ─┐
                                                   ▼
                    job_runner: plan → write code → run in Luxor VM → fix (≤3 tries) → report
                                   │                  │
                          ASI:One LLM (asi1-mini)   Luxor sandbox (luxor-ai SDK), always closed
                                                   ▼
             Cloudflare D1 (job records) · Cloudflare R2 (charts) · Supabase Realtime (live Console)
```

- Every ASI:One message is acknowledged immediately; jobs run under a 15-second guard. If a job runs longer, the agent
  replies with a live link and sends the report as soon as it's done.
- LLM-written code **only** runs inside Luxor VMs. Production refuses to start without `LUXOR_API_KEY`.
- Only a job's public view is stored. ASI:One users' questions, data and code are never written to the database.

Read **[the DataDesk book](docs/book/DataDesk-Book.pdf)** for the full tour, and [docs/API.md](docs/API.md) for the API.

## Run locally

```bash
make install
cp .env.example .env      # add AGENT_SEED, LUXOR_API_KEY, ASI1_API_KEY as you get them
make run                  # http://localhost:8000
make test
```

Without keys it runs in **local-dev** mode: the built-in analysis scripts run in a local subprocess and the Console shows
a "Local dev mode, not Luxor" badge.

## Deploy (Render)

1. Push this repo to GitHub.
2. In Render: **New → Blueprint**, pick the repo (it reads `render.yaml`).
3. Fill in the secret env vars (`AGENT_SEED`, `LUXOR_API_KEY`, `PUBLIC_URL`, ...).
4. Open the agent's inspector link from the logs and click **Connect → Mailbox** on Agentverse.

## Repo map

| Path | What it does |
|---|---|
| `core/states.py` | Job state machine (12 states) and the public view |
| `core/job_runner.py` | The analysis loop with retries, limits and cleanup |
| `core/sandbox.py` | Luxor microVM wrapper |
| `core/planner.py` | ASI:One LLM prompts (and the offline planner) |
| `core/store.py`, `core/charts.py`, `core/realtime.py` | Cloudflare D1, R2 and Supabase Realtime |
| `protocols/agent_factory.py` | Fetch.ai uAgent: chat protocol, SLA guard, telemetry |
| `web/app.py` | FastAPI: Console, JSON API, SSE, and starts the agent |
| `web/static/` | The Console UI |
| `web/datasets/` | Sample datasets with planted stories |
| `shelled/SPEC.md` | Spec for the Shelled AI companion slice |

`protocols/fetch_users_ping.py` is copied from [nerdconf/shipmas-starter](https://github.com/nerdconf/shipmas-starter) (MIT).
