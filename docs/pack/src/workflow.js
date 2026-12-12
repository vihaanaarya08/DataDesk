const { C, MONO, card, sec, table, doc, svg, box, arrow, label, text } = require('./common');

// ---------- (c) state machine ----------
function stateDiagram() {
  const N = {};
  const node = (k, x, y, w, o = {}) => { N[k] = { x, y, w, h: 34, cx: x + w / 2 }; return box(x, y, w, 34, k, '', { fs: 11, ...o }); };
  let b = '';
  b += node('received', 15, 50, 110);
  b += node('quoted', 155, 50, 95);
  b += node('awaiting_payment', 280, 50, 150);
  b += node('paid', 460, 50, 80);
  b += node('sandbox_starting', 570, 50, 175);
  b += node('running', 570, 170, 175, { accent: 1 });
  b += node('reporting', 385, 170, 120);
  b += node('done', 215, 170, 100, { mint: 1 });
  b += node('fixing', 570, 290, 175, { amber: 1 });
  b += node('cancelled', 15, 170, 120);
  b += node('failed', 280, 390, 150, { accent: 1 });
  b += node('refunded', 520, 390, 120);
  // happy path
  b += arrow([[125, 67], [153, 67]]);
  b += arrow([[250, 67], [278, 67]]);
  b += arrow([[430, 67], [458, 67]]);
  b += arrow([[540, 67], [568, 67]]);
  b += arrow([[657, 84], [657, 168]]);
  b += arrow([[570, 187], [507, 187]]);
  b += arrow([[385, 187], [317, 187]]);
  b += arrow([[625, 204], [625, 288]], { label: 'code error', lx: 618, ly: 250, anchor: 'end' });
  b += arrow([[700, 288], [700, 206]], { label: 'retry', lx: 707, ly: 250, anchor: 'start' });
  // demo shortcut
  b += arrow([[70, 50], [70, 24], [657, 24], [657, 48]], { dashed: 1, grey: 1 });
  b += label(360, 19, 'demo jobs (Console) are free: received → sandbox_starting', 'middle', '#C9CCD4');
  // cancelled
  b += arrow([[60, 84], [60, 168]], { grey: 1 });
  b += arrow([[185, 84], [185, 128], [100, 128], [100, 168]], { grey: 1 });
  b += arrow([[300, 84], [300, 145], [128, 145], [128, 168]], { grey: 1 });
  b += label(140, 122, 'rejected / expired', 'start', '#9AA0AE');
  // failed bus
  b += `<rect x="15" y="236" width="525" height="34" rx="6" fill="none" stroke="#5A2A32" stroke-dasharray="3 3"/>`;
  b += text(25, 251, 'Any non-terminal state can go to failed:', { mono: 1, fs: 8.6, color: '#FF8090' });
  b += text(25, 263, 'received · quoted · awaiting_payment · paid · sandbox_starting · running · fixing · reporting', { mono: 1, fs: 8.2, color: '#9AA0AE' });
  b += arrow([[355, 270], [355, 388]], { label: 'error / timeout / 3 attempts used', lx: 362, ly: 330, anchor: 'start' });
  b += arrow([[445, 204], [445, 234]], { grey: 1 });
  b += arrow([[570, 312], [480, 312], [480, 270], [482, 272]], { grey: 1 });
  b += arrow([[430, 407], [518, 407]], { label: 'only if paid', lx: 474, ly: 400 });
  // legend
  b += `<rect x="660" y="385" width="10" height="10" rx="2" fill="none" stroke="#2E8F72"/>` + text(676, 394, 'success', { fs: 8.5 });
  b += `<rect x="660" y="401" width="10" height="10" rx="2" fill="none" stroke="#9A6B1E"/>` + text(676, 410, 'self-fix', { fs: 8.5 });
  b += `<rect x="660" y="417" width="10" height="10" rx="2" fill="none" stroke="${C.red}"/>` + text(676, 426, 'key / failure', { fs: 8.5 });
  return svg(760, 435, b);
}

