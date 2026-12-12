const { C, card, sec, table, doc, svg, box, arrow, text } = require('./common');

const sw = (hex) => `<span class="swatch" style="background:${hex}"></span><code>${hex}</code>`;

// ---------------- 1. PRD ----------------
const prd = [
  sec('DOC 01 · PRD', 'Product requirements', 'What DataDesk is, who it is for, and what "done" means for the Merry Shipmas build.', '01') +
  card(1, 'Product overview', `<p><strong>DataDesk is an AI data analyst you can hire in ASI:One.</strong> Each job runs real Python (pandas + matplotlib) in a single-use Luxor microVM, fixes its own errors (up to 3 attempts), and returns a short plain-English report with charts.</p>
  <p>Two front doors, one engine: the <strong>Fetch.ai agent</strong> (chat + payment protocols, reachable in ASI:One through the Agentverse mailbox) and the <strong>DataDesk Console</strong>, a public, no-login website where anyone can run a sample job and watch every state, the code, the sandbox output, the self-fix and the report.</p>`) +
  `<div class="g2">` +
  card(2, 'Problem', `<p>Founders, ops and small teams have CSV data and a question, for example <em>"Why did revenue drop in March?"</em>, but no analyst.</p><p>Chatbots guess numbers. They do not run the maths, and you cannot see how an answer was reached.</p>`) +
  card(3, 'Goal', `<p>Answer data questions with <strong>numbers computed on a real computer</strong>, and show the work: the code, the output, the errors and the fixes.</p><p>Every number in the report must come from code output, never from the model's memory.</p>`) +
  `</div>` +
  card(4, 'Target users', table(['Who', 'Has', 'Wants'], [
    ['<strong>Founders</strong>', 'CSV exports and a question about a metric', 'A fast, honest "why" behind a metric move'],
    ['<strong>Ops</strong>', 'CSV exports, no analyst', 'Answers without opening a notebook'],
    ['<strong>Small teams</strong>', 'Data, but no analyst', 'Computed numbers they can check, with the code shown'],
    ['<strong>ASI:One users &amp; judges</strong>', 'Nothing yet', 'A sample job (sales, SaaS churn, support CSAT) to run and watch live'],
  ])) +
  card(5, 'Core features', `<div class="g2" style="gap:1mm 5mm"><ul>
    <li><strong>Hire in ASI:One</strong>: chat protocol, sample keyword or public https CSV link.</li>
    <li><strong>Instant acknowledgement</strong> and a 15 s reply guard ("still crunching" + live link if slower).</li>
    <li><strong>Pricing</strong>: first job per sender free, then 0.5 testnet FET via the Fetch.ai payment protocol.</li>
    <li><strong>On-chain verification</strong> on the Dorado testnet ledger; refund if a paid job fails.</li></ul><ul>
    <li><strong>Real execution</strong>: fresh Luxor microVM per job; warm pool keeps 1 VM ready.</li>
    <li><strong>Self-fix loop</strong>: errors go back to the LLM, up to 3 attempts.</li>
    <li><strong>Report + charts</strong>: written from printed output only; charts behind a secret share token.</li>
    <li><strong>Console</strong>: samples or CSV upload, live states over SSE, report, charts, recent-jobs feed.</li></ul></div>`),
  card(6, 'MVP scope', table(['Must have (built)', 'Later / not yet switched on'], [
    ['Chat protocol agent on Render with Agentverse mailbox', 'Agentverse search indexing (takes 8–24 h)'],
    ['12-state job machine with allowed-transition table', 'Payments exercised on testnet (built + unit-tested today)'],
    ['Job runner: plan → code → run → fix (≤3) → report', 'Luxor runs confirmed live (start-up fix just shipped)'],
    ['Luxor sandbox client + clearly labelled local fallback', 'Cloudflare D1 job history switched on (database created)'],
    ['Payment protocol + ledger verification + refunds', 'Cloudflare R2 chart storage (optional)'],
    ['Console: samples, upload, SSE trace, report, charts, feed', 'Shelled AI "Job Inspector" slice (spec ready, built after judging)'],
    ['Safety: SSRF guard, rate limits, CSP, HSTS, private user data', '—'],
  ])) +
  card(7, 'Acceptance criteria', `<ol>
    <li>Every ASI:One message gets a <code>ChatAcknowledgement</code> at once, and a reply within 15 s (the report, or "still crunching" + link, then the report).</li>
    <li>LLM-written code runs only in a sandbox, never in the web process; the VM is destroyed after every job.</li>
    <li>A failing script goes back to the LLM with its error and is retried, at most 3 attempts; the sales sample recovers on attempt 2.</li>
    <li>The report quotes only numbers printed by the code; links in the LLM report are stripped.</li>
    <li>First job per sender is free; later jobs need ≥ 0.5 FET to the agent wallet, under 1 h old, tx not reused. A failed paid job is refunded.</li>
    <li>The Console runs a sample job without login and shows each state live; the runtime label never claims Luxor when the fallback ran.</li>
    <li>ASI:One users' questions, files, code and results never appear on the public Console.</li>
    <li><code>make test</code> passes (75 tests).</li></ol>`) +
  card(8, 'Honest status (12 Dec 2026)', `<span class="pill ok">Live site + agent: running</span><span class="pill warn">Luxor: start-up fix shipped, not yet confirmed; jobs run on labelled fallback "local (Luxor unavailable)"</span><span class="pill warn">Payments + refunds: built and unit-tested, not yet exercised on testnet</span><span class="pill">Cloudflare D1: created, not switched on</span><span class="pill">Shelled slice: spec ready</span>`),
];

