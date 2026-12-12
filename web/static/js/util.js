// Small DOM + formatting helpers. Everything that touches API strings goes
// through textContent / createTextNode, never innerHTML.

export const $ = (sel, root = document) => root.querySelector(sel);

/** Create an element: h('div', {class: 'x', dataset: {a: 1}}, 'text', child) */
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k === 'text') el.textContent = v;
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const c of children.flat()) {
    if (c === undefined || c === null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

export function svg(tag, attrs = {}) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) el.setAttribute(k, String(v));
  return el;
}

export const prefersReducedMotion = () =>
  window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function parseTime(s) {
  const t = Date.parse(s);
  return Number.isFinite(t) ? t : null;
}

export function fmtSeconds(sec) {
  if (!Number.isFinite(sec) || sec < 0) sec = 0;
  if (sec < 60) return `${sec.toFixed(1)} s`;
  const m = Math.floor(sec / 60);
  const s = Math.round(sec % 60);
  return `${m} min ${String(s).padStart(2, '0')} s`;
}

export function fmtAge(iso, now = Date.now()) {
  const t = parseTime(iso);
  if (t === null) return '';
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 10) return 'just now';
  if (s < 60) return `${s} s ago`;
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const hrs = Math.round(m / 60);
  if (hrs < 48) return `${hrs} h ago`;
  return `${Math.round(hrs / 24)} d ago`;
}

export function fmtClock(iso) {
  const t = parseTime(iso);
  if (t === null) return '--:--:--';
  const d = new Date(t);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
}

export const STATE_LABEL = {
  received: 'Received',
  quoted: 'Quoted',
  awaiting_payment: 'Awaiting payment',
  paid: 'Paid',
  sandbox_starting: 'Starting sandbox',
  running: 'Running code',
  fixing: 'Fixing an error',
  reporting: 'Writing report',
  done: 'Done',
  failed: 'Failed',
  refunded: 'Refunded',
  cancelled: 'Cancelled',
};

export const stateLabel = (s) => STATE_LABEL[s] || String(s || 'unknown');

export async function fetchJSON(url, opts = {}) {
  const res = await fetch(url, { headers: { Accept: 'application/json', ...(opts.headers || {}) }, ...opts });
  let body = null;
  try { body = await res.json(); } catch { body = null; }
  if (!res.ok) {
    const err = new Error((body && typeof body.detail === 'string' && body.detail) || `Request failed (${res.status})`);
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body;
}
