// Live updates for jobs. Order of preference:
//   1. Supabase Realtime broadcast (if /api/config gives a URL and anon key)
//   2. Server-Sent Events from /api/jobs/{id}/events
//   3. Polling /api/jobs/{id} every second
// Every path ends in the same callback with a JobView.

import { fetchJSON } from './util.js';

const SUPABASE_ESM = 'https://esm.sh/@supabase/supabase-js@2.49.4';
const CONNECT_TIMEOUT_MS = 5000;

let realtimePromise = null;
const realtimeListeners = new Set();

function withTimeout(promise, ms, what) {
  return Promise.race([
    promise,
    new Promise((_, reject) => setTimeout(() => reject(new Error(`${what} timed out`)), ms)),
  ]);
}

/**
 * Connect once to Supabase Realtime. Resolves to true when subscribed,
 * false when not configured or when anything fails within 5 s.
 */
export function initRealtime(config) {
  if (realtimePromise) return realtimePromise;
  const rt = config && config.realtime;
  if (!rt || !rt.supabase_url || !rt.anon_key) {
    realtimePromise = Promise.resolve(false);
    return realtimePromise;
  }
  realtimePromise = withTimeout((async () => {
    const mod = await import(/* @vite-ignore */ SUPABASE_ESM);
    const client = mod.createClient(rt.supabase_url, rt.anon_key, { auth: { persistSession: false } });
    const channel = client.channel(rt.channel || 'datadesk-jobs');
    await new Promise((resolve, reject) => {
      channel
        .on('broadcast', { event: 'job' }, ({ payload }) => {
          if (!payload || typeof payload !== 'object' || !payload.id) return;
          for (const fn of realtimeListeners) {
            try { fn(payload); } catch { /* a listener failing must not break others */ }
          }
        })
        .subscribe((status) => {
          if (status === 'SUBSCRIBED') resolve();
          else if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT' || status === 'CLOSED') reject(new Error(status));
        });
    });
    return true;
  })(), CONNECT_TIMEOUT_MS, 'Realtime').catch(() => false);
  return realtimePromise;
}

export function onRealtimeJob(fn) {
  realtimeListeners.add(fn);
  return () => realtimeListeners.delete(fn);
}

/**
 * Watch one job. Calls onJob(JobView) on every update and onMode(mode) when
 * the transport changes ('supabase' | 'sse' | 'polling' | 'closed').
 * Returns a stop() function.
 */
export function watchJob(id, { onJob, onMode, onError, config }) {
  let stopped = false;
  let es = null;
  let pollTimer = null;
  let safetyTimer = null;
  let unsubRealtime = null;
  let lastTerminal = false;
  const url = `/api/jobs/${encodeURIComponent(id)}`;

  const deliver = (job) => {
    if (stopped || !job || job.id !== id) return;
    lastTerminal = !!job.terminal;
    onJob(job);
    if (lastTerminal) finish();
  };

  const finish = () => {
    if (es) { es.close(); es = null; }
    clearTimeout(pollTimer);
    clearInterval(safetyTimer);
    if (unsubRealtime) { unsubRealtime(); unsubRealtime = null; }
    onMode && onMode('closed');
  };

  const fetchOnce = async () => {
    try {
      deliver(await fetchJSON(url));
      return true;
    } catch (err) {
      if (err.status === 404) {
        stopped = true;
        finish();
        onError && onError(err);
      }
      return false;
    }
  };

  const startPolling = () => {
    if (stopped || lastTerminal) return;
    onMode && onMode('polling');
    const tick = async () => {
      if (stopped || lastTerminal) return;
      await fetchOnce();
      if (!stopped && !lastTerminal) pollTimer = setTimeout(tick, 1000);
    };
    tick();
  };

  const startSSE = () => {
    if (stopped || lastTerminal) return;
    if (typeof EventSource === 'undefined') return startPolling();
    try {
      es = new EventSource(`${url}/events`);
    } catch {
      return startPolling();
    }
    onMode && onMode('sse');
    es.addEventListener('job', (e) => {
      try { deliver(JSON.parse(e.data)); } catch { /* ignore malformed event */ }
    });
    es.onerror = () => {
      if (es) { es.close(); es = null; }
      if (stopped || lastTerminal) return;
      // The stream may have closed right after a terminal state we have not
      // seen yet; polling picks that up either way.
      startPolling();
    };
  };

  (async () => {
    await fetchOnce();
    if (stopped || lastTerminal) return;
    const realtime = await initRealtime(config);
    if (stopped || lastTerminal) return;
    if (realtime) {
      onMode && onMode('supabase');
      unsubRealtime = onRealtimeJob(deliver);
      // Broadcasts are fire-and-forget, so a slow check covers a missed one.
      safetyTimer = setInterval(fetchOnce, 5000);
    } else {
      startSSE();
    }
  })();

  return () => {
    stopped = true;
    finish();
  };
}
