# DataDesk: a data analyst you can hire in ASI:One

**Hackathon:** Merry Shipmas
**Stack:** Fetch.ai (Main) + Shelled AI (Power-up 1) + Luxor Agent Cloud (Power-up 2)
**Prize pool:** up to USD 2,100 cash (Fetch.ai 1st $1,000, Shelled AI $700, Luxor $400)
**Deadline to switch Main:** Sat 19 Dec 23:59 PT

---

## 0. What the playbooks require (read 12 Dec)

| Requirement | Source | How we meet it |
|---|---|---|
| **A live main URL that returns HTTP 200 with no login wall.** Judges open it first. | Shelled AI and Luxor playbooks | **DataDesk Console**, a public web dashboard (see 2.5). It links to the agent in ASI:One. |
| **Luxor:** the user triggers an action that runs real work in a Luxor VM. No mocked output. | Luxor | A **"Run a sample job"** button on the Console starts a real Luxor sandbox job. Its logs stream live. |
| **Luxor proof:** a public GitHub repo or live link. `LUXOR_API_KEY` stays server-side only. | Luxor | Public repo, keys only in server env, sandboxes always closed and time-limited |
| **Shelled AI:** build something non-trivial and stateful with Shelled's agents at app.shelled.ai. Then give 1 proof (share link, repo commit or screenshot) and fill 3 private notes. | Shelled AI | **The Console is the Shelled slice.** It shows the job state machine, retries and payment states. **You** build it in app.shelled.ai from the spec in `shelled/SPEC.md`, then I wire it to the agent's API. |
| **Shelled private notes:** "What you asked", "Where it shone", "Where it broke". They must never be posted publicly. | Shelled AI | Keep them in `shelled/NOTES.private.md`, which is gitignored and never committed |
| **2/2/1 peer feedback** done before Sat 19 Dec 23:59 PT | Luxor | **Your task** on app.merryshipmas.com |
| **Check `ms_next_step`** before submitting | You | The Merry Shipmas MCP isn't connected to this session yet. See section 8. |

---

## 1. What we're building

**DataDesk** is an AI agent people find and hire in **ASI:One** to analyse data.

1. A user opens ASI:One and says *"Analyse my sales CSV and tell me what's driving the drop in March"*. They attach a file or paste a link.
2. DataDesk quotes a price. The user accepts and pays.
3. DataDesk opens a **real Linux computer** (a Luxor sandbox). It writes Python code, runs it, fixes its own errors and makes charts.
4. The user gets back a short written report and the charts as images, in the chat.

**One-line pitch:** *"Hire a data analyst in ASI:One. It gets its own computer, actually runs the numbers, and shows its work."*

### Why this wins each prize

| Prize | What the judges want | How DataDesk delivers it |
|---|---|---|
| **Fetch.ai: "Get your agent hired"** | An agent people can find and hire in ASI:One to do a job | It speaks the Chat Protocol, so ASI:One can find it. It uses the Payment Protocol, so people really hire it. The job and its price are clear. |
| **Luxor: "Give your agent a computer"** | The agent does real work in a Luxor sandbox | Every job runs in a fresh Luxor microVM, which runs the code, writes the files and makes the charts. |
| **Shelled AI: "Build with Shelled"** | You used Shelled AI to build a feature or the whole project | ⚠️ **Waiting on the playbook.** We'll use it to build the project and record proof. |

---

## 2. Architecture

### 2.1 The big picture

```mermaid
flowchart LR
    U[User in ASI:One] -->|Chat Protocol| AV[Agentverse mailbox]
    AV <--> DD[DataDesk agent<br/>uAgents, Python]

    subgraph DataDesk
        DD --> CP[chat_proto.py<br/>receive and reply]
        DD --> PP[payment_proto.py<br/>quote, pay, verify]
        CP --> ORCH[job_runner.py<br/>the analysis loop]
        ORCH --> LLM[planner.py<br/>ASI:One LLM asi1-mini]
        ORCH --> SBX[sandbox.py<br/>Luxor client]
        ORCH --> FILES[files.py<br/>download and upload]
    end

    SBX <-->|create, exec, fs| LUX[(Luxor microVM<br/>Python, pandas, matplotlib)]
    FILES <--> ES[(Agentverse<br/>file storage)]
    LLM <--> ASI[(api.asi1.ai)]
```