// ---------------- 2. Design system ----------------
const design = [
  sec('DOC 02 · DESIGN SYSTEM', 'The Console look', 'A "mission control" flight recorder for a data job. Values below are read from <code>web/static/styles.css</code>.', '02') +
  card(1, 'Direction', `<p><strong>"A flight recorder for a data job: ink-navy instrument panel, warm paper text, amber signal, mint for success. The job trace is the hero."</strong> Dark by default, with a light theme behind a sun/moon toggle in the header. Subtle grid and grain on the background, glass panels, one signal colour at a time.</p>`) +
  `<div class="g2">` +
  card(2, 'Colour tokens · dark (default)', table(['Token', 'Value', 'Use'], [
    ['--ink', sw('#0c1220'), 'page background'],
    ['--ink-2', sw('#111a2b'), 'panels'],
    ['--line', sw('#24314b'), 'borders, dividers'],
    ['--paper', sw('#ece7dc'), 'primary text'],
    ['--muted', sw('#98a2b6'), 'secondary text'],
    ['--amber', sw('#ffb547'), 'signal, focus, active'],
    ['--mint', sw('#5ee0b8'), 'success, done'],
    ['--red', sw('#ff7070'), 'errors, failed'],
    ['--violet', sw('#b9a2ff'), 'secondary accent'],
  ])) +
  card(3, 'Colour tokens · light theme', table(['Token', 'Value', 'Use'], [
    ['--ink', sw('#edf0f5'), 'page background'],
    ['--ink-2', sw('#ffffff'), 'panels'],
    ['--line', sw('#d4dbe6'), 'borders'],
    ['--paper', sw('#101828'), 'primary text'],
    ['--muted', sw('#526079'), 'secondary text'],
    ['--amber-text', sw('#9a4d00'), 'signal text'],
    ['--mint-text', sw('#08704f'), 'success text'],
    ['--red-text', sw('#c0282d'), 'error text'],
    ['--signal', sw('#e88a00'), 'active chip, accents'],
  ])) +
  `</div>` +
  card(4, 'Typography', `<div class="g2"><div><h4>Display / UI</h4><p><code>--font-display</code>: <strong>Bricolage Grotesque</strong>, then <code>ui-sans-serif, system-ui, sans-serif</code>. Headings, buttons, body copy.</p></div>
  <div><h4>Mono</h4><p><code>--font-mono</code>: <strong>JetBrains Mono</strong>, then <code>ui-monospace, SFMono-Regular, Menlo</code>. Code, terminal, trace labels, tables; numbers use <code>tabular-nums</code>.</p></div></div>`),
  card(5, 'Components', table(['Component', 'What it does'], [
    ['<strong>Job runner</strong>', 'Pick a sample dataset card (sales, SaaS churn, support CSAT) and a suggested-question chip, or upload your own CSV; one run button.'],
    ['<strong>State trace</strong>', 'SVG timeline of the job states with durations and time ticks; fix attempts are labelled in amber. The hero of the page.'],
    ['<strong>Live terminal</strong>', 'Generated code and sandbox output typed in as they arrive; an earlier error stays visible under "# earlier error, fixed by the agent".'],
    ['<strong>Report</strong>', 'Markdown report rendered without raw HTML, written once the code runs cleanly.'],
    ['<strong>Charts + lightbox</strong>', 'PNG charts as thumbnails; a click opens a full-size lightbox with actions.'],
    ['<strong>Feed</strong>', 'Recent jobs (max 30) with state, runtime and source; ASI:One jobs show their state only, never their data.'],
  ])) +
  card(6, 'States: loading, empty, error', table(['State', 'Real copy / behaviour'], [
    ['Loading', 'Feed list sets <code>aria-busy="true"</code> and shows "Loading recent jobs…". Trace and terminal fill in live as SSE events arrive.'],
    ['Empty', '"Charts appear here once the code runs." · "The report is written after the code runs without errors." · "This job made no charts."'],
    ['Private', '"Charts are private for jobs hired in ASI:One."'],
    ['Error', 'Inline status line under the runner (e.g. rate limit, bad file). While fixing: "The code hit an error. The agent is fixing it…". No datasets: "You can still upload your own file."'],
    ['Honest runtime', 'Header badge shows the real runtime: Luxor, or the clearly labelled local fallback. Never presented as Luxor when it is not.'],
  ])) +
  `<div class="g2">` +
  card(7, 'Responsive', `<ul><li>Breakpoints at <code>1080px</code>, <code>900px</code> and <code>640px</code>.</li><li>Multi-column layouts collapse to one column on narrow screens.</li><li>Tables use fixed layout and mono type, so numbers line up at every width.</li><li>The charts lightbox fits the viewport.</li></ul>`) +
  card(8, 'Accessibility', `<ul><li>Visible <code>:focus-visible</code> outlines (2 px amber), also on dataset and upload cards.</li><li>Chips use <code>aria-pressed</code>; disabled buttons use <code>aria-disabled</code>.</li><li>Icon buttons and the brand link carry <code>aria-label</code>; decorative SVGs are <code>aria-hidden</code>.</li><li><code>prefers-reduced-motion</code> is respected.</li><li>Light theme uses darker "-text" tokens for contrast.</li></ul>`) +
  `</div>`,
];

