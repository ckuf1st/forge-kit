// dom_harness.js — DOM sintetico minimo p/ testar os JS das pontes offline.
// Sem Playwright/chromium na VM de desenvolvimento: este harness parseia as
// fixtures HTML controladas (examples/fixtures/) e avalia JS_STATE /
// JS_EXTRACT / JS_LOGGED / JS_CHALLENGE contra a arvore. NAO e um navegador:
// layout, eventos reais e o DOM do site continuam nao validados aqui.
// Uso: node dom_harness.js <fixture.html> <cenario>  (JS via stdin JSON)
// Cenarios: logged | logged-out | rate-limit
'use strict';
const fs = require('fs');

class El {
  constructor(tag) {
    this.tagName = (tag || 'div').toUpperCase();
    this.children = []; this.parent = null; this.attrs = {};
    this._text = ''; this.disabled = false; this.offsetParent = {};
    this.scrollTop = 0; this.clientHeight = 100; this.scrollHeight = 100;
  }
  get id() { return this.attrs.id || ''; }
  get className() { return this.attrs.class || ''; }
  get value() { return this.attrs.value; }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  get textContent() {
    return this._text + this.children.map(c => c.textContent).join('');
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  get innerText() {
    const parts = [this._text];
    for (const c of this.children) parts.push(c.innerText);
    return parts.filter(Boolean).join('\n');
  }
  appendChild(c) { c.parent = this; this.children.push(c); return c; }
  remove() {
    if (this.parent) {
      this.parent.children = this.parent.children.filter(c => c !== this);
      this.parent = null;
    }
  }
  contains(o) { let n = o; while (n) { if (n === this) return true; n = n.parent; } return false; }
  cloneNode(deep) {
    const c = new El(this.tagName);
    c.attrs = { ...this.attrs }; c._text = this._text;
    if (deep) for (const ch of this.children) c.appendChild(ch.cloneNode(true));
    return c;
  }
  click() { this.clicked = true; }
  descendants(out) {
    out = out || [];
    for (const c of this.children) { out.push(c); c.descendants(out); }
    return out;
  }
  matches(sel) { return matchChain(this, splitSelector(sel)); }
  closest(sel) {
    let n = this;
    while (n && n.tagName !== '#ROOT') {
      if (n.matches(sel)) return n;
      n = n.parent;
    }
    return null;
  }
  querySelectorAll(sel) {
    return this.descendants().filter(e => e.matches(sel));
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

// --- seletores: tag, .classe, #id, [attr], [attr="v"], [attr*="v" i],
//     descendente (espaco), grupos (virgula), :not([attr])
function splitGroups(sel) {
  const groups = []; let cur = '', depth = 0, quote = null;
  for (const ch of sel) {
    if (quote) { cur += ch; if (ch === quote) quote = null; continue; }
    if (ch === '"' || ch === "'") { quote = ch; cur += ch; continue; }
    if (ch === '[') depth++;
    if (ch === ']') depth--;
    if (ch === ',' && depth === 0) { groups.push(cur.trim()); cur = ''; continue; }
    cur += ch;
  }
  if (cur.trim()) groups.push(cur.trim());
  return groups;
}
function splitSelector(sel) {
  // retorna lista de grupos; cada grupo = cadeia de compostos (descendente)
  return splitGroups(sel).map(group => {
    const parts = []; let cur = '', depth = 0, quote = null;
    for (const ch of group) {
      if (quote) { cur += ch; if (ch === quote) quote = null; continue; }
      if (ch === '"' || ch === "'") { quote = ch; cur += ch; continue; }
      if (ch === '[') depth++;
      if (ch === ']') depth--;
      if (/\s/.test(ch) && depth === 0) {
        if (cur) { parts.push(cur); cur = ''; }
        continue;
      }
      cur += ch;
    }
    if (cur) parts.push(cur);
    return parts;
  });
}
function matchCompound(el, compound) {
  let rest = compound;
  const nots = [];
  rest = rest.replace(/:not\((\[[^\]]+\])\)/g, (_, inner) => { nots.push(inner); return ''; });
  const tagM = rest.match(/^([a-zA-Z][\w-]*|\*)/);
  if (tagM) {
    if (tagM[1] !== '*' && el.tagName !== tagM[1].toUpperCase()) return false;
    rest = rest.slice(tagM[0].length);
  }
  const tokenRe = /([.#])([\w-]+)|\[([\w-]+)(?:(\*?=)"([^"]*)"\s*(i)?)?\]/g;
  let m;
  while ((m = tokenRe.exec(rest)) !== null) {
    if (m[1] === '.') {
      if (!el.className.split(/\s+/).includes(m[2])) return false;
    } else if (m[1] === '#') {
      if (el.id !== m[2]) return false;
    } else {
      const val = el.getAttribute(m[3]);
      if (val === null) return false;
      if (m[4]) {
        const a = m[6] ? val.toLowerCase() : val;
        const b = m[6] ? m[5].toLowerCase() : m[5];
        if (m[4] === '*=' ? !a.includes(b) : a !== b) return false;
      }
    }
  }
  for (const n of nots) if (matchCompound(el, n)) return false;
  return true;
}
function matchChain(el, groups) {
  return groups.some(parts => {
    if (!matchCompound(el, parts[parts.length - 1])) return false;
    let idx = parts.length - 2;
    let node = el.parent;
    while (idx >= 0 && node) {
      if (node.tagName !== '#ROOT' && matchCompound(node, parts[idx])) idx--;
      node = node.parent;
    }
    return idx < 0;
  });
}

// --- parser HTML minimo (fixtures controladas; script/style descartados)
const VOID = new Set(['img', 'br', 'hr', 'input', 'meta', 'link']);
function parse(html) {
  html = html.replace(/<!--[\s\S]*?-->/g, '')
             .replace(/<script[\s\S]*?<\/script>/gi, '')
             .replace(/<style[\s\S]*?<\/style>/gi, '');
  const root = new El('#root');
  const stack = [root];
  const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g;
  let m;
  while ((m = re.exec(html)) !== null) {
    if (m[5] !== undefined) {
      const inPre = stack.some(e => e.tagName === 'PRE' || e.tagName === 'CODE');
      const t = inPre ? m[5].replace(/^\n|\n$/g, '')
                      : m[5].replace(/\s+/g, ' ').trim();
      if (t) {
        const top = stack[stack.length - 1];
        top._text = top._text ? top._text + '\n' + t : t;
      }
      continue;
    }
    const [, closing, tag, attrStr, selfClose] = m;
    const name = tag.toLowerCase();
    if (closing) {
      for (let i = stack.length - 1; i > 0; i--) {
        if (stack[i].tagName === name.toUpperCase()) { stack.length = i; break; }
      }
      continue;
    }
    const el = new El(name);
    const attrRe = /([\w-]+)(?:="([^"]*)")?/g;
    let a;
    while ((a = attrRe.exec(attrStr || '')) !== null) {
      el.attrs[a[1]] = a[2] === undefined ? '' : a[2];
    }
    if ('disabled' in el.attrs) el.disabled = true;
    stack[stack.length - 1].appendChild(el);
    if (!VOID.has(name) && !selfClose) stack.push(el);
  }
  return root;
}

function main() {
  const [fixture, scenario] = process.argv.slice(2);
  const root = parse(fs.readFileSync(fixture, 'utf8'));
  const body = root.querySelector('body') || root;
  const document = {
    body,
    title: (root.querySelector('title') || { textContent: '' }).textContent,
    querySelectorAll: sel => root.querySelectorAll(sel),
    querySelector: sel => root.querySelector(sel),
    createElement: tag => new El(tag),
  };
  const location = { href: 'file://' + fixture, hostname: '' };
  if (scenario === 'logged-out') {
    root.querySelectorAll('[data-login-signal]').forEach(e => e.remove());
    const b = new El('button'); b._text = 'Sign in'; body.appendChild(b);
  }
  if (scenario === 'rate-limit') {
    const d = new El('div'); d.setAttribute('role', 'alert');
    d._text = 'Rate limit reached. Try again later.'; body.appendChild(d);
  }
  let input = '';
  process.stdin.on('data', d => { input += d; });
  process.stdin.on('end', async () => {
    const jobs = JSON.parse(input);   // {nome: "js string"}
    const out = {};
    for (const [name, js] of Object.entries(jobs)) {
      try {
        const fn = eval(js);          // eslint-disable-line no-eval
        out[name] = await fn();
      } catch (err) {
        out[name] = { __error: String(err && err.message || err) };
      }
    }
    process.stdout.write(JSON.stringify(out));
  });
}
main();