### 2.2 How one job flows

```mermaid
sequenceDiagram
    actor User as User (ASI:One)
    participant A as DataDesk agent
    participant L as ASI:One LLM
    participant X as Luxor sandbox
    participant S as File storage

    User->>A: ChatMessage (question + CSV)
    A-->>User: ChatAcknowledgement
    A->>L: Is this a valid job? How big is it?
    A-->>User: "Full report costs 0.5 FET" (RequestPayment)
    User->>A: CommitPayment (tx hash)
    A->>A: Verify payment
    A->>S: Download the CSV
    A->>X: Sandbox.create(), upload the CSV
    loop Up to 3 tries
        A->>L: Write pandas/matplotlib code for this question
        A->>X: exec python analysis.py
        X-->>A: stdout, errors, chart PNGs
        Note over A: On an error, send the traceback back to the LLM to fix
    end
    A->>L: Write a plain-English report from the results
    A->>S: Upload the charts
    A-->>User: ChatMessage (report + charts + EndSession)
    A-->>User: CompletePayment
    A->>X: Close the sandbox
```

### 2.3 The parts

| Part | File | Job | Built with |
|---|---|---|---|
| **Agent entry** | `agent.py` | Creates the `Agent(mailbox=True, publish_agent_details=True)` and adds both protocols | `uagents==0.26.1` |
| **Chat** | `protocols/chat_proto.py` | Acknowledges each message, reads text and attachments, routes to a quote or a run, sends replies | `uagents_core.contrib.protocols.chat` |
| **Payment** | `protocols/payment_proto.py` | `RequestPayment` → `CommitPayment` → verify → `CompletePayment` | `uagents_core.contrib.protocols.payment` |
| **Analysis loop** | `core/job_runner.py` | The plan → code → run → fix → report loop, with retry and time limits | Plain Python, async |
| **Planner** | `core/planner.py` | Sends prompts to the ASI:One LLM: one to scope and quote, one to write code, one to fix code, one to write the report | `openai` SDK pointed at `https://api.asi1.ai/v1`, model `asi1-mini` |
| **Sandbox** | `core/sandbox.py` | One small wrapper around Luxor: create, upload, exec, read output and charts, close | `luxor-ai` (`from luxor_ai import Sandbox`) |
| **Files** | `core/files.py` | Downloads user attachments and URLs; uploads charts as `ResourceContent` | `uagents_core.storage.ExternalStorage` |
| **Session state** | `core/sessions.py` | Tracks each chat's state (`quoted` → `paid` → `running` → `done`) | `ctx.storage` |
| **Guardrails** | `core/limits.py` | Max file size, run timeout, max retries, egress policy | Luxor egress policies |
| **Prompts** | `prompts/*.md` | The scope, code-writing, fix and report prompts | — |

### 2.5 DataDesk Console: the live URL and the Shelled slice

```mermaid
flowchart LR
    J[Judge or peer] -->|opens the live URL| WEB[DataDesk Console<br/>built in app.shelled.ai]
    WEB -->|GET /jobs, /jobs/id| API[Agent REST API<br/>on_rest_get / on_rest_post]
    WEB -->|POST /demo-job| API
    API --> ORCH[job_runner]
    ORCH --> LUX[(Luxor VM)]
    WEB -->|"Hire in ASI:One" button| ASI[ASI:One agent profile]
```

**Screens:**
1. **Home:** the pitch, a "Hire DataDesk in ASI:One" button and a "Run a sample job" button.
2. **Live job view:** the job's state as a stepper. The states are `received → quoted → awaiting_payment → paid → sandbox_starting → running → fixing (n/3) → reporting → done`, with side exits to `failed`, `refunded` and `cancelled`. It also shows the generated code, the sandbox output, the self-fix attempts and the charts.
3. **Jobs list:** recent jobs with status, run time and sandbox ID. User data is hidden; demo jobs are shown.

**Demo-job guardrails:** it uses the built-in sample dataset only, allows 3 runs per IP per hour, runs for at most 60 seconds, and the sandbox is always closed.

