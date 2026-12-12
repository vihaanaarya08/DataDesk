# DataDesk Job Inspector: build spec for app.shelled.ai

## How to use this spec

1. Open **app.shelled.ai**, start a new project, and paste this whole file as the first message. Add: *"Build this exactly. Ask me before changing any data shape."*
2. Build it in the order of **section 9 (Build order)**. After each step, ask Shelled to run the matching acceptance tests in **section 10**.
3. Use the sample data in **section 4.4** first. Only then point it at the live API (`GET /api/jobs`).
4. Keep a scratch note of what you asked, what went well and what broke. Copy it into the **private** submission box at the end (see **section 12**). Do not put it anywhere public.

---

## 1. What we are building

**DataDesk** is an AI data-analyst agent hired in ASI:One. Each job moves through a **12-state machine** (quote, payment, sandbox, run, self-fix, report). The **Job Inspector** is a single-page app that lets a judge or developer:

- load one job (a `JobView` JSON) or the live jobs feed,
- see the **full state graph** with the path this job took highlighted,
- **replay** the job's history step by step with a scrubber,
- **diff** the code between self-fix attempts,
- **filter** the job list,
- spot problems: **invalid transitions, unknown states, jobs stuck for more than 60 seconds**.

It is stateful: it holds loaded jobs, the current selection, the replay cursor, filters and the polling status, and it validates every history against the transition rules.

**Tech:** React + TypeScript, Vite. No backend of its own. Graph as hand-placed SVG (no layout library needed). Diff: any small line-diff library (e.g. `diff`) or a simple LCS. State in one reducer (`useReducer`) or Zustand. Dark theme by default.

## 2. The state machine (source of truth: `core/states.py`)

### 2.1 States (12)
| # | id | label | kind |
|---|---|---|---|
| 1 | `received` | Received | normal |
| 2 | `quoted` | Quoted | normal |
| 3 | `awaiting_payment` | Awaiting payment | normal |
| 4 | `paid` | Paid | normal |
| 5 | `sandbox_starting` | Sandbox starting | normal |
| 6 | `running` | Running | normal |
| 7 | `fixing` | Fixing | normal |
| 8 | `reporting` | Reporting | normal |
| 9 | `done` | Done | terminal (success) |
| 10 | `failed` | Failed | terminal-ish (can still go to `refunded`) |
| 11 | `refunded` | Refunded | terminal |
| 12 | `cancelled` | Cancelled | terminal |

### 2.2 Allowed transitions
```ts
export const TRANSITIONS: Record<State, State[]> = {
  received:         ["quoted", "failed", "cancelled"],
  quoted:           ["awaiting_payment", "cancelled", "failed"],
  awaiting_payment: ["paid", "cancelled", "failed"],
  paid:             ["sandbox_starting", "failed"],
  sandbox_starting: ["running", "failed"],
  running:          ["fixing", "reporting", "failed"],
  fixing:           ["running", "failed"],
  reporting:        ["done", "failed"],
  failed:           ["refunded"],
  done: [], refunded: [], cancelled: [],
};
// Demo jobs (source "console", demo true) are free and may also do:
export const DEMO_EXTRA: Partial<Record<State, State[]>> = { received: ["sandbox_starting"] };
```
Extra rules:
- `failed -> refunded` is valid **only if** the history contains `paid`.
- `terminal` in the JobView is true for `done`, `failed`, `refunded`, `cancelled`.
- Max 3 run attempts: more than 3 `running` entries is a warning ("exceeded attempt limit").

### 2.3 Graph layout (fixed coordinates, left to right)
Main row (y = 0): `received -> quoted -> awaiting_payment -> paid -> sandbox_starting -> running -> reporting -> done`.
`fixing` sits under `running` (y = +1) with two arrows (`running -> fixing`, `fixing -> running`), drawn as a loop.
Bottom row (y = +2): `failed`, `refunded` (arrow `failed -> refunded`), `cancelled`.
Every state with a `failed` or `cancelled` exit gets a thin dashed edge down to it.
The demo shortcut `received -> sandbox_starting` is a curved dashed edge above the main row labelled "demo (free)".

## 3. Screens

### Screen A: Load
Shown when nothing is loaded.
- Title "DataDesk Job Inspector" and one line: "Replay how a DataDesk job moved through its state machine."
- Three ways to load, as cards:
  1. **Paste JSON**: textarea + "Inspect" button. Accepts a single `JobView` or `{"jobs":[JobView...]}`.
  2. **Load a file**: drag and drop or file picker for a `.json` file (max 2 MB).
  3. **Connect to live feed**: input for the base URL (default `http://localhost:8000`), "Connect" button, polls `GET {base}/api/jobs` every 3 s.