// ---------------- 3. Architecture ----------------
function systemDiagram() {
  let b = '';
  b += `<rect x="160" y="14" width="400" height="320" rx="12" fill="#12141A" stroke="${C.red}" stroke-dasharray="6 4"/>`;
  b += text(172, 32, 'RENDER WEB SERVICE · one Python 3.12 process', { mono: 1, fs: 9, color: C.red, fw: 700, ls: 1 });
  b += box(10, 50, 125, 50, 'Browser', 'Console visitor');
  b += box(10, 190, 125, 50, 'ASI:One user', 'chat');
  b += box(10, 268, 125, 50, 'Agentverse', 'mailbox');
  b += box(178, 48, 170, 58, 'FastAPI + uvicorn', 'web/app.py|Console · JSON API · SSE');
  b += box(372, 48, 172, 58, 'Store + charts', 'store.py · charts.py|memory, or D1 / R2');
  b += box(178, 148, 170, 58, 'Job runner', 'core/job_runner.py|core/states.py', { accent: 1 });
  b += box(372, 148, 172, 58, 'Planner + sandbox', 'planner.py · sandbox.py|pool.py · local_sandbox.py');
  b += box(178, 254, 170, 58, 'Fetch.ai uAgent', 'protocols/agent_factory.py|chat + payment protocols');
  b += box(372, 254, 172, 58, 'Payments', 'core/payments.py|verify tx + refund');
  b += box(600, 30, 150, 50, 'ASI:One LLM', 'asi1-mini · 12 s');
  b += box(600, 110, 150, 58, 'Luxor microVM', '2 vCPU · 2 GB|PyPI egress only', { accent: 1 });
  b += box(600, 200, 150, 50, 'Fetch.ai ledger', 'Dorado testnet');
  b += box(600, 276, 150, 50, 'Cloudflare D1 / R2', 'created, not switched on', { dashed: 1 });
  b += arrow([[135, 75], [176, 77]], { label: 'HTTPS', lx: 155, ly: 68 });
  b += arrow([[72, 240], [72, 266]], {});
  b += arrow([[135, 293], [176, 285]], {});
  b += arrow([[263, 106], [263, 146]], { label: 'demo job', lx: 297, ly: 130 });
  b += arrow([[263, 252], [263, 208]], { label: 'hired job', lx: 299, ly: 234 });
  b += arrow([[348, 177], [370, 177]], {});
  b += arrow([[348, 77], [370, 77]], { grey: 1 });
  b += arrow([[348, 283], [370, 283]], { grey: 1 });
  b += arrow([[544, 160], [598, 60]], { label: 'prompts', lx: 556, ly: 102, anchor: 'start' });
  b += arrow([[544, 180], [598, 145]], {});
  b += arrow([[544, 283], [598, 228]], { label: 'verify', lx: 585, ly: 270 });
  b += arrow([[544, 66], [572, 66], [572, 300], [598, 300]], { grey: 1, dashed: 1 });
  return svg(760, 340, b);
}
const arch = [
  sec('DOC 03 · ARCHITECTURE &amp; DATA', 'One process, three faces', 'FastAPI serves the Console and the API and starts the Fetch.ai uAgent in the same process (lifespan). Untrusted code only ever runs in a sandbox VM.', '03') +
  card(1, 'System overview', `<div class="diagram">${systemDiagram()}</div>`) +
  card(2, 'Tech stack', table(['Layer', 'Choice', 'Version / note'], [
    ['Runtime', 'Python, FastAPI, uvicorn', '3.12.8 on Render · fastapi 0.168 · uvicorn 0.56'],
    ['Agent', 'Fetch.ai uAgents, chat + payment protocols', 'uagents 0.26.1 · uagents-core 0.4.12 · Agentverse mailbox'],
    ['LLM', 'ASI:One <code>asi1-mini</code> (OpenAI-compatible API)', 'openai SDK · 12 s timeout · offline planner for samples'],
    ['Sandbox', 'Luxor Agent Cloud microVM', 'luxor-ai 1.12 · 2 vCPU, 2 GB · warm pool of 1'],
    ['Analysis', 'pandas, matplotlib', 'inside the VM (locally only for dev, fallback, tests)'],
    ['Storage', 'In-memory store; Cloudflare D1 + R2 adapters', 'D1 created, not switched on; R2 optional (boto3)'],
    ['HTTP', 'httpx', 'CSV fetch with SSRF guard, ledger REST calls'],
    ['Front end', 'Static HTML / CSS / JS modules', 'No build step; live updates over Server-Sent Events'],
    ['Tests', 'pytest', '75 tests · <code>make test</code>'],
  ])),
  card(3, 'Request lifecycle', `<div class="g2" style="gap:2mm 6mm"><div><h4>Console sample job</h4><ol>
    <li><code>POST /api/demo-jobs</code> (or <code>/upload</code>) → rate limit (3 / IP / 10 min) → <code>Job.new(demo=True)</code>.</li>
    <li>State <code>received → sandbox_starting</code> (demo jobs are free).</li>
    <li>Browser opens <code>GET /api/jobs/{id}/events</code> (SSE) and redraws trace, terminal, charts and report on every <code>event: job</code>.</li>
    <li>Stream closes after a terminal state.</li></ol></div>
  <div><h4>ASI:One job</h4><ol>
    <li><code>ChatMessage</code> via mailbox → <code>ChatAcknowledgement</code> → dedup + rate limit (6 / sender / 10 min).</li>
    <li>Sample keyword or https CSV link resolved (SSRF guard, 20 MB).</li>
    <li>Free first job, else <code>RequestPayment</code> → <code>CommitPayment</code> → ledger check → <code>CompletePayment</code>.</li>
    <li>Job runner → report message with chart links + footer; refund if a paid job failed.</li></ol></div></div>`) +
  card(4, 'Data model · <code>Job</code> (core/states.py)', table(['Field', 'Type', 'Meaning'], [
    ['<code>id</code>', 'str', '<code>secrets.token_hex(12)</code>'],
    ['<code>question</code> · <code>dataset</code>', 'str', 'user question; sample id or file name'],
    ['<code>session_id</code> · <code>sender</code>', 'str', 'chat session and sender address'],
    ['<code>demo</code> · <code>paid</code>', 'bool', 'Console job (public) · payment verified'],
    ['<code>state</code> · <code>history</code>', 'JobState · list[StateChange]', 'current state; frozen (state, at, note) entries'],
    ['<code>attempts</code>', 'int', 'code runs so far (≤ 3)'],
    ['<code>code</code> · <code>stdout</code> · <code>last_error</code> · <code>report</code>', 'str', 'the work; shown only for demo jobs'],
    ['<code>charts</code>', 'dict[str, bytes]', 'PNG name → bytes'],
    ['<code>sandbox_id</code> · <code>runtime</code>', 'str', 'Luxor VM id; runtime label'],
    ['<code>share_token</code> · <code>created_at</code>', 'str', '<code>token_urlsafe(16)</code> for chart links · ISO time (UTC)'],
  ])) +
  `<div class="g2">` +
  card(5, 'D1 table · <code>jobs</code> (core/store.py)', `<pre>CREATE TABLE IF NOT EXISTS jobs (
  id         TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  source     TEXT NOT NULL,   <span class="c">-- console | asi1</span>
  state      TEXT NOT NULL,
  attempts   INTEGER NOT NULL DEFAULT 0,
  view       TEXT NOT NULL    <span class="c">-- JSON public_view()</span>
);
CREATE INDEX IF NOT EXISTS jobs_created_at
  ON jobs(created_at DESC);</pre><p style="margin-top:1.4mm">Only the <strong>public view</strong> is stored (upsert on id). For ASI:One jobs that view holds no question, data, code or report. D1 is created but not switched on; the in-memory store is what runs today.</p>`) +
  `<div style="display:flex;flex-direction:column;gap:3mm">` +
  card(6, 'Dependency rules', `<ul><li><code>web/</code> and <code>protocols/</code> depend on <code>core/</code>; <code>core/</code> never imports them.</li>
    <li>State changes only through <code>Job.advance()</code>, which enforces the transition table.</li>
    <li>Storage behind the <code>JobStore</code> protocol (memory or D1); sandbox behind one small client (Luxor or local).</li>
    <li>Settings only from <code>core/config.py</code> (env vars). No keys reach the VM.</li></ul>`) +
  card(7, 'Failure handling', `<ul><li>Code error → <code>fixing</code> → LLM fix → rerun; after 3 attempts → <code>failed</code>.</li>
    <li>Run over 60 s or job over 240 s → <code>failed</code> with a note.</li>
    <li>LLM call over 12 s → timeout.</li>
    <li>Luxor start-up retried; if unavailable, labelled local fallback.</li>
    <li>Failed paid job → on-chain refund → <code>refunded</code>; if the refund fails, the user is told it will be returned manually.</li>
    <li>Every failure still gets a reply.</li></ul>`) +
  `</div></div>`,
];

