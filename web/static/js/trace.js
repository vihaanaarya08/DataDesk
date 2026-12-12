// The job "trace": the state machine drawn like a logic analyzer. One lane
// per state, time runs left to right, and the job's path steps between lanes.
// A self-fix shows up as a dip into the "fixing" lane and back.

import { svg, parseTime } from './util.js';

const BASE_LANES = ['received', 'sandbox_starting', 'running', 'fixing', 'reporting', 'done'];
const PAY_LANES = ['quoted', 'awaiting_payment', 'paid'];
const EXIT_LANES = ['failed', 'refunded', 'cancelled'];

const LANE_NAME = {
  received: 'received',
  quoted: 'quoted',
  awaiting_payment: 'awaiting pay',
  paid: 'paid',
  sandbox_starting: 'sandbox',
  running: 'running',
  fixing: 'fixing',
  reporting: 'reporting',
  done: 'done',
  failed: 'failed',
  refunded: 'refunded',
  cancelled: 'cancelled',
};

const STEPS = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];

function lanesFor(history) {
  const seen = new Set(history.map((h) => h.state));
  const lanes = ['received'];
  for (const l of PAY_LANES) if (seen.has(l)) lanes.push(l);
  lanes.push(...BASE_LANES.slice(1));
  for (const l of EXIT_LANES) if (seen.has(l)) lanes.push(l);
  return lanes;
}

function fmtTick(s) {
  if (s >= 60) return `${Math.floor(s / 60)}m${s % 60 ? String(Math.round(s % 60)).padStart(2, '0') : ''}`;
  return `${Number.isInteger(s) ? s : s.toFixed(1)}s`;
}