// ---------- (d) sequence ----------
function sequence() {
  const L = ['User', 'ASI:One', 'DataDesk agent', 'Job runner', 'ASI:One LLM', 'Luxor VM', 'Fetch ledger'];
  const X = L.map((_, i) => 52 + i * 109);
  const msgs = [
    [0, 1, 'question + sample keyword or https CSV link'],
    [1, 2, 'ChatMessage (via Agentverse mailbox)'],
    [2, 1, 'ChatAcknowledgement (instant)', 'g'],
    [2, 1, 'RequestPayment 0.5 FET (first job: free, skipped)'],
    [1, 2, 'CommitPayment (tx hash)'],
    [2, 6, 'check tx: recipient, ≥ 0.5 FET, < 1 h, not reused'],
    [6, 2, 'tx details', 'g'],
    [2, 1, 'CompletePayment (else CancelPayment)'],
    [2, 3, 'run job (data + question)'],
    [3, 5, 'take warm VM or create · upload CSV'],
    [3, 4, 'write pandas code (column names + few rows)'],
    'LOOP',
    [3, 5, 'run analysis (≤ 60 s)'],
    [5, 3, 'stdout · error · chart PNGs', 'g'],
    [3, 4, 'on error: fix code with the error text'],
    'ENDLOOP',
    [3, 4, 'write report from printed output only'],
    [3, 5, 'destroy VM'],
    [3, 2, 'job done / failed', 'g'],
    [2, 1, 'if > 15 s: "still crunching" + live link', 'd'],
    [2, 1, 'report + chart links + footer'],
    [2, 6, 'refund (failed paid jobs only)', 'd'],
    [1, 0, 'answer shown in chat', 'g'],
  ];
  let y = 46; let b = '';
  const rowH = 28;
  const total = msgs.length * rowH + 60;
  L.forEach((n, i) => {
    b += box(X[i] - 50, 6, 100, 28, n, '', { fs: 10, accent: i === 2 || i === 3 });
    b += `<line x1="${X[i]}" y1="34" x2="${X[i]}" y2="${total}" stroke="#3A3E4A" stroke-dasharray="3 4"/>`;
  });
  let loopTop = 0;
  msgs.forEach((m) => {
    if (m === 'LOOP') { loopTop = y - 8; y += 22; return; }
    if (m === 'ENDLOOP') {
      b += `<rect x="${X[3] - 30}" y="${loopTop}" width="${X[5] - X[3] + 80}" height="${y - loopTop - 6}" rx="6" fill="none" stroke="#9A6B1E" stroke-dasharray="4 3"/>`;
      b += text(X[3] - 24, loopTop + 10, 'loop · up to 3 attempts', { mono: 1, fs: 8.4, color: '#FFB547' });
      y += 6; return;
    }
    const [a, z, t, kind] = m;
    const dir = z > a ? 1 : -1;
    b += arrow([[X[a] + dir * 2, y], [X[z] - dir * 3, y]], { grey: kind === 'g', dashed: kind === 'd' || kind === 'g' });
    const lx = (X[a] + X[z]) / 2;
    const tw = t.length * 5.6 + 8;
    b += `<rect x="${lx - tw / 2}" y="${y - 14}" width="${tw}" height="12" rx="2" fill="#101217"/>`;
    b += `<text x="${lx}" y="${y - 4}" text-anchor="middle" fill="#D2D4DA" font-size="9.3" font-family="${MONO}">${t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')}</text>`;
    y += rowH;
  });
  return svg(760, total + 4, b);
}

// ---------- (e) self-fix loop mini diagram ----------
function loopDiagram() {
  let b = '';
  b += box(5, 20, 120, 46, 'write_code', 'preview only');
  b += box(160, 20, 120, 46, 'run in VM', '≤ 60 s', { accent: 1 });
  b += box(315, 20, 120, 46, 'error?', 'traceback');
  b += box(470, 20, 120, 46, 'reporting', 'from stdout', { mint: 1 });
  b += box(315, 100, 120, 46, 'fix_code', 'code + error', { amber: 1 });
  b += box(160, 100, 120, 46, 'failed', 'after attempt 3', { dashed: 1 });
  b += arrow([[125, 43], [158, 43]]);
  b += arrow([[280, 43], [313, 43]]);
  b += arrow([[435, 43], [468, 43]], { label: 'no', lx: 452, ly: 37 });
  b += arrow([[375, 66], [375, 98]], { label: 'yes', lx: 390, ly: 86 });
  b += arrow([[315, 115], [292, 115], [220, 68]], { label: 'attempt < 3', lx: 250, ly: 88, anchor: 'end' });
  b += arrow([[340, 146], [340, 160], [220, 160], [220, 148]], { grey: 1, dashed: 1, label: 'attempt = 3', lx: 280, ly: 172 });
  return svg(600, 178, b);
}