- "Try sample jobs" link that loads the four samples in section 4.4.

### Screen B: Inspector (main)
Three-column layout (stacks on narrow screens):
- **Left: Job list** (`JobList`) with `FilterBar` on top.
- **Centre: State graph** (`StateGraph`) above the **Replay scrubber** (`ReplayScrubber`) and the **History timeline** (`HistoryTimeline`).
- **Right: Details panel** (`JobDetails`) with tabs: **Summary**, **Code diff**, **Output**, **Report**, **Issues**.
- Top bar: source indicator ("Pasted JSON" / "File: x.json" / "Live: <url>" with a green/amber/red dot), "Load other data" button, last refresh time.

### Screen C: Code diff (tab inside the Details panel)
- Two dropdowns: "From attempt" and "To attempt" (attempt 1..n). Defaults to the last two.
- Side-by-side diff with line numbers; added lines green, removed red. Toggle "Unified view".
- Above the diff: the error that triggered the fix (the `note` of the `fixing` history entry, or `last_error`).

## 4. Data shapes

### 4.1 Input: `JobView` (per `docs/API.md`)
```ts
type State = "received"|"quoted"|"awaiting_payment"|"paid"|"sandbox_starting"|"running"
           |"fixing"|"reporting"|"done"|"failed"|"refunded"|"cancelled";

interface HistoryEntry { state: string; at: string /* ISO 8601 */; note: string }

interface JobView {
  id: string;
  demo: boolean;
  source: "console" | "asi1";
  state: string;              // string, not State: may be unknown
  terminal: boolean;
  attempts: number;
  created_at: string;
  history: HistoryEntry[];
  chart_names: string[];
  sandbox_id: string;         // "" in local dev
  runtime: "luxor" | "local-dev" | string;
  // only when demo === true:
  question?: string; dataset?: string; code?: string; stdout?: string;
  last_error?: string; report?: string;
  // optional, for the diff view (the API may add this later):
  code_attempts?: string[];   // code of attempt 1..n
}
```
If `code_attempts` is missing, the diff tab shows only the final `code` and the message "Earlier attempts not included in this JobView."

### 4.2 Derived (computed in the app, never sent to a server)
```ts
interface Step { index: number; state: string; at: string; note: string; dtMs: number /* since previous */ }

type IssueKind = "invalid_transition" | "unknown_state" | "stuck" | "attempt_limit"
               | "terminal_mismatch" | "out_of_order_time" | "empty_history";
interface Issue { kind: IssueKind; stepIndex: number | null; message: string; severity: "error" | "warning" }

interface InspectedJob { raw: JobView; steps: Step[]; issues: Issue[]; path: Array<[string, string]> }
```

### 4.3 App state
```ts
interface AppState {
  source: { kind: "none" | "paste" | "file" | "live"; label: string };
  live: { url: string; status: "idle" | "connecting" | "ok" | "error"; lastOkAt?: string; error?: string; failures: number };
  jobs: Record<string, InspectedJob>;  // keyed by id, newest first in the list
  selectedId: string | null;
  cursor: number;                       // replay step index for the selected job
  playing: boolean; speed: 0.5 | 1 | 2 | 4;
  filters: { source: "all" | "console" | "asi1"; state: "all" | State | "unknown";
             runtime: "all" | "luxor" | "local-dev"; issuesOnly: boolean; search: string };
  diff: { from: number; to: number; unified: boolean };
}
```
Persist `filters` and `live.url` in `localStorage`. Nothing else.

### 4.4 Sample jobs (ship these as `samples.json`)
1. **demo-ok**: console demo, path `received -> sandbox_starting -> running -> fixing -> running -> reporting -> done`, attempts 2, runtime `luxor`, with `code_attempts` (attempt 1 calls `df["date"].dt.month` without converting; attempt 2 adds `pd.to_datetime`), `last_error` "AttributeError: Can only use .dt accessor with datetimelike values".
2. **paid-refunded**: asi1 job, `received -> quoted -> awaiting_payment -> paid -> sandbox_starting -> running -> fixing -> running -> fixing -> running -> failed -> refunded`, attempts 3, no private fields.
3. **broken**: history contains `running -> done` (invalid) and a state `"exploded"` (unknown).
4. **stuck**: state `running`, not terminal, last history entry 5 minutes before "now".

