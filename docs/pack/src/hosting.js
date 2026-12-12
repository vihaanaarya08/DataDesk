const { C, MONO, card, sec, table, doc, svg, box, arrow, text } = require('./common');

function deployDiagram() {
  let b = '';
  // Render container
  b += `<rect x="200" y="16" width="320" height="372" rx="12" fill="#12141A" stroke="${C.red}" stroke-dasharray="6 4"/>`;
  b += text(214, 36, 'RENDER · free web service', { mono: 1, fs: 9.5, color: C.red, fw: 700, ls: 1 });
  b += text(214, 50, 'Blueprint render.yaml · Python 3.12.8 · one process', { mono: 1, fs: 8.4, color: '#9AA0AE' });
  b += box(220, 66, 280, 60, 'FastAPI + uvicorn', 'Console (static HTML/CSS/JS)|JSON API + Server-Sent Events');
  b += box(220, 146, 280, 60, 'Fetch.ai uAgent', 'started in the app lifespan|chat + payment protocols', { accent: 1 });
  b += box(220, 226, 280, 60, 'Job runner', 'states · planner · sandbox client|warm pool (1 VM) · payments');
  b += box(220, 306, 280, 62, 'In-memory job store', 'live today|health check: GET /api/health');
  b += arrow([[360, 126], [360, 144]], { grey: 1, both: 1 });
  b += arrow([[360, 206], [360, 224]], { grey: 1, both: 1 });
  b += arrow([[360, 286], [360, 304]], { grey: 1, both: 1 });
  // left
  b += box(10, 66, 150, 56, 'Browser', 'Console visitor / judge');
  b += box(10, 150, 150, 52, 'ASI:One user', 'asi1.ai chat');
  b += box(10, 232, 150, 52, 'Agentverse', 'mailbox · agent profile');
  b += box(10, 326, 150, 52, 'GitHub', 'code (private for now)');
  b += arrow([[160, 94], [218, 94]], { label: 'HTTPS / SSE', lx: 189, ly: 86 });
  b += arrow([[85, 202], [85, 230]], { label: 'chat', lx: 100, ly: 220, anchor: 'start' });
  b += arrow([[160, 258], [190, 258], [190, 176], [218, 176]], {});
  b += arrow([[160, 352], [198, 352]], { label: 'auto-deploy', lx: 179, ly: 344, grey: 0 });
  // right
  b += box(560, 30, 190, 56, 'ASI:One LLM API', 'asi1-mini · OpenAI-compatible');
  b += box(560, 106, 190, 62, 'Luxor Agent Cloud', 'microVM per job · 2 vCPU 2 GB|no inbound · PyPI egress', { accent: 1 });
  b += box(560, 188, 190, 56, 'Fetch.ai ledger', 'Dorado testnet · FET');
  b += box(560, 264, 190, 52, 'Cloudflare D1', 'created, not switched on', { dashed: 1 });
  b += box(560, 330, 190, 52, 'Cloudflare R2', 'optional chart storage', { dashed: 1 });
  b += arrow([[500, 236], [558, 60]], { label: 'prompts', lx: 528, ly: 120, anchor: 'end' });
  b += arrow([[500, 252], [558, 140]], {});
  b += arrow([[500, 176], [558, 214]], { label: 'verify / refund', lx: 530, ly: 186 });
  b += arrow([[500, 330], [558, 290]], { grey: 1, dashed: 1 });
  b += arrow([[500, 345], [558, 356]], { grey: 1, dashed: 1 });
  return svg(760, 396, b);
}