// ---------------- 4. Security ----------------
const security = [
  sec('DOC 04 · SECURITY', 'Safety &amp; privacy', 'Untrusted inputs (questions, CSVs, links) and untrusted code (LLM output) are kept away from secrets and from other users.', '04') +
  `<div class="g2">` +
  card(1, 'Sandbox isolation', `<ul><li>LLM-written code runs in a <strong>single-use Luxor microVM</strong>, destroyed after each job.</li><li>VM: 2 vCPU, 2 GB, <strong>no inbound</strong> network, egress <strong>only to PyPI</strong>.</li><li>The VM holds <strong>no secrets</strong>; it only receives the data file and the script.</li><li>Output caps: stdout 200 KB, at most 5 charts of 2 MB each; chart file names checked.</li></ul>`) +
  card(2, 'User privacy', `<ul><li>ASI:One users' questions, files, code and results are <strong>never stored or shown publicly</strong>; <code>Job.public_view()</code> drops them for non-demo jobs.</li><li>Charts need a <strong>secret share token</strong> (<code>secrets.token_urlsafe(16)</code>).</li><li>Console uploads are kept <strong>in memory only</strong>.</li></ul>`) +
  card(3, 'SSRF guard on pasted links', `<ul><li><strong>https</strong> on port <strong>443</strong> only.</li><li>Host must resolve to <strong>public IPs</strong> only.</li><li><strong>No redirects</strong> followed.</li><li>Size capped at <strong>20 MB</strong>.</li></ul>`) +
  card(4, 'Abuse limits', `<ul><li>ASI:One: <strong>6 jobs / 10 min per sender</strong>.</li><li>Console: <strong>3 demo jobs / 10 min per IP</strong>; uploads ≤ 2 MB; question 3–300 chars.</li><li><strong>Dedup</strong> of repeated messages (last 2,000 message ids).</li><li>Job runner: 4 concurrent jobs, 60 s per run, 240 s per job.</li></ul>`) +
  card(5, 'Payment integrity', `<ul><li>Verified on the <strong>Dorado testnet ledger</strong>: recipient = agent wallet, amount ≥ 0.5 FET, tx <strong>under 1 h old</strong>, tx <strong>not reused</strong>.</li><li>Only <code>fet_direct</code> accepted; anything else → <code>CancelPayment</code>.</li><li>Refund only for <strong>failed paid</strong> jobs (the state machine blocks <code>refunded</code> otherwise).</li><li>Status: built + unit-tested, not yet exercised on testnet.</li></ul>`) +
  card(6, 'Web hardening', `<ul><li><strong>Content-Security-Policy</strong> without inline scripts (<code>script-src 'self'</code> + one module CDN).</li><li><strong>HSTS</strong> (<code>max-age=31536000; includeSubDomains</code>) in production.</li><li>Markdown rendered without raw HTML; links stripped from LLM reports.</li><li>No login wall, so read endpoints expose public views only.</li></ul>`) +
  `</div>` +
  card(7, 'Secrets', `<div class="g2" style="gap:0 6mm"><ul><li>Keys live <strong>only in the server environment</strong> (Render dashboard, <code>sync: false</code> in <code>render.yaml</code>); never committed, never sent to the VM or the browser.</li></ul><ul><li><code>core/config.py</code> is the single reader of env vars.</li><li><code>AGENT_SEED</code> fixes the agent address and wallet: keep it secret and stable.</li></ul></div>`) +
  card(8, 'Threats → mitigations', table(['Threat', 'Mitigation'], [
    ['Malicious code via prompt injection in a CSV', 'Runs in a throwaway VM with no secrets and PyPI-only egress'],
    ['Pasted link to an internal service', 'SSRF guard: https/443, public IPs only, no redirects'],
    ['Replay of an old payment tx', 'Age under 1 h + reused-tx check'],
    ['Leaking another user\'s data on the Console', 'Public view strips data for ASI:One jobs; charts need a token'],
    ['Flooding / cost abuse', 'Per-sender and per-IP rate limits, dedup, concurrency cap, timeouts'],
  ])),
];