## 5. Components

| Component | Props / inputs | Behaviour |
|---|---|---|
| `LoadScreen` | dispatch | Paste / file / live inputs; validates JSON and shows inline errors |
| `TopBar` | source, live status | Source label, status dot, "Load other data", last refresh |
| `FilterBar` | filters | Source, State (incl. "unknown"), Runtime selects; "Issues only" toggle; search by id or question |
| `JobList` | filtered jobs, selectedId | Rows: short id, state badge, source chip, runtime chip, attempts "n/3", duration, issue icon. Click selects. Keyboard up/down |
| `StateGraph` | job, cursor | SVG of all 12 states + all allowed edges. Visited path in accent colour, current step node pulsing, unvisited greyed, invalid edges red dashed, unknown states drawn as an extra red node "?" at the far right |
| `ReplayScrubber` | steps, cursor, playing, speed | Slider 0..n-1, Prev / Play-Pause / Next, speed select, "Step 4 of 9: fixing at 10:00:07 (+3.2 s)" |
| `HistoryTimeline` | steps, issues, cursor | Vertical list of steps with timestamp, delta, note; issue badges; click jumps the cursor |
| `JobDetails` | job | Tabs: Summary (id, source, runtime, sandbox id, created, attempts, charts list, question), Code diff, Output (stdout, monospaced), Report (markdown rendered as text-safe), Issues |
| `CodeDiff` | attempts, from, to, unified | Side-by-side or unified line diff |
| `IssuesPanel` | issues | Grouped by severity, each with "Go to step" |
| `EmptyState` | title, body, action | Shared empty-state component |
| `ErrorBanner` | message, retry | Dismissable banner with Retry |

The graph, scrubber, timeline and details are always in sync with `cursor`: the graph shows state "as of" the cursor (edges after the cursor stay unhighlighted).

## 6. User actions

| Action | Result |
|---|---|
| Paste JSON + Inspect | Parse, validate, add jobs, select the first, cursor at last step |
| Drop a file | Same as paste; reject non-JSON or > 2 MB |
| Connect live | Poll every 3 s; merge by `id` (update existing, add new); keep the selection and cursor; if the selected job gets new steps and the cursor was at the end, follow the end |
| Select a job | Graph, timeline and details switch; cursor = last step |
| Drag scrubber / Prev / Next | Move cursor; graph and timeline update |
| Play | Advance one step per second divided by speed; stops at the end |
| Keyboard | Left/Right = prev/next step, Space = play/pause, Up/Down = previous/next job, `/` = focus search |
| Click a timeline step or "Go to step" | Jump cursor |
| Change filters | List updates; if the selected job is filtered out, keep it shown in details with a note "Hidden by filters" |
| Pick diff attempts | Diff re-renders |
| Copy job link | Copies `#job=<id>&step=<n>` to the clipboard; opening that hash restores selection and cursor |

## 7. Validation rules (run on every load and every live update)

For each job, walk the history pairwise:
1. **empty_history** (error): no history entries.
2. **unknown_state** (error): a state not in the 12. Show it as a red "?" node; keep going.
3. **invalid_transition** (error): `a -> b` not in `TRANSITIONS[a]` (plus `DEMO_EXTRA` for demo jobs), or `failed -> refunded` without an earlier `paid`.
4. **out_of_order_time** (warning): a timestamp earlier than the previous one.
5. **attempt_limit** (warning): more than 3 `running` entries.
6. **terminal_mismatch** (warning): `terminal` disagrees with the last state, or `state` differs from the last history entry.
7. **stuck** (warning): job not terminal and `now - last history.at > 60 s`. Re-check every second while the page is open, so a job becomes "stuck" without a reload. Show an amber "Stuck 2m 14s" badge in the list and on the current graph node.

Validation never throws: bad data becomes issues, never a blank screen.

## 8. Empty, loading and error states