### 2.4 Safety and reliability

- **The LLM's code never runs on our machine.** It only runs inside the Luxor microVM, and each job gets a fresh sandbox that we close afterwards.
- **Limits:** 20 MB per file, 60 seconds per run, 3 fix attempts, 5 minutes per job.
- **The sandbox has no secrets.** API keys stay in the agent. The sandbox only gets the data file.
- **Every failure gets a reply.** The user always hears back, never silence. If a job fails after being paid for, it's refunded (`CancelPayment`).
- **Free taste:** the first quick question in a chat is free. The full report is paid.

---

## 3. Repository layout

```
datadesk/
├── agent.py                 # entry point: builds the Agent and adds the protocols
├── protocols/
│   ├── chat_proto.py        # ChatMessage / ChatAcknowledgement handlers
│   └── payment_proto.py     # RequestPayment / CommitPayment / CompletePayment
├── core/
│   ├── job_runner.py        # plan → code → run → fix → report
│   ├── planner.py           # ASI:One LLM calls
│   ├── sandbox.py           # Luxor wrapper
│   ├── files.py             # attachment download, chart upload
│   ├── sessions.py          # per-chat state machine
│   ├── limits.py            # limits and guardrails
│   └── config.py            # reads env vars
├── prompts/
│   ├── scope.md
│   ├── write_code.md
│   ├── fix_code.md
│   └── report.md
├── sandbox_image/
│   └── bootstrap.sh         # pip install pandas matplotlib seaborn (if not preinstalled)
├── tests/
│   ├── test_chat_proto.py
│   ├── test_payment_flow.py
│   ├── test_job_runner.py   # LLM and Luxor faked
│   ├── test_sandbox_live.py # real Luxor; run with -m live
│   └── fixtures/sales.csv
├── demo/
│   ├── sales_demo.csv       # the dataset for the judging demo
│   └── DEMO_SCRIPT.md
├── docs/
│   ├── AGENTVERSE_README.md # the README on the agent's profile, which ASI:One uses to find it
│   └── architecture.png
├── .env.example
├── requirements.txt
├── Makefile                 # make run / make test / make demo
└── README.md
```

### Environment variables (`.env`, never committed)

| Var | Purpose |
|---|---|
| `AGENT_SEED_PHRASE` | Fixes the agent's address so it stays the same between runs |
| `ASI1_API_KEY` | ASI:One LLM |
| `LUXOR_API_KEY` | Luxor sandboxes (its name will be confirmed from the SDK docs) |
| `AGENTVERSE_API_KEY` | File storage for attachments and charts |
| `PRICE_FET` | Price per full report (default 0.5, on testnet) |

---

## 4. Build plan (thin end-to-end slices)

Each slice gives you something that works and can be demoed. We don't start the next slice until the current one passes its tests.