// ---------------- 5. API ----------------
const api = [
  sec('DOC 05 · API', 'Console API contract', 'Served by <code>web/app.py</code> (FastAPI). JSON unless noted. No auth on read endpoints; no login wall.', '05') +
  card(1, 'Endpoints', table(['Method', 'Path', 'Body', 'Returns'], [
    ['GET', '<code>/api/health</code>', '–', '<code>{"status":"ok"}</code> (Render health check)'],
    ['GET', '<code>/api/config</code>', '–', 'runtime, planner, agent address, ASI:One chat URL, price "0.5 FET", limits (3 attempts, 60 s, 20 MB)'],
    ['GET', '<code>/api/datasets</code>', '–', 'sample datasets: id, name, description, rows, columns, preview, suggested_questions'],
    ['POST', '<code>/api/demo-jobs</code>', '<code>{"dataset","question"}</code>', '<code>201 {"id"}</code> · <code>429</code> rate-limited (3 / IP / 10 min) · <code>400</code> bad dataset / question (3–300 chars)'],
    ['POST', '<code>/api/demo-jobs/upload</code>', 'multipart CSV + question', '<code>201 {"id"}</code>; file ≤ 2 MB, kept in memory only'],
    ['GET', '<code>/api/jobs</code>', '–', '<code>{"jobs":[JobView…]}</code> newest first, max 30'],
    ['GET', '<code>/api/jobs/{id}</code>', '–', '<code>JobView</code> · <code>404</code>'],
    ['GET', '<code>/api/jobs/{id}/events</code>', '–', '<strong>SSE</strong>: <code>event: job</code> + <code>data: JobView</code> on every state change; closes after a terminal state'],
    ['GET', '<code>/api/jobs/{id}/charts/{name}</code>', '–', '<code>image/png</code> (demo jobs; ASI:One charts need the share token)'],
    ['GET', '<code>/api/stats</code>', '–', 'jobs_total, jobs_done, sandboxes_started, self_fixes, avg_seconds'],
    ['GET', '<code>/job/{id}</code>', '–', 'Console page for one job'],
    ['GET', '<code>/book/</code>', '–', 'Static DataDesk book (project tour)'],
  ])) +
  `<div class="g2">` +
  card(2, 'JobView', `<pre>{
  "id": "a1b2c3d4e5f6",
  "demo": true,
  "source": "console",     <span class="c">// or "asi1"</span>
  "state": "running",
  "terminal": false,
  "attempts": 1,
  "created_at": "2026-12-12T10:00:00+00:00",
  "history": [{"state","at","note"}],
  "chart_names": ["revenue_by_month.png"],
  "sandbox_id": "sbx_123",
  "runtime": "luxor",
  <span class="c">// demo jobs only:</span>
  "question", "dataset", "code",
  "stdout", "last_error", "report"
}</pre>`) +
  `<div style="display:flex;flex-direction:column;gap:3mm">` +
  card(3, 'States', `<p><code>received → quoted → awaiting_payment → paid → sandbox_starting → running ⇄ fixing → reporting → done</code></p><p>Side exits: <code>failed</code> (from any non-terminal), <code>refunded</code> (from failed, only if paid), <code>cancelled</code>. Demo jobs skip quoted / awaiting_payment / paid.</p>`) +
  card(4, 'Runtime modes (shown honestly)', `<ul><li><strong>luxor</strong>: <code>LUXOR_API_KEY</code> set → each job in a fresh Luxor microVM.</li><li><strong>local</strong>: no key, or Luxor unavailable → local subprocess, labelled in the UI, never presented as Luxor.</li><li><strong>planner asi1</strong> (<code>ASI1_API_KEY</code>) vs <strong>offline</strong> (built-in scripts for the samples).</li></ul>`) +
  card(5, 'Agent protocols (not HTTP)', `<ul><li><strong>Chat</strong>: <code>ChatMessage</code>, <code>ChatAcknowledgement</code>.</li><li><strong>Payment</strong>: <code>RequestPayment</code>, <code>CommitPayment</code>, <code>CompletePayment</code>, <code>CancelPayment</code>, <code>RejectPayment</code>.</li></ul>`) +
  `</div></div>`,
];