| Situation | What the user sees | Recovery |
|---|---|---|
| Nothing loaded | Load screen | Paste / file / live / samples |
| Invalid JSON | Inline error under the textarea with the parser message and line if available | Fix and retry; textarea keeps the text |
| JSON valid but not a JobView | "This doesn't look like a DataDesk job: missing `id` / `history`." | List the missing fields |
| File too big / wrong type | "Files must be .json and under 2 MB." | Pick another file |
| Live: connecting | Spinner in the top bar, list shows skeleton rows | - |
| Live: feed empty | EmptyState "No jobs yet. Run a sample job in the DataDesk Console." | Keep polling |
| Live: network / CORS / 5xx | ErrorBanner "Can't reach <url> (reason). Retrying in Ns." with exponential backoff 3 s, 6 s, 12 s, max 30 s; status dot red; existing data stays visible and marked "stale since hh:mm:ss" | "Retry now" button, "Switch source" |
| Live: recovers | Banner disappears, dot green, failures reset | - |
| Filters hide everything | EmptyState "No jobs match these filters." | "Clear filters" button |
| Job with no code (asi1 job) | Diff tab: "Code is private for jobs hired in ASI:One." | - |
| Single attempt | Diff tab: "Only one attempt: nothing to compare." | - |
| Job with 1 history entry | Scrubber disabled, shows "1 step" | - |

## 9. Build order

1. Types, `TRANSITIONS`, `validate(job, now)` with unit tests (section 10, T1-T8).
2. Load screen with paste + samples, job list, details Summary tab.
3. State graph (static), then path highlight, then cursor sync.
4. Replay scrubber, play/pause, keyboard, timeline.
5. Code diff tab.
6. Filters + localStorage + URL hash.
7. Live feed with polling, merge, backoff, stale marker.
8. Stuck detection timer, all empty/error states, responsive layout.

## 10. Acceptance tests

Unit (validation):
- **T1** demo-ok sample: 0 issues; path has 6 edges; `received -> sandbox_starting` accepted because demo.
- **T2** the same history with `demo: false`: 1 `invalid_transition` at step 1.
- **T3** paid-refunded sample: 0 errors, `failed -> refunded` accepted (paid seen).
- **T4** `received -> failed -> refunded` (never paid): 1 `invalid_transition`.
- **T5** broken sample: exactly 1 `invalid_transition` (`running -> done`) and 1 `unknown_state` (`exploded`).
- **T6** stuck sample with now = last + 61 s: 1 `stuck`; with now = last + 59 s: none; a terminal job is never stuck.
- **T7** 4 `running` entries: 1 `attempt_limit` warning.
- **T8** timestamps going backwards: 1 `out_of_order_time`.

UI / end to end:
- **E1** "Try sample jobs" shows 4 jobs; selecting demo-ok highlights 6 distinct nodes (7 steps, `running` visited twice) and shows "Step 7 of 7: done". Steps are numbered from 1 in the UI.
- **E2** Dragging the scrubber to step 3 shows `running` as current; `reporting` and `done` are not highlighted.
- **E3** Play at 4x reaches the end in under 2 s and stops.
- **E4** Code diff for demo-ok shows the added `pd.to_datetime` line in green and the error above it.
- **E5** Filter Source = asi1 shows only paid-refunded; "Issues only" shows broken and stuck.
- **E6** Pasting `{"foo":1}` shows the "doesn't look like a DataDesk job" error; the app does not crash.
- **E7** Live mode against a server that is down shows the error banner and retries with backoff; starting the server recovers without a reload.
- **E8** Live mode: a new job appearing in `/api/jobs` shows up within 3 s; a job whose state changes updates its graph live.
- **E9** Opening `#job=demo-ok&step=3` selects that job at step 3.
- **E10** A job that stops changing turns "Stuck" after 60 s without a reload.
- **E11** All 12 states are visible in the graph for every job, including jobs that never visit them.
- **E12** Width 375 px: columns stack, the graph scrolls horizontally, nothing overlaps.

## 11. Non-goals
No login, no editing jobs, no calls to anything other than `GET /api/jobs`, no storing user data. ASI:One jobs never include private fields; the Inspector must not ask for them.

## 12. Proof checklist (Shelled AI prize)

- [ ] Built with Shelled's agents at app.shelled.ai (non-trivial and stateful: reducer state, validation, replay, live polling).
- [ ] **One proof**, any of:
  - [ ] Share link: `app.shelled.ai/share/<id>`
  - [ ] Screenshot of the Shelled session showing the Inspector being built
  - [ ] Repo commit of the exported code (link to the commit)
- [ ] Acceptance tests T1-T8 and E1-E12 run; note which passed.
- [ ] **The three private notes go ONLY in the private submission box:** "What you asked", "Where it shone", "Where it broke". Never post them publicly, never commit them. Draft them in `shelled/NOTES.private.md` (gitignored).
