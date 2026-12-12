// Minimal Python syntax highlighter. Tokenises with one regex and builds
// <span> nodes with textContent, so code is never interpreted as HTML.

const KEYWORDS = new Set(('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case').split(' '));
const BUILTINS = new Set(('print len range enumerate zip sorted sum min max abs round int float str list dict set tuple open isinstance type map filter any all super Exception ValueError KeyError TypeError self').split(' '));

const TOKEN = new RegExp([
  '(#[^\\n]*)', // 1 comment
  '((?:[rRbBuUfF]{0,2})(?:"""[\\s\\S]*?(?:"""|$)|\'\'\'[\\s\\S]*?(?:\'\'\'|$)|"(?:\\\\.|[^"\\\\\\n])*"?|\'(?:\\\\.|[^\'\\\\\\n])*\'?))', // 2 string
  '(@[A-Za-z_][\\w.]*)', // 3 decorator
  '(\\b\\d[\\d_]*(?:\\.\\d+)?(?:[eE][+-]?\\d+)?\\b)', // 4 number
  '([A-Za-z_]\\w*)', // 5 identifier
].join('|'), 'g');

export function highlightPython(code) {
  const frag = document.createDocumentFragment();
  let last = 0;
  let prevWord = '';
  TOKEN.lastIndex = 0;
  let m;
  const span = (cls, text) => {
    const s = document.createElement('span');
    s.className = cls;
    s.textContent = text;
    return s;
  };
  while ((m = TOKEN.exec(code))) {
    if (m[0] === '') { TOKEN.lastIndex++; continue; }
    if (m.index > last) frag.append(document.createTextNode(code.slice(last, m.index)));
    const t = m[0];
    if (m[1]) frag.append(span('tk-com', t));
    else if (m[2]) frag.append(span('tk-str', t));
    else if (m[3]) frag.append(span('tk-dec', t));
    else if (m[4]) frag.append(span('tk-num', t));
    else if (m[5]) {
      if (KEYWORDS.has(t)) frag.append(span('tk-kw', t));
      else if (prevWord === 'def' || prevWord === 'class') frag.append(span('tk-fn', t));
      else if (BUILTINS.has(t)) frag.append(span('tk-bi', t));
      else if (code[m.index + t.length] === '(') frag.append(span('tk-call', t));
      else frag.append(document.createTextNode(t));
      prevWord = t;
      last = m.index + t.length;
      continue;
    }
    prevWord = '';
    last = m.index + t.length;
  }
  if (last < code.length) frag.append(document.createTextNode(code.slice(last)));
  return frag;
}