export function createTrace(container, { compact = false, maxAttempts = 3 } = {}) {
  const root = svg('svg', { class: 'trace-svg', role: 'img', 'aria-hidden': 'true', focusable: 'false' });
  container.append(root);
  let width = container.clientWidth || 600;
  let last = null;

  const ro = new ResizeObserver(() => {
    const w = container.clientWidth;
    if (w && Math.abs(w - width) > 1) {
      width = w;
      if (last) draw(...last);
    }
  });
  ro.observe(container);

  function draw(history, nowMs, opts = {}) {
    last = [history, nowMs, opts];
    while (root.firstChild) root.firstChild.remove();
    const narrow = width < 520;
    const laneH = compact ? (narrow ? 24 : 30) : narrow ? 28 : 34;
    const gutter = narrow ? 84 : compact ? 104 : 124;
    const padR = narrow ? 14 : 22;
    const top = 10;
    const lanes = lanesFor(history);
    const plotH = lanes.length * laneH;
    const H = top + plotH + 28;
    root.setAttribute('viewBox', `0 0 ${width} ${H}`);
    root.setAttribute('width', width);
    root.setAttribute('height', H);

    const pts = history
      .map((h) => ({ state: h.state, t: parseTime(h.at), note: h.note || '' }))
      .filter((p) => p.t !== null);
    if (!pts.length) return;
    const t0 = pts[0].t;
    const lastState = pts[pts.length - 1].state;
    const terminal = opts.terminal ?? ['done', 'failed', 'refunded', 'cancelled'].includes(lastState);
    const tEnd = terminal ? pts[pts.length - 1].t : Math.max(nowMs, pts[pts.length - 1].t);
    const elapsed = (tEnd - t0) / 1000;
    let span = opts.domain || Math.max(8, terminal ? elapsed * 1.04 : elapsed * 1.15 + 2);
    span = Math.max(span, elapsed);

    const x0 = gutter;
    const x1 = width - padR;
    const X = (t) => x0 + ((t - t0) / 1000 / span) * (x1 - x0);
    const Y = (state) => top + lanes.indexOf(state) * laneH + laneH / 2;
    const current = lastState;

    // Lanes
    const gLanes = svg('g', { class: 'tr-lanes' });
    lanes.forEach((l, i) => {
      const y = top + i * laneH + laneH / 2;
      const kind = EXIT_LANES.includes(l) ? 'exit' : l === 'done' ? 'ok' : l === 'fixing' ? 'fix' : '';
      if (i % 2 === 0) gLanes.append(svg('rect', { x: 0, y: top + i * laneH, width, height: laneH, class: 'tr-band' }));
      gLanes.append(svg('line', { x1: x0, x2: x1, y1: y, y2: y, class: `tr-guide ${kind}` }));
      const label = svg('text', { x: 12, y: y + 4, class: `tr-label ${kind} ${l === current ? 'is-current' : ''}` });
      label.textContent = LANE_NAME[l] || l;
      gLanes.append(label);
    });
    root.append(gLanes);

    // Time axis
    const step = STEPS.find((s) => span / s <= (narrow ? 4 : 8)) || 600;
    const gAxis = svg('g', { class: 'tr-axis' });
    for (let s = 0; s <= span + 1e-6; s += step) {
      const x = x0 + (s / span) * (x1 - x0);
      gAxis.append(svg('line', { x1: x, x2: x, y1: top, y2: top + plotH, class: 'tr-tick' }));
      const tx = svg('text', { x, y: top + plotH + 18, class: 'tr-ticklabel', 'text-anchor': s === 0 ? 'start' : 'middle' });
      tx.textContent = fmtTick(s);
      gAxis.append(tx);
    }
    root.append(gAxis);

    // Fix bands + segment durations
    const gNotes = svg('g', { class: 'tr-notes' });
    let runN = 0;
    pts.forEach((p, i) => {
      const tNext = i + 1 < pts.length ? pts[i + 1].t : tEnd;
      const xa = X(p.t);
      const xb = X(tNext);
      const y = Y(p.state);
      if (p.state === 'fixing') {
        gNotes.append(svg('rect', { x: xa, y: y - laneH / 2 + 3, width: Math.max(2, xb - xa), height: laneH - 6, rx: 4, class: 'tr-fixband' }));
      }
      const isLast = i === pts.length - 1;
      if (p.state === 'running') runN++;
      const w = xb - xa;
      const secs = `${((tNext - p.t) / 1000).toFixed(1)}s`;
      let label = '';
      if (p.state === 'running' && w > (narrow ? 64 : 84)) label = `try ${Math.min(runN, maxAttempts)}/${maxAttempts}${isLast ? '' : `  ${secs}`}`;
      else if (p.state === 'running' && w > 40) label = `${Math.min(runN, maxAttempts)}/${maxAttempts}`;
      else if (!isLast && w > (narrow ? 34 : 40)) label = secs;
      if (label) {
        const d = svg('text', { x: (xa + xb) / 2, y: y - 6, class: `tr-dur ${p.state === 'running' ? 'is-try' : ''}`, 'text-anchor': 'middle' });
        d.textContent = label;
        gNotes.append(d);
      }
    });
    root.append(gNotes);

    // The path itself
    let d = '';
    pts.forEach((p, i) => {
      const x = X(p.t);
      const y = Y(p.state);
      d += i === 0 ? `M${x},${y}` : `V${y}`;
      const tNext = i + 1 < pts.length ? pts[i + 1].t : tEnd;
      d += `H${X(tNext)}`;
    });
    const tone = lastState === 'done' ? 'ok' : EXIT_LANES.includes(lastState) ? 'bad' : 'live';
    root.append(svg('path', { d, class: `tr-path-glow ${tone}` }));
    root.append(svg('path', { d, class: `tr-path ${tone}` }));

    // Transition dots
    pts.forEach((p, i) => {
      if (i === 0) return;
      root.append(svg('circle', { cx: X(p.t), cy: Y(p.state), r: 2.6, class: `tr-node ${p.state}` }));
    });

    // Head
    const hx = X(tEnd);
    const hy = Y(lastState);
    if (!terminal) {
      root.append(svg('line', { x1: hx, x2: hx, y1: top, y2: top + plotH, class: 'tr-now' }));
      root.append(svg('circle', { cx: hx, cy: hy, r: 9, class: 'tr-head-ring' }));
    }
    root.append(svg('circle', { cx: hx, cy: hy, r: 4.5, class: `tr-head ${tone}` }));
  }

  return {
    update: draw,
    destroy() { ro.disconnect(); root.remove(); },
  };
}
