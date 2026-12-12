// A tiny, safe markdown renderer. It never produces HTML strings: it builds
// DOM nodes and puts all text in with text nodes, so nothing from the report
// can become markup. Supports headings, paragraphs, bullet and numbered lists,
// **bold**, *italic* / _italic_, `inline code`, fenced code blocks and tables
// written as pipes (rendered as a simple table).

import { h } from './util.js';

const INLINE = /(`[^`\n]+`)|(\*\*[^*\n]+?\*\*)|(__[^_\n]+?__)|(\*[^*\s][^*\n]*?\*)|(\b_[^_\s][^_\n]*?_\b)/g;

export function renderInline(text) {
  const frag = document.createDocumentFragment();
  let last = 0;
  // A fresh regex per call: renderInline recurses for nested bold/italic.
  const re = new RegExp(INLINE.source, 'g');
  let m;
  while ((m = re.exec(text))) {
    if (m.index > last) frag.append(document.createTextNode(text.slice(last, m.index)));
    const tok = m[0];
    if (m[1]) frag.append(h('code', {}, tok.slice(1, -1)));
    else if (m[2] || m[3]) frag.append(h('strong', {}, renderInline(tok.slice(2, -2))));
    else frag.append(h('em', {}, renderInline(tok.slice(1, -1))));
    last = m.index + tok.length;
  }
  if (last < text.length) frag.append(document.createTextNode(text.slice(last)));
  return frag;
}

const isTableRow = (l) => /^\s*\|.*\|\s*$/.test(l);
const isTableSep = (l) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l);
const cells = (l) => l.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());

export function renderMarkdown(src) {
  const root = document.createDocumentFragment();
  const lines = String(src || '').replace(/\r\n?/g, '\n').split('\n');
  let i = 0;
  let para = [];

  const flushPara = () => {
    if (para.length) {
      root.append(h('p', {}, renderInline(para.join(' '))));
      para = [];
    }
  };

  while (i < lines.length) {
    const line = lines[i];

    if (/^\s*```/.test(line)) {
      flushPara();
      const buf = [];
      i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]);
      i++;
      root.append(h('pre', { class: 'md-pre' }, h('code', {}, buf.join('\n'))));
      continue;
    }

    const hm = /^(#{1,6})\s+(.*)$/.exec(line);
    if (hm) {
      flushPara();
      // Report headings sit under the section's h3, so shift them down.
      const level = Math.min(6, hm[1].length + 3);
      root.append(h(`h${level}`, { class: `md-h md-h${hm[1].length}` }, renderInline(hm[2].replace(/#+\s*$/, ''))));
      i++;
      continue;
    }

    if (/^\s*([-*_])\s*\1\s*\1[\s\1]*$/.test(line)) {
      flushPara();
      root.append(h('hr'));
      i++;
      continue;
    }

    if (/^\s*[-*+]\s+/.test(line) || /^\s*\d+[.)]\s+/.test(line)) {
      flushPara();
      const ordered = /^\s*\d+[.)]\s+/.test(line);
      const re = ordered ? /^\s*\d+[.)]\s+(.*)$/ : /^\s*[-*+]\s+(.*)$/;
      const list = h(ordered ? 'ol' : 'ul');
      while (i < lines.length && re.test(lines[i])) {
        let item = re.exec(lines[i])[1];
        i++;
        while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !re.test(lines[i])) item += ' ' + lines[i++].trim();
        list.append(h('li', {}, renderInline(item)));
      }
      root.append(list);
      continue;
    }

    if (isTableRow(line) && i + 1 < lines.length && isTableSep(lines[i + 1])) {
      flushPara();
      const head = cells(line);
      i += 2;
      const tbody = h('tbody');
      while (i < lines.length && isTableRow(lines[i])) {
        tbody.append(h('tr', {}, cells(lines[i]).map((c) => h('td', {}, renderInline(c)))));
        i++;
      }
      root.append(h('div', { class: 'md-table' }, h('table', {}, h('thead', {}, h('tr', {}, head.map((c) => h('th', { scope: 'col' }, renderInline(c))))), tbody)));
      continue;
    }

    if (/^\s*>\s?/.test(line)) {
      flushPara();
      const buf = [];
      while (i < lines.length && /^\s*>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, ''));
      root.append(h('blockquote', {}, renderInline(buf.join(' '))));
      continue;
    }

    if (!line.trim()) {
      flushPara();
      i++;
      continue;
    }

    para.push(line.trim());
    i++;
  }
  flushPara();
  return root;
}