| # | Slice | Done when | ECC skills and agents |
|---|---|---|---|
| **0** | **Setup** | Repo, venv, `.env.example`, Makefile and CI-free test run work | `project-init`, `python-patterns` |
| **1** | **Echo agent in ASI:One** | You chat with DataDesk in ASI:One and it replies | `orch-build-mvp`, `tdd-workflow` |
| **2** | **Luxor hello world** | The agent creates a sandbox, runs `print(1+1)` and returns the output | `api-connector-builder`, `python-testing` |
| **3** | **Analysis loop on text data** | "Here's a table, what's the average?" returns a correct answer computed in Luxor | `agent-harness-construction`, `tdd-workflow` |
| **4** | **Self-fixing** | Buggy code gets fixed automatically within 3 tries | `verification-loop`, `silent-failure-hunter` agent |
| **5** | **Files in, charts out** | Send a CSV and get back a report plus chart images in ASI:One | `backend-patterns`, `error-handling` |
| **6** | **Hire: payment flow** | Quote → pay (testnet FET) → verify → run → complete. A failed paid job is refunded. | `security-review`, `tdd-guide` agent |
| **6b** | **Console (Shelled)** | You build the Console in app.shelled.ai from `shelled/SPEC.md`. I connect it to the agent's REST API, and "Run a sample job" runs a real Luxor job. | `frontend-patterns`, `e2e-testing`, `browser-qa` |
| **6c** | **Go live** *(I'll ask before publishing)* | The agent API is deployed on a public host, the Console is live and returns HTTP 200 with no login, and the repo is public with no secrets in it | `deployment-patterns`, `canary-watch` |
| **7** | **Polish for discovery** | Agentverse README, a clear name and tags, and the agent shows up when you search ASI:One | `seo`, `article-writing` |
| **8** | **Hardening** | Limits enforced, timeouts handled, no secrets leaked | `security-reviewer`, `python-reviewer` agents, `/python-review` |
| **9** | **Demo** | A demo script plus a backup screen recording | `ui-demo`, `frontend-slides` (pitch deck) |

**Stretch (only if ahead):** keep sandbox state across follow-ups ("now break it down by region"), using Luxor `pause()` and resume. Also: accept Google Sheets links, and send back a shareable HTML report through `expose_port`.

### Suggested timeline (today is Sat 12 Dec)

| Day | Slices |
|---|---|
| Sat 12 – Sun 13 | 0, 1, 2 |
| Mon 14 – Tue 15 | 3, 4, 5 |
| Wed 16 | 6 |
| Thu 17 | 7, 8 |
| Fri 18 | 9: rehearse the demo and record the backup video |
| Sat 19 | Buffer, then submit |

---

## 5. Demo script (about 2 minutes)

1. **Hook (10s):** "Agents chat. DataDesk *works*. It's a data analyst you hire in ASI:One, and it gets its own computer."
2. **Find it (15s):** Search ASI:One for "analyse my sales data". DataDesk comes up.
3. **Hire it (20s):** Attach `sales_demo.csv`, ask *"Why did revenue drop in March?"*, get the quote, pay on testnet.
4. **Watch it work (40s):** Show the Luxor sandbox spinning up and the code running. Show one self-fix ("the date column was a string, so it fixed it and reran").
5. **Result (25s):** The report says the drop came from one region and one product line, with two charts.
6. **Close (10s):** Fetch.ai to be found and hired, Luxor to do real work, Shelled AI to build it.

---

## 6. Open questions and risks

| Item | Status | Plan |
|---|---|---|
| **Shelled AI requirements** | ❓ Unknown | **Need the playbook text.** Decide how we use it and what proof to record. |
| **Luxor API key and docs** | Partly known. The SDK is `luxor-ai` with `Sandbox.create / exec / fs / expose_port`. | Need the playbook text and a key. Check that pandas and matplotlib are in the base image. |
| **How ASI:One delivers attachments** | The protocol supports `ResourceContent`; the exact flow isn't tested yet | Test it in Slice 5. Fallback: users paste a CSV link or the data itself. |
| **Payment currency** | The examples use FET and Skyfire USDC | Use testnet FET for the demo, keep it simple, confirm with Fetch.ai mentors. |
| **Where the agent runs** | This cloud container can't reach Agentverse and is temporary | You run it on your laptop (`make run`) or deploy it to a small VM. The code lives on GitHub. |
| **LLM choice** | The ASI:One LLM (`asi1-mini`) | Fetch.ai judges will probably like this. It's easy to swap. |

---

## 8. Merry Shipmas MCP (`ms_next_step`)

As of 12 Dec it **isn't connected** to this Claude session. To connect it:
1. Open **https://claude.ai/customize/connectors**, add a custom connector, and enter `https://app.merryshipmas.com/mcp`.
2. Start a **new** Claude session. Connectors are only loaded when a session starts.
3. Then I'll call `ms_next_step`, which only reads and changes no settings. I'll call it again before submitting.

If you added it with `claude mcp add` on your own computer, that doesn't carry over to this cloud session. It has to be added as a claude.ai connector.

## 7. What I need from you

1. ✅ **Approve this plan**, or tell me what to change.
2. 📋 **Paste the Shelled AI and Luxor playbook text.**
3. 🔑 **Create accounts:** agentverse.ai, asi1.ai (and get an API key there) and luxor.ai (and get an API key there). I'll ask for the keys through a secure form, so don't paste them in chat.
4. 📁 **GitHub:** should I create a new repo `datadesk` on your account, or do you have one?
