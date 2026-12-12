# DataDesk Console API contract

One Python process (`web/app.py`, FastAPI) serves:
- the **Console UI** (static files in `web/static/`, served at `/`),
- the **JSON API** below,
- and starts the **Fetch.ai uAgent** in the background (ASI:One chats → jobs in the same store).

All responses are JSON unless noted. No auth for read endpoints. No login wall.

## Types

### JobView (from `core/states.py: Job.public_view()`)
```json
{
  "id": "a1b2c3d4e5f6",
  "demo": true,
  "source": "console",            // "console" (demo button) | "asi1" (hired in ASI:One)
  "state": "running",             // see states below
  "terminal": false,              // true for done / failed / refunded / cancelled
  "attempts": 1,
  "created_at": "2026-12-12T10:00:00+00:00",
  "history": [ {"state": "received", "at": "...", "note": ""}, {"state": "running", "at": "...", "note": "attempt 1"} ],
  "chart_names": ["revenue_by_month.png"],
  "sandbox_id": "sbx_123",         // Luxor VM id ("" in local dev)
  "runtime": "luxor",              // "luxor" | "local-dev"
  // only when demo == true (ASI:One jobs keep user data private):
  "question": "Why did revenue drop in March?",
  "dataset": "sales",
  "code": "import pandas as pd ...",
  "stdout": "...",
  "last_error": "KeyError: 'date'",
  "report": "Markdown report text"
}
```

### States (in order)
`received → quoted → awaiting_payment → paid → sandbox_starting → running ⇄ fixing → reporting → done`
Side exits: `failed` (from any non-terminal), `refunded` (from failed, only if paid), `cancelled`.
Demo jobs skip `quoted/awaiting_payment/paid` (they are free).

## Endpoints

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/health` | – | `{"status":"ok"}` |
| GET | `/api/config` | – | `{"runtime":"luxor"\|"local-dev","planner":"asi1"\|"offline","agent_address":"agent1q…"\|null,"asi1_chat_url":"https://asi1.ai/…"\|null,"price":"0.5 FET","limits":{"max_attempts":3,"run_timeout_s":60,"max_file_mb":20}}` |
| GET | `/api/datasets` | – | `[{"id":"sales","name":"Retail sales 2026","description":"…","rows":1440,"columns":["date","region",…],"preview":[{…},{…}],"suggested_questions":["Why did revenue drop in March?", …]}]` |
| POST | `/api/demo-jobs` | `{"dataset":"sales","question":"…"}` | `201 {"id":"…"}` · `429 {"detail":"…"}` when rate-limited (3 per IP per 10 min) · `400` bad dataset/question (question 3–300 chars) |
| GET | `/api/jobs` | – | `{"jobs":[JobView…]}` newest first, max 30 |
| GET | `/api/jobs/{id}` | – | `JobView` · `404` |
| GET | `/api/jobs/{id}/events` | – | **Server-Sent Events**: an `event: job` with `data: JobView` on every state change; stream closes after terminal state. |
| GET | `/api/jobs/{id}/charts/{name}` | – | `image/png` (demo jobs only) |
| GET | `/api/stats` | – | `{"jobs_total":12,"jobs_done":10,"sandboxes_started":12,"self_fixes":4,"avg_seconds":18.2}` |

## Runtime modes (shown honestly in the UI)
- **luxor**: `LUXOR_API_KEY` set → every job runs in a fresh Luxor microVM.
- **local-dev**: no key → jobs run in a local subprocess. The UI must show a visible "Local dev mode, not Luxor" badge. Never presented as Luxor.
- **planner asi1** (`ASI1_API_KEY` set) vs **offline** (built-in analysis scripts for the sample datasets only, for local previews).