module.exports = function build() {
  const pages = [];
  pages.push({ label: 'COVER', body: `
    <div style="margin-top:20mm"><div style="font:700 8pt ${MONO};letter-spacing:.2em;color:${C.red}">DATADESK · DOCUMENT PACK 3 OF 3</div>
    <h1 style="font-size:44pt;margin:5mm 0 4mm">Hosting<br>&amp; tools</h1>
    <div style="font-size:12.5pt;max-width:165mm;line-height:1.5">Where every part of DataDesk runs, what it costs, what is switched on, and every tool used to build and ship it.</div></div>
    ${card(1, 'In this document', '<div class="g2" style="gap:0 6mm"><ol><li><strong>Deployment diagram</strong></li><li><strong>Hosting table</strong>: component, where, plan, status</li><li><strong>Tools</strong> by category</li></ol><ol start="4"><li><strong>Environment variables</strong> (names only)</li><li><strong>How a deploy happens</strong></li></ol></div>', 'style="margin-top:14mm"')}
    <div class="g3">
      ${card('', 'One service', '<p>Console, API, SSE and the Fetch.ai agent all run in one Render web service.</p>').replace('<span class="badge"></span>', '<span class="badge">R</span>')}
      ${card('', 'One VM per job', '<p>Luxor microVM, single use, destroyed after every job.</p>').replace('<span class="badge"></span>', '<span class="badge">L</span>')}
      ${card('', 'Testnet money', '<p>0.5 testnet FET per job after the free first one, on Dorado.</p>').replace('<span class="badge"></span>', '<span class="badge">F</span>')}
    </div>
    <div style="margin-top:auto"><div class="note"><strong>Honest status, 12 Dec 2026:</strong> the Render service and agent are live. Luxor start-up fix just shipped and is not yet confirmed; jobs run on the labelled fallback "local (Luxor unavailable)" until it is. Payments are built and unit-tested, not yet exercised on testnet. Cloudflare D1 is created, not switched on; R2 is optional.</div></div>` });

  pages.push({ label: 'DEPLOYMENT', body: sec('01 · DEPLOYMENT', 'Where everything runs', 'One Render web service in the middle; managed services around it. Dashed = not switched on / optional.', '01') +
    card(1, 'Deployment diagram', `<div class="diagram">${deployDiagram()}</div>`) +
    `<div class="g2">${card(2, 'Inbound', '<ul><li><strong>Browser</strong> → Render URL: Console, JSON API, SSE live updates.</li><li><strong>ASI:One</strong> → Agentverse mailbox → uAgent in the same process (chat + payment protocols).</li><li><strong>GitHub</strong> → Render: push to deploy.</li></ul>')}${card(3, 'Outbound', '<ul><li><strong>ASI:One LLM API</strong>: code, fixes and reports (12 s timeout).</li><li><strong>Luxor</strong>: create, upload, run, destroy microVMs (luxor-ai SDK 1.12).</li><li><strong>Fetch.ai ledger</strong>: verify payments, send refunds (Dorado testnet).</li><li><strong>Cloudflare D1 / R2</strong>: adapters ready; not switched on / optional.</li></ul>')}</div>` });

  pages.push({ label: 'HOSTING', body: sec('02 · HOSTING', 'Component by component', 'Costs are listed only where they are known; anything else is marked "not recorded".', '02') +
    card(1, 'Hosting table', table(['Component', 'Where', 'Plan / cost', 'Status'], [
      ['Console (website)', 'Render web service <code>datadesk</code>', 'Render free plan', '<span class="pill ok">live</span>'],
      ['JSON API + SSE', 'Same Render service (FastAPI)', 'included', '<span class="pill ok">live</span>'],
      ['Fetch.ai agent', 'Same Render service (uAgents 0.26.1, started in the app lifespan) + Agentverse mailbox', 'included', '<span class="pill ok">running</span> · search indexing 8–24 h'],
      ['Analysis sandbox', 'Luxor Agent Cloud microVMs (warm pool of 1)', 'not recorded (sponsor platform)', '<span class="pill warn">start-up fix shipped, not yet confirmed</span>'],
      ['Sandbox fallback', 'Local subprocess on the Render service, labelled "local (Luxor unavailable)"', 'included', '<span class="pill warn">in use until Luxor is confirmed</span>'],
      ['LLM', 'ASI:One API, <code>asi1-mini</code>', 'not recorded', '<span class="pill ok">wired</span>'],
      ['Payments', 'Fetch.ai payment protocol + Dorado testnet ledger', 'testnet FET (no real money)', '<span class="pill warn">built + unit-tested, not exercised on testnet</span>'],
      ['Job history', 'Cloudflare D1 (<code>jobs</code> table)', 'not recorded', '<span class="pill">created, not switched on</span>'],
      ['Chart storage', 'Cloudflare R2 (in-memory today)', 'not recorded', '<span class="pill">optional</span>'],
      ['Code', 'GitHub repository', '—', '<span class="pill">private for now</span>'],
      ['Job Inspector', 'Shelled AI (app.shelled.ai), from <code>shelled/SPEC.md</code>', '—', '<span class="pill">spec ready, built after judging</span>'],
      ['Usage telemetry', 'Merry Shipmas users endpoint (hashed sender ids)', '—', 'on when <code>MS_*</code> keys set'],
    ])) +
    card(2, 'Live links', `<div class="kv" style="grid-template-columns:22mm 1fr"><div>Console</div><div><code>https://datadesk-1k84.onrender.com</code></div><div>Health</div><div><code>/api/health</code></div><div>Book</div><div><code>/book/</code></div><div>Agent</div><div><code>agent1q03rpuqpe3aen22dym0w08eafyyfd4cn3z6mw6hw33kuh7fz5exykd9cl7z</code></div><div>ASI:One</div><div><code>asi1.ai/ai/&lt;agent address&gt;</code> (Agentverse indexing takes 8–24 h)</div></div>`) + `<div>${card(3, 'Free-plan notes', '<ul><li>One web service runs everything, so there is one thing to keep alive.</li><li>The agent address is fixed by <code>AGENT_SEED</code>, so redeploys keep the same address and wallet.</li><li>The in-memory store resets on restart; D1 is the planned fix.</li></ul>')}</div>` });

  pages.push({ label: 'TOOLS', body: sec('03 · TOOLS', 'Everything used to build and run it', 'Grouped by category. Versions from <code>requirements.txt</code> and <code>render.yaml</code>.', '03') +
    `<div class="g2">` +
    card(1, 'Runtime &amp; hosting', table(['Tool', 'Use'], [
      ['Render', 'free web service, Blueprint <code>render.yaml</code>'],
      ['Python 3.12.8', 'runtime'],
      ['FastAPI 0.168 + uvicorn 0.56', 'Console, API, SSE'],
      ['GitHub', 'code; push to deploy'],
    ])) +
    card(2, 'AI &amp; agents', table(['Tool', 'Use'], [
      ['Fetch.ai uAgents 0.26.1', 'the agent (uagents-core 0.4.12)'],
      ['Agentverse', 'mailbox + agent profile'],
      ['ASI:One', 'where users hire DataDesk (chat)'],
      ['ASI:One LLM <code>asi1-mini</code>', 'code, fixes, reports'],
      ['Fetch.ai payment protocol', 'RequestPayment → CommitPayment'],
      ['Dorado testnet ledger', 'payment checks + refunds'],
    ])) +
    card(3, 'Sandbox', table(['Tool', 'Use'], [
      ['Luxor Agent Cloud', 'single-use microVM per job'],
      ['luxor-ai SDK 1.12', 'create, upload, run, destroy'],
      ['Warm pool (<code>core/pool.py</code>)', 'keeps 1 VM ready'],
      ['Local sandbox', 'labelled fallback + local dev'],
    ])) +
    card(4, 'Data &amp; storage', table(['Tool', 'Use'], [
      ['In-memory store', 'job views (live today)'],
      ['Cloudflare D1', 'job history (created, not on)'],
      ['Cloudflare R2', 'chart storage (optional)'],
      ['Supabase Realtime', 'optional live broadcast; SSE is the default'],
    ])) +
    card(5, 'Libraries', table(['Library', 'Use'], [
      ['pandas 3.1, matplotlib 3.11', 'analysis + charts'],
      ['httpx 0.28', 'CSV fetch, ledger, D1 calls'],
      ['openai SDK', 'ASI:One OpenAI-compatible API'],
      ['boto3', 'R2 (S3-compatible)'],
      ['python-dotenv, python-multipart', 'local env, uploads'],
    ])) +
    card(6, 'Dev tooling', table(['Tool', 'Use'], [
      ['pytest + pytest-asyncio', '75 tests, <code>make test</code>'],
      ['Make', 'install · run · test · address'],
      ['Claude Code + ECC', 'skills and agents: TDD, code + security reviews'],
      ['Playwright (Chromium)', 'renders these PDFs'],
    ])) +
    `</div>` +
    card(7, 'Hackathon tooling', table(['Tool', 'Use'], [
      ['Merry Shipmas MCP', 'project tracking, next steps, deadlines; usage telemetry via <code>MS_PROJECT_ID</code> / <code>MS_INGEST_KEY</code>'],
      ['Shelled AI', 'companion "Job Inspector" state-machine visualiser, specced in <code>shelled/SPEC.md</code> (built after judging)'],
    ])) });

  const env = [
    ['<code>AGENT_SEED</code>', 'secret', 'fixes the agent address and wallet; keep stable'],
    ['<code>LUXOR_API_KEY</code>', 'secret', 'Luxor microVMs (without it: labelled local runtime)'],
    ['<code>ASI1_API_KEY</code>', 'secret', 'ASI:One LLM (without it: offline planner for samples)'],
    ['<code>PUBLIC_URL</code> / <code>RENDER_EXTERNAL_URL</code>', 'config', 'links in replies; Render provides the second'],
    ['<code>MS_PROJECT_ID</code>, <code>MS_INGEST_KEY</code>', 'secret', 'Merry Shipmas usage telemetry'],
    ['<code>CLOUDFLARE_ACCOUNT_ID</code>', 'config', 'D1 / R2 account'],
    ['<code>CLOUDFLARE_API_TOKEN</code>', 'secret', 'D1 access (needs D1 Edit)'],
    ['<code>D1_DATABASE_ID</code>', 'config', 'job history database (not switched on)'],
    ['<code>R2_BUCKET</code>, <code>R2_ACCESS_KEY_ID</code>, <code>R2_SECRET_ACCESS_KEY</code>', 'secret', 'optional chart storage'],
    ['<code>SUPABASE_URL</code>, <code>SUPABASE_ANON_KEY</code>, <code>SUPABASE_SERVICE_ROLE_KEY</code>', 'secret', 'optional realtime broadcast (in render.yaml)'],
  ];
  const cfg = [
    ['<code>PYTHON_VERSION</code>', '3.12.8'], ['<code>DATADESK_ENV</code>', 'production'], ['<code>AGENT_NAME</code>', 'datadesk'],
    ['<code>AGENT_MAILBOX</code>', 'true'], ['<code>AGENT_SLA_SECONDS</code>', '15'], ['<code>LLM_TIMEOUT_SECONDS</code>', '12'], ['<code>PRICE_FET</code>', '0.5'],
  ];
  pages.push({ label: 'ENV & DEPLOY', body: sec('04 · ENVIRONMENT &amp; DEPLOY', 'Configuration and shipping', 'Names only. Values live in the Render dashboard (<code>sync: false</code>) or a local <code>.env</code>, never in git.', '04') +
    card(1, 'Environment variables (set in the Render dashboard)', table(['Name', 'Kind', 'Purpose'], env)) +
    `<div class="g2">` + card(2, 'Plain config in <code>render.yaml</code>', table(['Name', 'Value'], cfg)) +
    card(3, 'Rules', '<ul><li>Read only in <code>core/config.py</code>.</li><li>Never sent to the browser or the Luxor VM.</li><li>Never committed; <code>.env</code> is local only.</li><li>Rotate anything that may have leaked.</li><li><code>AGENT_SEED</code> must never change, or the agent gets a new address and wallet.</li></ul>') + `</div>` +
    card(4, 'How a deploy happens', `<div class="diagram">${svg(760, 96, [
      box(5, 18, 130, 58, 'git push', 'to GitHub'),
      box(160, 18, 140, 58, 'Render Blueprint', 'reads render.yaml'),
      box(325, 18, 140, 58, 'Build', 'pip install -r|requirements.txt'),
      box(490, 18, 130, 58, 'Health check', 'GET /api/health', { accent: 1 }),
      box(645, 18, 110, 58, 'Live', 'Console + agent', { mint: 1 }),
      arrow([[135, 47], [158, 47]]), arrow([[300, 47], [323, 47]]), arrow([[465, 47], [488, 47]]), arrow([[620, 47], [643, 47]], { label: '200', lx: 631, ly: 40 }),
    ].join(''))}</div>
    <ol style="margin-top:2mm"><li><strong>Push</strong>: commit to the GitHub repo; Render auto-deploys the service.</li><li><strong>Build</strong>: <code>pip install -r requirements.txt</code> on Python 3.12.8.</li><li><strong>Start</strong>: <code>uvicorn web.app:app --host 0.0.0.0 --port $PORT</code>; the lifespan starts the uAgent in the same process.</li><li><strong>Health check</strong>: Render calls <code>/api/health</code> and switches traffic once it returns <code>{"status":"ok"}</code>.</li><li><strong>Verify</strong>: run a sample job on the Console and check the runtime badge is honest.</li></ol>`) });

  return doc('Hosting & tools', 'DataDesk — Hosting and Tools', pages);
};