// ---------------- 6. Code style ----------------
const style = [
  sec('DOC 06 · CODE STYLE', 'How the code is written', 'Small, typed, boring Python. The rules the codebase already follows.', '06') +
  `<div class="g2">` +
  card(1, 'Language &amp; layout', `<ul><li><strong>Python 3.12</strong> (Render pins 3.12.8); <code>from __future__ import annotations</code>.</li><li>Three packages: <code>core/</code> (logic), <code>protocols/</code> (agent), <code>web/</code> (API + static Console).</li><li>Prompts live in <code>prompts/*.md</code> (scope, write_code, fix_code, report), not in code.</li></ul>`) +
  card(2, 'Small modules', `<ul><li>One job per file: states, job_runner, sandbox, local_sandbox, pool, planner, payments, store, charts, config, realtime.</li><li>Short functions; early returns over nesting.</li><li>Named constants for limits: <code>MAX_OUTPUT_BYTES</code>, <code>MAX_CHARTS</code>, <code>RATE_LIMIT</code>, <code>SENDER_LIMIT</code>, <code>MAX_AGE</code>.</li></ul>`) +
  card(3, 'Typed', `<ul><li>Type hints on public functions; <code>dict[str, Any]</code>, <code>X | None</code>.</li><li><code>Enum</code> for states (<code>JobState(str, Enum)</code>).</li><li><code>Protocol</code> types for swappable parts (<code>JobStore</code>, the planner interface) so tests inject fakes.</li><li>Dataclasses for records and limits.</li></ul>`) +
  card(4, 'Logging, not print', `<ul><li><code>log = logging.getLogger(__name__)</code> per module.</li><li><code>log.exception(...)</code> on unexpected errors, with truncated ids (e.g. <code>tx_hash[:12]</code>).</li><li><code>print()</code> belongs only in the analysis scripts that run in the VM, where stdout is the result.</li></ul>`) +
  card(5, 'Immutability where practical', `<ul><li><code>StateChange</code> is <code>@dataclass(frozen=True)</code>; history is append-only.</li><li>Settings are built once from env.</li><li><code>public_view()</code> builds a new dict; the job is never changed for display.</li><li><code>Job</code> is mutable but changes state only via <code>advance()</code>.</li></ul>`) +
  card(6, 'Errors', `<ul><li>Handle explicitly at each boundary: HTTP 400 / 404 / 429 with a clear <code>detail</code>.</li><li>Domain errors as types: <code>InvalidTransition(ValueError)</code>.</li><li>Best-effort side paths (realtime broadcast, refunds) never break a job; they log and report.</li><li>User-facing messages are plain and never leak internals.</li></ul>`) +
  `</div>` +
  card(7, 'Tests first', `<p>New behaviour starts with a failing pytest (RED), then the smallest change that passes (GREEN), then cleanup. External services (Luxor, ASI:One, the ledger) sit behind small interfaces, so tests use fakes and run offline. Code and security reviews before each commit.</p>`) +
  card(8, 'Example: the shape we like', `<pre><span class="a">def</span> can_advance(self, to: JobState) -&gt; bool:
    allowed = set(_TRANSITIONS.get(self.state, set()))
    <span class="a">if</span> self.demo:
        allowed |= _DEMO_EXTRA.get(self.state, set())
    <span class="a">if</span> to <span class="a">is</span> JobState.REFUNDED <span class="a">and not</span> self.paid:
        <span class="a">return</span> False
    <span class="a">return</span> to <span class="a">in</span> allowed</pre><p style="margin-top:1.2mm">Small, typed, pure, one rule per line, unit-tested in <code>tests/test_states.py</code>.</p>`),
];

