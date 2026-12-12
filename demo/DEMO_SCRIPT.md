# DataDesk judging demo

Dataset for every version: `web/datasets/sales.csv` (Retail sales Jan-Jun 2026). Headline question: **"Why did revenue drop in March?"**

The answer the demo should land on (from the real run of the built-in script on this file):
- Revenue fell **17.4%** in March vs February (**$232,403**).
- **West Electronics** fell **$197,900**, **85%** of the drop: units near zero for **10 days (10-19 March)**.
- **Online kept growing** (+23.3% in March) while Store fell 36.4%. **April recovered +36.9%**.

If the LLM writes the analysis, its exact wording and rounding can differ. The numbers come from the code it ran, so they should match the ones above.

---

## Pre-demo checklist (T-30 min)

**Accounts and keys (server side only)**
- [ ] `.env` on the host has `ASI1_API_KEY`, `LUXOR_API_KEY`, `AGENT_SEED_PHRASE`, `AGENTVERSE_API_KEY`. None of them appear in the repo, the browser or the logs.
- [ ] `GET /api/config` shows `"runtime":"luxor"` and `"planner":"asi1"`. If it says `local-dev`, **stop and fix it**: do not demo the local badge as Luxor.
- [ ] Testnet wallet in ASI:One has at least 2 FET (two paid runs plus a spare).

**Live URL**
- [ ] Console URL opens in a private window with **HTTP 200 and no login**: `curl -sI <URL> | head -1`.
- [ ] `GET /api/health` returns `{"status":"ok"}`.
- [ ] Ran one sample job in the last 30 min and it reached `done` (warms the Luxor image and the LLM). Rate limit is 3 demo jobs per IP per 10 min, so do not burn them while testing.

**Agent**
- [ ] Agent is running (`make run`) and its Agentverse mailbox shows "connected".
- [ ] Searching ASI:One for "analyse my sales data" shows DataDesk. Screenshot it as a backup.
- [ ] `sales.csv` saved on the demo laptop's desktop, ready to attach.

**Screen**
- [ ] Tabs open, in order: (1) Console home, (2) ASI:One chat, (3) Luxor dashboard (sandboxes list), (4) GitHub repo.
- [ ] Browser zoom 125%, notifications off, dark mode on, terminal font large.
- [ ] Backup screen recording (`demo/backup.mp4`) ready to play if the network fails.

---

## 2-minute version (main demo)

| Time | Show | Say |
|---|---|---|
| 0:00-0:10 | Console home | "Agents chat. **DataDesk works.** It's a data analyst you hire in ASI:One, and it gets its own computer." |
| 0:10-0:25 | ASI:One tab: type "analyse my sales data". DataDesk appears. | "It's a Fetch.ai agent with the Chat and Payment protocols, so ASI:One finds it like any other service." |
| 0:25-0:45 | Attach `sales.csv`, ask **"Why did revenue drop in March?"**. Quote appears: 0.5 FET. Accept and pay on testnet. | "It scopes the job and quotes a price. First quick question is free; a full report is half a FET on testnet. Payment is verified before any work starts." |
| 0:45-1:25 | Switch to the Console live job view. Point at the stepper: `paid -> sandbox_starting -> running`. Show the sandbox id, then the Luxor dashboard tab with the same VM. Show the code. If a self-fix happens, point at `fixing (1/3)` and the error. | "This is a fresh Luxor microVM, just for this job. The AI wrote pandas code and it's running there, not on our server. [If fix:] The date column was a string, so it read the traceback, fixed its own code and reran." |
| 1:25-1:50 | Back to ASI:One: the report and the two charts. | "Revenue fell 17 percent. 85 percent of that is one segment: West Electronics sold almost nothing for ten days. That's a stockout. Online kept growing and April bounced back. Every number came from code that actually ran." |
| 1:50-2:00 | Console jobs list: the job is `done`, sandbox closed. | "Fetch.ai to be found and hired, Luxor to do the real work, Shelled AI to build the console. DataDesk: hire a data analyst in ASI:One." |

**If no self-fix happens live:** on the Console, open the last sample job that shows `fixing` in its history (or run "Run a sample job" in offline-planner mode before the demo, which uses the deliberately buggy first script) and say: "Here's one from earlier: first attempt crashed on the date column, it fixed itself on attempt 2."

---

## 30-second version (judge test: open live URL -> trigger sandbox action -> verify VM work)

| Time | Do | Say |
|---|---|---|
| 0:00-0:05 | Open the live Console URL (no login). | "This is DataDesk's public console, no login." |
| 0:05-0:15 | Click **Run a sample job** (sales, "Why did revenue drop in March?"). The stepper moves `received -> sandbox_starting -> running`. | "That button just started a real Luxor sandbox. Here's its VM id." |
| 0:15-0:25 | Point at the live code, stdout streaming in, and (if shown) `fixing 1/3`. Optional: Luxor dashboard tab with the same sandbox id. | "The AI's code is running inside that VM, and it fixes its own errors." |
| 0:25-0:30 | Job hits `done`: report + charts. Sandbox shows closed. | "Report and charts came out of the VM, then the VM was destroyed." |

**What the judge can verify themselves:** the runtime badge says **Luxor** (not "Local dev mode"), the job has a real `sandbox_id`, `GET /api/jobs/<id>` returns the same history, and `/api/stats` counts `sandboxes_started` going up by one.

---

## If something breaks

| Problem | Fallback |
|---|---|
| ASI:One slow or down | Do the whole demo from the Console "Run a sample job" button (the 30-second flow), then show the ASI:One screenshot. |
| Payment stuck | "Testnet is slow today": show a completed paid job in the jobs list, continue with the sample job. |
| Luxor slow to start | Keep talking over the `sandbox_starting` step (it is usually under 10 s). After 30 s, switch to the backup recording. |
| Rate limited (429) | Use a job started before the demo; the jobs list keeps the last 30. |
| Network gone | Play `demo/backup.mp4`. |
