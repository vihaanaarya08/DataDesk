// Shared styles and helpers for the DataDesk document pack.
const MONO = "'JetBrains Mono','DejaVu Sans Mono',ui-monospace,monospace";
const SANS = "Inter,'Inter Display',system-ui,sans-serif";
const C = { bg: '#0E0F13', card: '#14161C', line: '#2A2D36', red: '#E23B4E', grey: '#A7ABB6', dim: '#6B7080', white: '#FFFFFF', box: '#181A21' };
const FOOT = 'Merry Shipmas 2026 · Fetch.ai · Luxor · Shelled AI';

const CSS = `
@page { size: A4; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { background: ${C.bg}; }
body { font-family: ${SANS}; color: ${C.grey}; font-size: 8.4pt; line-height: 1.45;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; position: relative; overflow: hidden; page-break-after: always;
  padding: 16mm 12mm 13mm; display: flex; flex-direction: column; background: ${C.bg}; }
.page:last-child { page-break-after: auto; }
.hdr { position: absolute; top: 6.5mm; left: 12mm; right: 12mm; display: flex; justify-content: space-between;
  font: 600 6.8pt ${MONO}; letter-spacing: .14em; color: ${C.dim}; border-bottom: 1px solid ${C.line}; padding-bottom: 2mm; }
.hdr b { color: ${C.red}; font-weight: 700; }
.ftr { position: absolute; bottom: 5.5mm; left: 12mm; right: 12mm; display: flex; justify-content: space-between;
  font: 500 6.6pt ${MONO}; color: ${C.dim}; border-top: 1px solid ${C.line}; padding-top: 2mm; }
.content { flex: 1; overflow: hidden; display: flex; flex-direction: column; gap: 3mm; }
.card { background: ${C.card}; border: 1px solid ${C.line}; border-radius: 10px; padding: 3.4mm 4mm; }
.card-h { display: flex; align-items: center; gap: 2.4mm; margin-bottom: 1.8mm; }
.badge { font: 700 7.2pt ${MONO}; color: #fff; background: ${C.red}; border-radius: 5px; padding: .5mm 1.6mm; letter-spacing: .04em; }
h1 { color: #fff; font-size: 30pt; line-height: 1.05; font-weight: 750; letter-spacing: -.02em; }
h2 { color: #fff; font-size: 17pt; font-weight: 700; letter-spacing: -.01em; }
h3 { color: #fff; font-size: 10.2pt; font-weight: 650; }
h4 { color: #fff; font-size: 8.6pt; font-weight: 650; margin: 1.2mm 0 .6mm; }
p + p { margin-top: 1.2mm; }
strong, b { color: #E6E7EB; font-weight: 600; }
.sec { display: flex; align-items: flex-end; justify-content: space-between; border-bottom: 1px solid ${C.line}; padding-bottom: 2.6mm; margin-bottom: .6mm; }
.sec .kick { font: 700 7.5pt ${MONO}; color: ${C.red}; letter-spacing: .16em; margin-bottom: 1.2mm; }
.sec .num { font: 800 30pt ${MONO}; color: ${C.line}; line-height: .9; }
.lead { color: ${C.grey}; font-size: 9pt; margin-top: 1mm; max-width: 150mm; }
code, .mono { font-family: ${MONO}; font-size: .9em; color: #E6E7EB; }
code { background: #1B1D24; border: 1px solid ${C.line}; border-radius: 4px; padding: 0 .9mm; }
pre { font-family: ${MONO}; font-size: 7pt; line-height: 1.5; color: #D8DAE0; background: #0B0C10; border: 1px solid ${C.line};
  border-radius: 8px; padding: 2.4mm 3mm; white-space: pre-wrap; word-break: break-word; }
pre .c { color: ${C.dim}; } pre .r { color: #FF6B7A; } pre .g { color: #5EE0B8; } pre .a { color: #FFB547; }
table { width: 100%; border-collapse: collapse; font-size: 7.7pt; }
th { color: #fff; text-align: left; font-weight: 600; border-bottom: 1px solid ${C.line}; padding: 1.1mm 1.4mm; font-size: 7.4pt; }
td { padding: 1mm 1.4mm; border-bottom: 1px solid #1F2129; vertical-align: top; }
tr:last-child td { border-bottom: 0; }
td code { white-space: nowrap; }
.g2 { display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; }
.g3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 3mm; }
.g2 > .card, .g3 > .card { min-width: 0; }
ul, ol { padding-left: 4mm; } li { margin: .5mm 0; } li::marker { color: ${C.red}; }
ol li::marker { font-family: ${MONO}; font-weight: 700; }
.pill { display: inline-block; font: 600 6.6pt ${MONO}; border: 1px solid ${C.line}; border-radius: 99px; padding: .3mm 1.8mm; color: #E6E7EB; margin: 0 .8mm .8mm 0; }
.pill.ok { border-color: #2E6B58; color: #5EE0B8; } .pill.warn { border-color: #7A5A22; color: #FFB547; } .pill.red { border-color: #7A2832; color: #FF8090; }
.note { border-left: 2px solid ${C.red}; padding: 1.4mm 2.6mm; background: #17181E; border-radius: 0 6px 6px 0; }
.muted { color: ${C.dim}; }
.swatch { display: inline-block; width: 3.4mm; height: 3.4mm; border-radius: 2px; vertical-align: -0.6mm; margin-right: 1.2mm; border: 1px solid #ffffff22; }
.cover { justify-content: space-between; }
.cover .top { font: 700 8pt ${MONO}; letter-spacing: .2em; color: ${C.red}; }
.cover h1 { font-size: 40pt; margin: 4mm 0 3mm; }
.cover .sub { font-size: 12pt; color: ${C.grey}; max-width: 150mm; line-height: 1.45; }
.toc-row { display: flex; gap: 3mm; align-items: baseline; padding: 2.4mm 0; border-bottom: 1px solid #1F2129; }
.toc-row .t { color: #fff; font-weight: 650; font-size: 10pt; min-width: 48mm; }
.toc-row .d { flex: 1; }
.toc-row .p { font: 600 8pt ${MONO}; color: ${C.red}; }
svg text { font-family: ${SANS}; }
.diagram { background: #101217; border: 1px solid ${C.line}; border-radius: 8px; padding: 2mm; }
.kv { display: grid; grid-template-columns: 34mm 1fr; gap: .6mm 3mm; }
.kv > div:nth-child(odd) { color: #fff; font-weight: 600; }
.step { display: grid; grid-template-columns: 8mm 1fr; gap: 2mm; padding: 1.5mm 0; border-bottom: 1px solid #1F2129; }
.step:last-child { border-bottom: 0; }
.step .n { font: 700 8pt ${MONO}; color: ${C.red}; }
.step .t { color: #fff; font-weight: 650; }
`;