// ---------------- 7. Testing ----------------
const testing = [
  sec('DOC 07 · TESTING', '75 tests, all offline', 'pytest suite under <code>tests/</code>. External services are faked, so the suite runs anywhere in seconds.', '07') +
  card(1, 'Suite map', table(['File', 'Tests', 'Area'], [
    ['<code>test_states.py</code>', '8', 'State machine: allowed and blocked transitions, demo shortcut, refund only when paid, public view'],
    ['<code>test_job_runner.py</code>', '8', 'Job runner loop: code → run → fix → report, attempt and time limits'],
    ['<code>test_payments.py</code>', '7', 'Payment verification on ledger data and receipts'],
    ['<code>test_pool.py</code>', '6', 'Warm VM pool'],
    ['<code>test_api.py</code>', '10', 'HTTP API endpoints and validation'],
    ['<code>test_agent_helpers.py</code>', '15', 'Agent helpers: sample pick, CSV link find, public-host check, report formatting, rate limit, dedup'],
    ['<code>test_store.py</code>', '7', 'Job store (memory and D1)'],
    ['<code>test_agent_flow.py</code>', '14', 'Agent end to end: chat, free job, payment request, verify, reject, refund, dedup, SLA'],
    ['<strong>Total</strong>', '<strong>75</strong>', ''],
  ])) +
  `<div class="g2">` +
  card(2, 'How to run', `<pre><span class="c"># once</span>
make install      <span class="c"># venv + requirements-dev.txt</span>

<span class="c"># every change</span>
make test         <span class="c"># .venv/bin/python -m pytest -q</span>

<span class="c"># one file / one keyword</span>
.venv/bin/python -m pytest tests/test_states.py -q
.venv/bin/python -m pytest -k refund -q</pre>`) +
  card(3, 'Principles', `<ul><li><strong>Tests first</strong> for every bug fix and feature.</li><li><strong>No network</strong>: Luxor, the ASI:One LLM, the ledger and D1 are faked.</li><li><strong>Arrange · Act · Assert</strong>, one behaviour per test, descriptive names.</li><li>Test the rule, not the wiring: the state table, limits and guards are small pure functions.</li></ul>`) +
  `</div>` +
  card(4, 'What the tests do not prove (yet)', `<ul><li><strong>Payments on testnet</strong>: verification and refunds are unit-tested; a real Dorado testnet payment has not been exercised yet.</li><li><strong>Luxor live</strong>: live Luxor runs are not yet confirmed (start-up fix just shipped); until then jobs use the labelled local fallback.</li><li><strong>D1 live</strong>: the database is created but not switched on.</li></ul>`) +
  card(5, 'Manual checks before a demo', `<ol><li><code>GET /api/health</code> returns <code>{"status":"ok"}</code>.</li><li>Run the sales sample on the Console: <code>fixing</code> after attempt 1, <code>done</code> after attempt 2.</li><li>Runtime badge matches reality (Luxor or the labelled fallback).</li><li>Send a sample keyword to the agent in ASI:One; get an acknowledgement and a report.</li></ol>`),
];

// ---------------- 8. AGENTS.md ----------------
const agents = [
  sec('DOC 08 · AGENTS.md', 'Instructions for AI coding agents', 'Read this before changing DataDesk. It applies to any coding assistant working in the repo.', '08') +
  card(1, 'Project context', `<p>DataDesk is a Fetch.ai agent (hired in ASI:One) plus a public Console, in <strong>one FastAPI process on Render</strong>. Jobs follow a 12-state machine; LLM-written pandas code runs in a <strong>single-use Luxor microVM</strong>, self-fixes up to 3 times, and returns a report with charts. Payments use the Fetch.ai payment protocol on Dorado testnet. Built solo for Merry Shipmas 2026.</p>`) +
  `<div class="g2">` +
  card(2, 'Source-of-truth docs', table(['File', 'Owns'], [
    ['<code>README.md</code>', 'what it is, run + deploy'],
    ['<code>docs/API.md</code>', 'HTTP contract, JobView, runtime modes'],
    ['<code>docs/PLAN.md</code>', 'plan, prize fit, risks'],
    ['<code>core/states.py</code>', 'states + transition table'],
    ['<code>prompts/*.md</code>', 'all LLM prompts'],
    ['<code>render.yaml</code>', 'hosting + env var names'],
    ['<code>shelled/SPEC.md</code>', 'Job Inspector spec'],
  ])) +
  card(3, 'Workflow', `<ol><li><strong>Inspect</strong>: read the files above and the code you will touch.</li><li><strong>Plan</strong>: the smallest change; list the affected tests.</li><li><strong>Implement</strong>: tests first, then code.</li><li><strong>Test</strong>: <code>make test</code> green.</li><li><strong>Review</strong>: code + security review of the diff.</li><li><strong>Document</strong>: update API.md / README when behaviour changes.</li></ol>`) +
  `</div>` +
  card(4, 'Working rules', `<div class="g2" style="gap:0 6mm"><ul>
    <li><strong>Never run LLM code outside a sandbox.</strong> The web process never executes model output.</li>
    <li><strong>Be honest about runtime.</strong> Never label a local run as Luxor; never claim payments or Luxor are verified live until they are.</li>
    <li><strong>State changes only via <code>Job.advance()</code>.</strong> Add new transitions to the table and its tests.</li>
    <li><strong>Privacy:</strong> ASI:One users' data never enters <code>public_view()</code>, logs or the store.</li></ul><ul>
    <li><strong>Secrets</strong> only from env via <code>core/config.py</code>; never commit them, never pass them to the VM.</li>
    <li><strong>Keep the SLA:</strong> nothing slow before the <code>ChatAcknowledgement</code>.</li>
    <li><strong>Small modules</strong>, typed, logging not print, named constants for limits.</li>
    <li><strong>Don't widen VM egress</strong> beyond PyPI or add inbound access.</li></ul></div>`) +
  `<div class="g2">` +
  card(5, 'Validation checklist', `<ul><li><code>make test</code> passes (75+ tests).</li><li>New behaviour has a test that failed first.</li><li>No secrets in the diff; <code>render.yaml</code> secrets stay <code>sync: false</code>.</li><li><code>/api/health</code> OK locally (<code>make run</code>).</li><li>Console sample job reaches <code>done</code>; runtime badge correct.</li><li>Report numbers trace back to printed output.</li></ul>`) +
  card(6, 'Definition of done', `<ul><li>Behaviour matches <code>docs/API.md</code> and the state table.</li><li>Tests and reviews done; CRITICAL / HIGH issues fixed.</li><li>Docs updated in the same change.</li><li>Deployed via git push → Render, health check green.</li><li>Status claims in docs and demos stay honest.</li></ul>`) +
  `</div>` +
  card(7, 'Do not', `<span class="pill red">invent numbers in reports</span><span class="pill red">store ASI:One user data</span><span class="pill red">log secrets or full tx hashes</span><span class="pill red">add inline scripts (CSP)</span><span class="pill red">skip the refund path for failed paid jobs</span><span class="pill red">push without green tests</span>`),
];

