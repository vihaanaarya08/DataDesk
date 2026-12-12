// "Upload your own CSV" card: drag and drop or file picker, client-side
// checks (2 MB, .csv/.tsv) and a preview parsed with a small CSV parser.

import { h } from './util.js';

export const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;

/** Small RFC 4180-style parser: quotes, doubled quotes, CRLF. Stops after maxRows. */
export function parseCSV(text, delimiter = ',', maxRows = Infinity) {
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;
  let i = 0;
  const n = text.length;
  while (i < n && rows.length < maxRows) {
    const c = text[i];
    if (inQuotes) {
      if (c === '"') {
        if (text[i + 1] === '"') { field += '"'; i += 2; continue; }
        inQuotes = false; i++; continue;
      }
      field += c; i++; continue;
    }
    if (c === '"' && field === '') { inQuotes = true; i++; continue; }
    if (c === delimiter) { row.push(field); field = ''; i++; continue; }
    if (c === '\r') { i++; continue; }
    if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; i++; continue; }
    field += c; i++;
  }
  if (rows.length < maxRows && (field !== '' || row.length)) { row.push(field); rows.push(row); }
  return rows;
}

function guessDelimiter(name, firstLine) {
  if (/\.tsv$/i.test(name)) return '\t';
  const counts = { ',': 0, ';': 0, '\t': 0 };
  for (const ch of firstLine) if (ch in counts) counts[ch]++;
  return Object.entries(counts).sort((a, b) => b[1] - a[1])[0][1] > 0
    ? Object.entries(counts).sort((a, b) => b[1] - a[1])[0][0]
    : ',';
}

const fmtBytes = (b) => (b < 1024 ? `${b} B` : b < 1024 * 1024 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1024 / 1024).toFixed(2)} MB`);

const uploadIcon = () => {
  const ns = 'http://www.w3.org/2000/svg';
  const s = document.createElementNS(ns, 'svg');
  s.setAttribute('viewBox', '0 0 24 24');
  s.setAttribute('class', 'up-icon');
  s.setAttribute('aria-hidden', 'true');
  const p = document.createElementNS(ns, 'path');
  p.setAttribute('d', 'M12 15V4m0 0L7.5 8.5M12 4l4.5 4.5M4.5 14v4.5a1.5 1.5 0 001.5 1.5h12a1.5 1.5 0 001.5-1.5V14');
  p.setAttribute('fill', 'none');
  p.setAttribute('stroke', 'currentColor');
  p.setAttribute('stroke-width', '1.7');
  p.setAttribute('stroke-linecap', 'round');
  p.setAttribute('stroke-linejoin', 'round');
  s.append(p);
  return s;
};

/**
 * Build the upload card. onSelect({file, columns, rows, rowCount}) is called
 * with a valid file; onInvalid() when a file is rejected.
 */
export function createUploadCard({ onSelect, onInvalid }) {
  const input = h('input', { type: 'file', id: 'upload-input', accept: '.csv,.tsv,text/csv,text/tab-separated-values', 'aria-describedby': 'upload-hint upload-error' });
  const title = h('span', { class: 'up-title' }, 'Upload your own CSV');
  const hint = h('span', { class: 'up-hint', id: 'upload-hint' }, 'Drop a .csv or .tsv here, or choose a file. Up to 2 MB.');
  const fileLine = h('span', { class: 'up-file' });
  const previewBox = h('span', { class: 'up-preview' });
  const error = h('span', { class: 'up-error', id: 'upload-error', role: 'alert' });
  const card = h('label', { class: 'upload-card', for: 'upload-input' }, input, uploadIcon(), title, hint, fileLine, previewBox, error);

  const reject = (msg) => {
    error.textContent = msg;
    input.value = '';
    onInvalid && onInvalid();
  };

  async function take(file) {
    error.textContent = '';
    if (!file) return;
    if (!/\.(csv|tsv)$/i.test(file.name)) return reject(`${file.name} is not a .csv or .tsv file.`);
    if (file.size > MAX_UPLOAD_BYTES) return reject(`${file.name} is ${fmtBytes(file.size)}. The limit is 2 MB.`);
    if (file.size === 0) return reject(`${file.name} is empty.`);
    let text;
    try { text = await file.text(); } catch { return reject('That file could not be read.'); }
    const firstLine = text.slice(0, text.indexOf('\n') >= 0 ? text.indexOf('\n') : text.length);
    const rows = parseCSV(text.slice(0, 64 * 1024), guessDelimiter(file.name, firstLine), 4);
    if (!rows.length || rows[0].length < 1) return reject('No rows were found in that file.');
    const columns = rows[0].map((c, i) => c.trim() || `column ${i + 1}`);
    const body = rows.slice(1);
    const lineCount = (text.match(/\n/g) || []).length + (text.endsWith('\n') ? 0 : 1);
    const rowCount = Math.max(0, lineCount - 1);

    title.textContent = 'Your file';
    hint.textContent = `${rowCount.toLocaleString()} rows, ${columns.length} columns. Choose another file to replace it.`;
    fileLine.textContent = `${file.name} (${fmtBytes(file.size)})`;
    const show = columns.slice(0, 4);
    previewBox.replaceChildren(h('span', { class: 'mini-table', 'aria-hidden': 'true' },
      h('table', {},
        h('thead', {}, h('tr', {}, show.map((c) => h('th', {}, c)))),
        h('tbody', {}, body.map((r) => h('tr', {}, show.map((_, i) => h('td', {}, r[i] ?? ''))))))));
    onSelect({ file, columns, rowCount });
  }

  input.addEventListener('change', () => take(input.files && input.files[0]));
  card.addEventListener('dragover', (e) => { e.preventDefault(); card.classList.add('is-drag'); });
  card.addEventListener('dragleave', () => card.classList.remove('is-drag'));
  card.addEventListener('drop', (e) => {
    e.preventDefault();
    card.classList.remove('is-drag');
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    take(f);
  });
  return card;
}