function card(num, title, body, extra = '') {
  return `<div class="card" ${extra}><div class="card-h"><span class="badge">${String(num).padStart(2, '0')}</span><h3>${title}</h3></div>${body}</div>`;
}
function sec(kicker, title, lead, num) {
  return `<div class="sec"><div><div class="kick">${kicker}</div><h2>${title}</h2>${lead ? `<div class="lead">${lead}</div>` : ''}</div>${num ? `<div class="num">${num}</div>` : ''}</div>`;
}
function table(head, rows) {
  return `<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows
    .map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}
function doc(docName, title, pages) {
  const total = pages.length;
  const html = pages.map((p, i) => `<section class="page ${p.cls || ''}">
<div class="hdr"><span><b>DATADESK</b> · ${docName.toUpperCase()}</span><span>${p.label || ''}</span></div>
<div class="content">${p.body}</div>
<div class="ftr"><span>${FOOT}</span><span>${String(i + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')}</span></div>
</section>`).join('\n');
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>${title}</title><style>${CSS}</style></head><body>${html}</body></html>`;
}

// ---------- SVG helpers ----------
let svgN = 0;
function svg(w, h, body) {
  const id = 'm' + (++svgN);
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Inter, sans-serif">
<defs>
<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,1L10,5L0,9z" fill="${C.red}"/></marker>
<marker id="${id}g" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,1L10,5L0,9z" fill="#80869A"/></marker>
</defs>${body.replaceAll('#MK', '#' + id)}</svg>`;
}
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
// box: title + sub lines ("|" separated). opts: {accent, dashed, fill, tcolor, fs}
function box(x, y, w, h, title, sub = '', o = {}) {
  const stroke = o.accent ? C.red : o.mint ? '#2E8F72' : o.amber ? '#9A6B1E' : '#3A3E4A';
  const lines = sub ? sub.split('|') : [];
  const fs = o.fs || 12;
  const total = (title ? fs + 3 : 0) + lines.length * 11.5;
  let ty = y + h / 2 - total / 2 + fs - 1;
  let out = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${o.fill || C.box}" stroke="${stroke}" stroke-width="${o.accent ? 1.4 : 1}" ${o.dashed ? 'stroke-dasharray="5 4"' : ''}/>`;
  if (title) out += `<text x="${x + w / 2}" y="${ty}" text-anchor="middle" fill="${o.tcolor || '#fff'}" font-size="${fs}" font-weight="650">${esc(title)}</text>`;
  ty += title ? 14 : 0;
  lines.forEach((l, i) => { out += `<text x="${x + w / 2}" y="${ty + i * 11.5}" text-anchor="middle" fill="#9AA0AE" font-size="9" font-family="${MONO}">${esc(l)}</text>`; });
  return out;
}
// arrow along points [[x,y],...]; opts {label, lx, ly, grey, dashed, anchor}
function arrow(pts, o = {}) {
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0]},${p[1]}`).join(' ');
  let out = `<path d="${d}" fill="none" stroke="${o.grey ? '#80869A' : C.red}" stroke-width="${o.w || 1.3}" ${o.dashed ? 'stroke-dasharray="4 3"' : ''} marker-end="url(#MK${o.grey ? 'g' : ''})" ${o.both ? `marker-start="url(#MK${o.grey ? 'g' : ''})"` : ''}/>`;
  if (o.label) out += label(o.lx, o.ly, o.label, o.anchor || 'middle', o.lc);
  return out;
}
function label(x, y, t, anchor = 'middle', color) {
  return `<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${color || '#C9CCD4'}" font-size="8.8" font-family="${MONO}">${esc(t)}</text>`;
}
function text(x, y, t, o = {}) {
  return `<text x="${x}" y="${y}" text-anchor="${o.anchor || 'start'}" fill="${o.color || '#A7ABB6'}" font-size="${o.fs || 9}" font-weight="${o.fw || 400}" ${o.mono ? `font-family="${MONO}"` : ''} ${o.ls ? `letter-spacing="${o.ls}"` : ''}>${esc(t)}</text>`;
}

module.exports = { C, CSS, MONO, card, sec, table, doc, svg, box, arrow, label, text, esc };