const SECTIONS = [
  ['PRD', 'Product, users, features, MVP scope, acceptance criteria', prd],
  ['Design System', 'Console look: colours, type, components, states, a11y', design],
  ['Architecture &amp; Data', 'System diagram, stack, lifecycle, Job model, D1 schema', arch],
  ['Security', 'Sandbox, privacy, SSRF, limits, payments, secrets', security],
  ['API', 'Endpoints, JobView, states, runtime modes, protocols', api],
  ['Code Style', 'Python 3.12, small typed modules, logging, immutability', style],
  ['Testing', '75 pytest tests, suite map, how to run', testing],
  ['AGENTS.md', 'Instructions for AI coding agents working in the repo', agents],
];

module.exports = function build() {
  const pages = [];
  pages.push({ label: 'COVER', body: `
    <div style="margin-top:20mm"><div style="font:700 8pt 'JetBrains Mono','DejaVu Sans Mono',monospace;letter-spacing:.2em;color:${C.red}">DATADESK · DOCUMENT PACK 1 OF 3</div>
    <h1 style="font-size:44pt;margin:5mm 0 4mm">The 8 docs</h1>
    <div style="font-size:12.5pt;max-width:165mm;line-height:1.5">DataDesk is an AI data analyst you can hire in ASI:One. Each job runs real Python in a single-use Luxor microVM, fixes its own errors (up to 3 attempts), and returns a short report with charts.</div></div>
    <div class="g2" style="margin-top:12mm">
      ${card(1, 'Live', `<div class="kv"><div>Console</div><div><code>datadesk-1k84.onrender.com</code></div><div>Agent</div><div><code style="font-size:6.4pt">agent1q03rpuqpe3aen22dym0w…</code></div><div>Code</div><div>GitHub (private for now)</div></div>`)}
      ${card(2, 'Event', `<div class="kv"><div>Hackathon</div><div>Merry Shipmas 2026</div><div>Main track</div><div>Fetch.ai "Get your agent hired"</div><div>Power-ups</div><div>Luxor Agent Cloud · Shelled AI</div></div>`)}
    </div>
    ${card(3, 'Inside', `<div class="g2" style="gap:0 6mm"><ol>${SECTIONS.slice(0, 4).map((s) => `<li><strong>${s[0]}</strong>: ${s[1]}</li>`).join('')}</ol><ol start="5">${SECTIONS.slice(4).map((s) => `<li><strong>${s[0]}</strong>: ${s[1]}</li>`).join('')}</ol></div>`)}
    <div style="margin-top:auto"><div class="note"><strong>Honest status, 12 Dec 2026:</strong> live site and agent running. The Luxor start-up fix just shipped and is not yet confirmed, so jobs run on the labelled fallback "local (Luxor unavailable)" until it is. Payments and refunds are built and unit-tested, not yet exercised on testnet. Cloudflare D1 is created, not switched on.</div></div>` });
  pages.push({ label: 'CONTENTS', body: '' });
  const starts = [];
  SECTIONS.forEach(([name, , ps]) => {
    starts.push(pages.length + 1);
    ps.forEach((b, i) => pages.push({ label: `${name.toUpperCase()}${ps.length > 1 ? ` · ${i + 1}/${ps.length}` : ''}`, body: b }));
  });
  pages[1].body = sec('CONTENTS', 'Table of contents', 'Eight docs, each starting on a new page. Every section is a set of numbered cards, one idea per card.', '') +
    `<div class="card" style="padding:2mm 5mm">${SECTIONS.map(([n, d], i) => `<div class="toc-row"><span class="badge">${String(i + 1).padStart(2, '0')}</span><span class="t">${n}</span><span class="d">${d}</span><span class="p">p. ${starts[i]}</span></div>`).join('')}</div>` +
    `<div class="g3">${card('A', 'Sources', '<p>Facts sheet of 12 Dec 2026, the repo code (<code>core/</code>, <code>protocols/</code>, <code>web/</code>), <code>docs/API.md</code>, <code>docs/PLAN.md</code>, <code>render.yaml</code>.</p>')}${card('B', 'Companion PDFs', '<p><strong>DataDesk-Workflow.pdf</strong>: journeys, state machine, sequence, self-fix, limits.</p><p><strong>DataDesk-Hosting-and-Tools.pdf</strong>: deployment, hosting, tools, env vars.</p>')}${card('C', 'Conventions', '<p><code>mono</code> = code, paths, states. Crimson badge = card number. Green / amber pills = status.</p>')}</div>`;
  return doc('The 8 docs', 'DataDesk — The 8 docs', pages);
};