module.exports = function build() {
  const pages = [];
  pages.push({ label: 'COVER', body: `
    <div style="margin-top:20mm"><div style="font:700 8pt ${MONO};letter-spacing:.2em;color:${C.red}">DATADESK · DOCUMENT PACK 2 OF 3</div>
    <h1 style="font-size:44pt;margin:5mm 0 4mm">The workflow,<br>end to end</h1>
    <div style="font-size:12.5pt;max-width:165mm;line-height:1.5">From a question in ASI:One to a report with charts: every step, every state, every message, and the self-fix loop that makes the numbers real.</div></div>
    ${card(1, 'In this document', `<div class="g2" style="gap:0 6mm"><ol><li><strong>User journey in ASI:One</strong>: ask → ack → pay → VM → code → fix → report → refund</li><li><strong>Console journey</strong>: sample or upload → live states → report</li><li><strong>State machine</strong>: all 12 states and allowed transitions</li></ol><ol start="4"><li><strong>Sequence diagram</strong>: User, ASI:One, agent, job runner, LLM, Luxor VM, ledger</li><li><strong>Self-fix loop</strong>: the real sales example</li><li><strong>Timing &amp; limits</strong></li></ol></div>`, 'style="margin-top:14mm"')}
    <div class="g3">
      ${card('', '12 states', '<p>received → … → done, plus failed, refunded, cancelled.</p>').replace('<span class="badge"></span>', '<span class="badge">S</span>')}
      ${card('', '3 attempts', '<p>Errors go back to the LLM, which fixes the code and reruns it.</p>').replace('<span class="badge"></span>', '<span class="badge">F</span>')}
      ${card('', '15 s SLA', '<p>Instant ack; "still crunching" + live link if the job runs longer.</p>').replace('<span class="badge"></span>', '<span class="badge">T</span>')}
    </div>
    <div style="margin-top:auto"><div class="note"><strong>Honest status, 12 Dec 2026:</strong> the flow below is built and running. Luxor runs are not yet confirmed live (start-up fix just shipped; until confirmed, jobs run on the labelled fallback "local (Luxor unavailable)"). The payment steps are built and unit-tested but not yet exercised on testnet.</div></div>` });

  // (a) ASI:One journey
  const steps = [
    ['Ask', 'In ASI:One the user asks a data question with a sample keyword (sales, SaaS churn, support CSAT) or a public https CSV link. The message reaches the agent through the Agentverse mailbox (chat protocol).'],
    ['Instant acknowledgement', 'The agent replies at once with <code>ChatAcknowledgement</code>. Repeated messages are dropped (dedup) and each sender is limited to 6 jobs per 10 minutes.'],
    ['Data check', 'A sample is loaded from the catalogue, or the link is fetched through the SSRF guard (https/443, public IPs only, no redirects, ≤ 20 MB).'],
    ['Free first job, or a payment request', 'The first job per sender is free (states run <code>quoted → awaiting_payment → paid</code> with "waived"). After that the agent sends <code>RequestPayment</code> for 0.5 testnet FET. <code>RejectPayment</code> → <code>cancelled</code>.'],
    ['Verify on the ledger', 'On <code>CommitPayment</code> the tx is checked on the Fetch.ai Dorado testnet: recipient = agent wallet, amount ≥ 0.5 FET, under 1 h old, not used before. Pass → <code>CompletePayment</code> and <code>paid</code>; fail → <code>CancelPayment</code>.'],
    ['Sandbox', '<code>sandbox_starting</code>: the job takes the warm Luxor microVM (the pool keeps 1 ready) or starts a new one: 2 vCPU, 2 GB, no inbound, egress only to PyPI. The CSV is uploaded.'],
    ['Code', '<code>running</code>: the ASI:One LLM (asi1-mini, 12 s timeout) writes pandas + matplotlib code from a small preview (column names + a few rows). The code runs in the VM, at most 60 s.'],
    ['Self-fix', 'If the script errors: <code>fixing</code>. The error goes back to the LLM, which returns fixed code; rerun. Up to 3 attempts in total.'],
    ['Report', '<code>reporting</code>: the LLM writes a short report from the printed output only, so every number comes from code. Links are stripped from the report.'],
    ['Reply', 'The user gets the report, chart links (secret share token) and a footer: job id, runtime, attempts, seconds. If the job passes 15 s, a "still crunching" note with a live link comes first.'],
    ['VM destroyed', 'The microVM is destroyed after every job, success or failure. Nothing from the job stays in it.'],
    ['Refund if it failed', 'A paid job that ends in <code>failed</code> is refunded on-chain to the payer and moves to <code>refunded</code>. If the refund fails, the user is told it will be returned manually, with the job id.'],
  ];
  pages.push({ label: 'A · ASI:ONE JOURNEY', body: sec('A · USER JOURNEY', 'Hiring DataDesk in ASI:One', 'Twelve steps from question to answer. Built and running; payment steps unit-tested, not yet exercised on testnet.', 'A') +
    `<div class="card">${steps.map((s, i) => `<div class="step"><div class="n">${String(i + 1).padStart(2, '0')}</div><div><span class="t">${s[0]}.</span> ${s[1]}</div></div>`).join('')}</div>` +
    `<div class="g2">${card(1, 'What the user sees', '<pre>### datadesk report\n\nMarch revenue fell 17.4% ($232,403) ...\n\n**Charts:**\n- revenue_by_month.png\n\n_I hit an error on the first try and fixed\nit myself (2 attempts)._\n\n`agent: datadesk | job: … | runtime: … |\n attempts: 2 | …s`</pre>')}${card(2, 'If it fails', `<pre>### datadesk couldn't finish this one\n\nReason: Code still failing after 3 attempts.\n\nTry a narrower question, or check the file\nis a plain CSV.\n\nYour payment has been sent back to your\nwallet (refund tx …).</pre><p style="margin-top:1.2mm">Every failure still gets a reply.</p>`)}</div>` });

  // (b) Console journey
  const cSteps = [
    ['Open the Console', 'Public URL, no login. The header shows the real runtime (Luxor, or the labelled local fallback) and a light/dark toggle.'],
    ['Pick a sample or upload', 'Choose a dataset card (sales, SaaS churn, support CSAT) and a suggested question, or upload your own CSV (≤ 2 MB, kept in memory only) and type a question (3–300 chars).'],
    ['Run', '<code>POST /api/demo-jobs</code> or <code>/api/demo-jobs/upload</code> returns <code>201 {id}</code>. Limit: 3 demo jobs per IP per 10 minutes (<code>429</code> after that).'],
    ['Watch it live', 'The browser opens <code>GET /api/jobs/{id}/events</code> (Server-Sent Events). Every state change pushes a JobView; the state trace, live terminal (code, output, errors) and charts redraw.'],
    ['Free path', 'Demo jobs skip pricing: <code>received → sandbox_starting → running (⇄ fixing) → reporting → done</code>.'],
    ['Report', 'The Markdown report and charts appear; charts open in a lightbox. The stream closes after a terminal state, and the job shows in the recent-jobs feed.'],
  ];
  pages.push({ label: 'B · CONSOLE JOURNEY', body: sec('B · CONSOLE JOURNEY', 'Watching a job on the Console', 'The public site shows the same engine, with every state, the code and the self-fix in view.', 'B') +
    `<div class="card">${cSteps.map((s, i) => `<div class="step"><div class="n">${String(i + 1).padStart(2, '0')}</div><div><span class="t">${s[0]}.</span> ${s[1]}</div></div>`).join('')}</div>` +
    card(1, 'Console flow', `<div class="diagram">${svg(760, 120, [
      box(5, 30, 120, 56, 'Pick / upload', 'sample or CSV'),
      box(160, 30, 120, 56, 'POST', '/api/demo-jobs'),
      box(315, 30, 130, 56, 'SSE stream', '/api/jobs/{id}/events', { accent: 1 }),
      box(480, 30, 120, 56, 'Trace + terminal', 'states · code · output'),
      box(635, 30, 120, 56, 'Report', 'charts · feed', { mint: 1 }),
      arrow([[125, 58], [158, 58]]), arrow([[280, 58], [313, 58]], { label: '201 {id}', lx: 297, ly: 50 }),
      arrow([[445, 58], [478, 58]], { label: 'event: job', lx: 462, ly: 50 }), arrow([[600, 58], [633, 58]]),
      text(380, 112, 'one event per state change · stream closes after a terminal state', { anchor: 'middle', mono: 1, fs: 8.6, color: '#9AA0AE' }),
    ].join(''))}</div>`) +
    `<div class="g2">${card(2, 'Public vs private', '<p>Console (demo) jobs show the question, code, output, errors, report and charts. Jobs hired in ASI:One appear in the feed with their state only; their data, code and charts stay private.</p>')}${card(3, 'Same engine', '<p>Both paths use the same job runner, state machine, sandbox and planner. Only the entry (HTTP vs chat protocol) and pricing differ.</p>')}</div>` });

  // (c) State machine
  pages.push({ label: 'C · STATE MACHINE', body: sec('C · STATE MACHINE', 'All 12 states', 'From <code>core/states.py</code>. Every change goes through <code>Job.advance()</code>, which rejects anything not in this table.', 'C') +
    card(1, 'Diagram', `<div class="diagram">${stateDiagram()}</div>`) +
    `<div class="g2">` + card(2, 'Allowed transitions (exact table)', table(['From', 'To'], [
      ['<code>received</code>', 'quoted · failed · cancelled · <em>sandbox_starting (demo only)</em>'],
      ['<code>quoted</code>', 'awaiting_payment · cancelled · failed'],
      ['<code>awaiting_payment</code>', 'paid · cancelled · failed'],
      ['<code>paid</code>', 'sandbox_starting · failed'],
      ['<code>sandbox_starting</code>', 'running · failed'],
      ['<code>running</code>', 'fixing · reporting · failed'],
      ['<code>fixing</code>', 'running · failed'],
      ['<code>reporting</code>', 'done · failed'],
      ['<code>failed</code>', 'refunded <em>(only if paid)</em>'],
      ['<code>done</code> · <code>refunded</code> · <code>cancelled</code>', 'none (terminal)'],
    ])) + `<div style="display:flex;flex-direction:column;gap:3mm">` +
    card(3, 'Rules', '<ul><li><code>TERMINAL</code> = done, refunded, cancelled. The public view also marks <code>failed</code> as terminal for the Console.</li><li>Entering <code>paid</code> sets <code>job.paid = True</code>; <code>refunded</code> is blocked unless it is set.</li><li>Free first job: <code>quoted → awaiting_payment ("waived") → paid</code>.</li><li>Expired payment request → <code>cancelled</code>.</li></ul>') +
    card(4, 'History', '<p>Every change appends a frozen <code>StateChange(state, at, note)</code>, e.g. note "attempt 2" on <code>running</code>, "0.5 FET" on <code>quoted</code>. The Console trace is drawn from this history.</p>') +
    `</div></div>` });

  // (d) Sequence
  pages.push({ label: 'D · SEQUENCE', body: sec('D · SEQUENCE', 'One paid job, message by message', 'Solid = request, grey dashed = reply, red dashed = conditional. For the first (free) job the payment messages are skipped.', 'D') +
    card(1, 'Sequence diagram', `<div class="diagram">${sequence()}</div>`) +
    `<div class="g3">${card(2, 'Before anything slow', '<p>The acknowledgement goes out before any download, LLM call or VM work, so ASI:One always gets a fast first response.</p>')}${card(3, 'Inside the loop', '<p>Only the code and a small preview go to the LLM; the full data stays in the VM. Each run returns stdout, the error and chart PNGs.</p>')}${card(4, 'After the reply', '<p>The VM is destroyed. For a failed paid job, the agent sends the FET back on Dorado testnet and the job moves to <code>refunded</code>.</p>')}</div>` });

  // (e) Self-fix
  pages.push({ label: 'E · SELF-FIX', body: sec('E · SELF-FIX LOOP', 'The real sales example', 'The sales sample deliberately fails on the first attempt to show the agent fixing its own code.', 'E') +
    card(1, 'Loop', `<div class="diagram">${loopDiagram()}</div>`) +
    `<div class="g2">` +
    card(2, 'Attempt 1 · date left as text', `<pre><span class="c"># running · note "attempt 1"</span>
df = pd.read_csv("sales.csv")
df["month"] = df["date"].dt.month
...</pre><pre style="margin-top:2mm"><span class="r">AttributeError: Can only use .dt accessor
with datetimelike values</span></pre><p style="margin-top:1.2mm">State → <code>fixing</code>. The error text and the code go back to the LLM with the same preview.</p>`) +
    card(3, 'Attempt 2 · fixed', `<pre><span class="c"># running · note "attempt 2"</span>
df = pd.read_csv("sales.csv")
<span class="g">df["date"] = pd.to_datetime(df["date"],
                            format="%Y-%m-%d")</span>
df["month"] = df["date"].dt.month
...</pre><p style="margin-top:1.2mm">Runs cleanly → <code>reporting → done</code>. The fix prompt names this exact case: convert with <code>pd.to_datetime(..., errors="coerce")</code> before any <code>.dt</code> call.</p>`) +
    `</div>` +
    card(4, 'Report numbers (from the printed output)', table(['Finding', 'Number'], [
      ['March revenue vs February', '<strong>−17.4%</strong> (−$232,403)'],
      ['West · Electronics', '<strong>−$197,900</strong>, 85% of the drop'],
      ['Cause', '10-day stockout, 10–19 March'],
      ['Online channel', '<strong>+23.3%</strong>'],
      ['April vs March', '<strong>+36.9%</strong> rebound'],
    ])) +
    `<div class="g2">${card(5, 'Why it matters', '<p>Real data is messy: dates as text, odd column names, missing values. A one-shot code generator fails on these; DataDesk reads the error and fixes it, the way an analyst would.</p>')}${card(6, 'What the user sees', '<p>On the Console: <code>running → fixing → running → reporting → done</code> in the trace, with the earlier error kept under "# earlier error, fixed by the agent". In ASI:One: "I hit an error on the first try and fixed it myself (2 attempts)."</p>')}</div>` });

  // (f) limits
  pages.push({ label: 'F · TIMING & LIMITS', body: sec('F · TIMING &amp; LIMITS', 'Every number that bounds a job', 'Values from <code>render.yaml</code>, <code>core/job_runner.py</code>, <code>core/sandbox.py</code>, <code>core/pool.py</code>, <code>core/payments.py</code>, <code>web/app.py</code> and <code>protocols/agent_factory.py</code>.', 'F') +
    card(1, 'Core limits', table(['Limit', 'Value', 'Where', 'What happens at the limit'], [
      ['Reply SLA', '<strong>15 s</strong>', '<code>AGENT_SLA_SECONDS</code>', '"still crunching" + live link, then the report as a second message'],
      ['LLM timeout', '<strong>12 s</strong>', '<code>LLM_TIMEOUT_SECONDS</code>', 'the LLM call times out'],
      ['Per run', '<strong>60 s</strong>', '<code>run_timeout_s</code>', 'the run stops and counts as a failed attempt'],
      ['Per job', '<strong>240 s</strong>', '<code>job_deadline_s</code>', '"Took longer than 240s, so I stopped it." → <code>failed</code>'],
      ['Attempts', '<strong>3</strong>', '<code>max_attempts</code>', '"Code still failing after 3 attempts." → <code>failed</code>'],
      ['Concurrent jobs', '<strong>4</strong>', '<code>max_concurrent</code>', 'further jobs wait for a free slot'],
      ['File size', '<strong>20 MB</strong>', '<code>max_file_bytes</code>, CSV links', 'download refused'],
    ])) +
    card(2, 'Supporting limits', table(['Limit', 'Value', 'Where'], [
      ['Console upload', '2 MB, in memory only', '<code>web/app.py</code>'],
      ['Console demo jobs', '3 per IP per 10 min', '<code>web/app.py</code>'],
      ['ASI:One jobs', '6 per sender per 10 min', '<code>protocols/agent_factory.py</code>'],
      ['Message dedup', 'last 2,000 message ids', '<code>protocols/agent_factory.py</code>'],
      ['Question length', '3–300 characters', '<code>web/app.py</code>'],
      ['Data preview to LLM', '2,000 bytes', '<code>core/job_runner.py</code>'],
      ['VM size', '2 vCPU · 2 GB · max 10 min', '<code>core/sandbox.py</code>'],
      ['Warm pool', '1 VM ready, recycled after 480 s idle', '<code>core/pool.py</code>'],
      ['Sandbox output', 'stdout 200 KB · ≤ 5 charts · 2 MB each', '<code>core/sandbox.py</code>'],
      ['Payment', '≥ 0.5 FET · tx under 1 h old · not reused', '<code>core/payments.py</code>'],
      ['Recent jobs list', '30 newest', '<code>/api/jobs</code>'],
    ])) +
    `<div class="g2">${card(3, 'Also counted as an error', '<p>A script that runs but prints nothing ("Print the findings."), or an empty answer from the model, is treated like a crash: it uses an attempt and goes through <code>fixing</code>. The 240 s job deadline is the hard stop over everything.</p>')}${card(4, 'Tunable by env', '<p><code>AGENT_SLA_SECONDS</code>, <code>LLM_TIMEOUT_SECONDS</code>, <code>PRICE_FET</code>, <code>WARM_SANDBOXES</code> are read from the environment; the rest are constants in code.</p>')}</div>` });

  return doc('Workflow', 'DataDesk — Workflow', pages);
};
