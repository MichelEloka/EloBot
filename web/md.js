// Markdown -> éléments de page. Tout le texte du modèle passe par esc() : rien de ce qu'il écrit n'est exécuté.
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const icon = (n) => `<svg aria-hidden="true"><use href="#i-${n}"/></svg>`;

/* ------------------------------------------------------------------ couleurs du code */
const words = (s) => new Set(s.split(" "));
const JS = "async await break case catch class const continue debugger default delete do else enum export extends false finally for from function if implements import in instanceof interface let new null of private protected public readonly return static super switch this throw true try type typeof undefined var void while yield";
const KEYS = {
  py: words("and as assert async await break case class continue def del elif else except False finally for from global if import in is lambda match None nonlocal not or pass raise return self True try while with yield"),
  js: words(JS), c: words(JS + " auto bool char double float int long short signed unsigned struct union typedef sizeof namespace template using virtual override final abstract boolean byte package throws fn impl mut pub let match mod trait use where func go defer chan map range string var select nil internal sealed record is as out ref params string object fun val when companion data suspend extern"),
  sh: words("if then else elif fi for while do done case esac in function return export local echo cd exit set unset source param foreach"),
  sql: words("select from where and or not null insert into values update set delete create table alter drop index view join left right inner outer full on as group by order having limit offset union all distinct case when then else end primary key foreign references default exists in is like between asc desc count sum avg min max with begin commit"),
};
const KIND = { python: "py", py: "py", javascript: "js", js: "js", jsx: "js", ts: "js", tsx: "js", typescript: "js", json: "js", jsonc: "js", c: "c", cpp: "c", "c++": "c", h: "c", java: "c", cs: "c", csharp: "c", "c#": "c", go: "c", rust: "c", rs: "c", kotlin: "c", kt: "c", swift: "c", dart: "c", php: "c", scala: "c", cuda: "c", bash: "sh", sh: "sh", shell: "sh", zsh: "sh", powershell: "sh", ps1: "sh", bat: "sh", cmd: "sh", dockerfile: "sh", yaml: "sh", yml: "sh", toml: "sh", ini: "sh", r: "py", ruby: "py", rb: "py", sql: "sql", html: "xml", xml: "xml", svg: "xml", vue: "xml", css: "css", scss: "css" };
const S = `"(?:\\\\.|[^"\\\\\\n])*"?|'(?:\\\\.|[^'\\\\\\n])*'?`;
const RULES = {
  py: new RegExp(`(#[^\\n]*)|([rbfuRBFU]{0,2}(?:"""[\\s\\S]*?(?:"""|$)|'''[\\s\\S]*?(?:'''|$)|${S}))|(\\b\\d[\\w.]*)|([A-Za-z_]\\w*)(?=(\\s*\\()?)`, "g"),
  js: new RegExp(`(//[^\\n]*|/\\*[\\s\\S]*?(?:\\*/|$))|(\`(?:\\\\.|[^\`\\\\])*\`?|${S})|(\\b\\d[\\w.]*)|([A-Za-z_$][\\w$]*)(?=(\\s*\\()?)`, "g"),
  sh: new RegExp(`((?<![\\w$&])#[^\\n]*)|(${S})|(\\b\\d[\\d.]*\\b)|([A-Za-z_][\\w-]*)(?=(\\s*\\()?)`, "g"),
  sql: new RegExp(`(--[^\\n]*|/\\*[\\s\\S]*?(?:\\*/|$))|(${S})|(\\b\\d[\\d.]*)|([A-Za-z_]\\w*)(?=(\\s*\\()?)`, "g"),
  css: /(\/\*[\s\S]*?(?:\*\/|$))|("[^"\n]*"?|'[^'\n]*'?|#[\da-fA-F]{3,8}\b)|(-?\b\d[\w.%]*)|(@?[A-Za-z-][\w-]*)(?=(\s*\()?)/g,
};
RULES.c = RULES.js;
export function paint(code, lang) {
  const kind = KIND[(lang || "").toLowerCase()];
  if (!kind || code.length > 60000) return esc(code);
  if (kind === "xml")
    return esc(code).replace(/(&lt;!--[\s\S]*?(?:--&gt;|$))|(&lt;\/?)([\w:-]+)|([\w:@-]+)(=)(&quot;[\s\S]*?&quot;|&#39;[\s\S]*?&#39;)/g, (m, c, o, t, a, eq, v) =>
      c ? `<span class="tc">${c}</span>` : t ? `${o}<span class="tk">${t}</span>` : `<span class="tf">${a}</span>${eq}<span class="ts">${v}</span>`);
  let out = "", at = 0;
  const keys = KEYS[kind];
  for (const m of code.matchAll(RULES[kind])) {
    out += esc(code.slice(at, m.index)); at = m.index + m[0].length;
    const w = m[4], cls = m[1] ? "tc" : m[2] ? "ts" : m[3] ? "tn" : keys?.has(kind === "sql" ? w.toLowerCase() : w) ? "tk" : m[5] ? "tf" : kind === "css" && /^\s*:/.test(code.slice(at, at + 3)) ? "tk" : "";
    out += cls ? `<span class="${cls}">${esc(m[0])}</span>` : esc(m[0]);
  }
  return out + esc(code.slice(at));
}

/* ------------------------------------------------------------------ dans une ligne */
const math = (tex, display) => {
  try { return window.katex ? katex.renderToString(tex, { displayMode: display, throwOnError: false, strict: "ignore", trust: false }) : `<code>${esc(tex)}</code>`; }
  catch { return `<code>${esc(tex)}</code>`; }
};
const link = (href, text) => /^(https?:|mailto:)/i.test(href) ? `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${text}</a>` : text;
export function inline(src) {
  const kept = [];
  const keep = (html) => `\u0001${kept.push(html) - 1}\u0002`;
  let s = String(src).replace(/[\u0001\u0002]/g, "");
  s = s.replace(/(`+)([\s\S]*?[^`])\1(?!`)/g, (_, _t, c) => keep(`<code>${esc(c.replace(/^ (.*) $/s, "$1"))}</code>`));
  s = s.replace(/\\\(([\s\S]+?)\\\)/g, (_, t) => keep(math(t, false)));
  s = s.replace(/(?<![\\$\w])\$(?![\s$])((?:\\.|[^$\\\n])+?)(?<!\s)\$(?![\w$])/g, (m, t) => /^[\d.,\s]+$/.test(t) ? m : keep(math(t, false)));
  s = s.replace(/\\([\\`*_{}[\]()#+\-.!|~<>$])/g, (_, c) => keep(esc(c)));
  s = s.replace(/!?\[([^\]\n]*)\]\(\s*<?([^\s)>]+)>?(?:\s+["'][^)]*["'])?\s*\)/g, (_, t, h) => keep(link(h, inline(t || h))));
  s = s.replace(/<?(https?:\/\/[^\s<>()"'*]+[^\s<>()"'*.,;:!?])>?/g, (_, h) => keep(link(h, esc(h))));
  s = esc(s).replace(/&lt;br\s*\/?&gt;/gi, "<br>").replace(/&lt;(\/?)(sub|sup|kbd|u|mark)&gt;/gi, "<$1$2>");
  s = s.replace(/\*\*\*(?=\S)([\s\S]+?)(?<=\S)\*\*\*/g, "<strong><em>$1</em></strong>").replace(/\*\*(?=\S)([\s\S]+?)(?<=\S)\*\*/g, "<strong>$1</strong>")
    .replace(/(?<!\w)__(?=\S)([\s\S]+?)(?<=\S)__(?!\w)/g, "<strong>$1</strong>").replace(/(?<![*\w])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?!\*)/g, "<em>$1</em>")
    .replace(/(?<!\w)_(?=\S)([^_\n]+?)(?<=\S)_(?!\w)/g, "<em>$1</em>").replace(/~~(?=\S)([\s\S]+?)(?<=\S)~~/g, "<del>$1</del>").replace(/ {2,}\n|\\\n/g, "<br>");
  for (let i = 0; i < 4 && s.includes("\u0001"); i++) s = s.replace(/\u0001(\d+)\u0002/g, (_, n) => kept[n]);
  return s;
}

/* ------------------------------------------------------------------ découpage en blocs */
const FENCE = /^( {0,3})(`{3,}|~{3,})\s*([^\s`]*)[^`\n]*$/, ITEM = /^(\s*)([-*+•]|\d{1,9}[.)])(?:\s+(.*)|\s*)$/, HEAD = /^ {0,3}(#{1,6})\s+(.*?)\s*#*$/;
const HR = /^ {0,3}([-*_])(?:\s*\1){2,}\s*$/, SEP = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
export function blocks(src) {
  const L = src.replace(/\r\n?/g, "\n").split("\n"), out = [];
  let i = 0;
  const from = (a, type, more = {}) => out.push({ type, raw: L.slice(a, i).join("\n"), ...more });
  while (i < L.length) {
    const l = L[i], a = i;
    if (!l.trim()) { i++; continue; }
    let m = FENCE.exec(l);
    if (m) {
      const end = new RegExp(`^ {0,3}${m[2][0]}{${m[2].length},}\\s*$`), body = [];
      for (i++; i < L.length && !end.test(L[i]); i++) body.push(L[i].startsWith(m[1]) ? L[i].slice(m[1].length) : L[i]);
      const closed = i < L.length; i++;
      from(a, "code", { lang: m[3], text: body.join("\n"), closed }); continue;
    }
    m = /^\s*(\$\$|\\\[)/.exec(l);
    if (m) {
      const close = m[1] === "$$" ? "$$" : "\\]"; let text = l.slice(m[0].length), found = text.indexOf(close);
      i++;
      while (found < 0 && i < L.length) { text += "\n" + L[i++]; found = text.indexOf(close); }
      if (found >= 0) { from(a, "math", { text: text.slice(0, found), rest: text.slice(found + close.length) }); continue; }
      from(a, "p"); continue;
    }
    if ((m = HEAD.exec(l))) { i++; from(a, "h", { n: m[1].length, text: m[2] }); continue; }
    if (HR.test(l)) { i++; from(a, "hr"); continue; }
    if (/^ {0,3}>/.test(l)) { while (i < L.length && L[i].trim() && (/^ {0,3}>/.test(L[i]) || !ITEM.test(L[i]))) i++; from(a, "quote"); continue; }
    if (l.includes("|") && SEP.test(L[i + 1] || "") && (L[i + 1] || "").includes("-")) { i += 2; while (i < L.length && L[i].trim() && L[i].includes("|")) i++; from(a, "table"); continue; }
    if (ITEM.test(l) && !/^\s{4,}/.test(l)) {
      for (i++; i < L.length; i++) {
        if (L[i].trim()) { if (!ITEM.test(L[i]) && !/^\s/.test(L[i]) && (!L[i - 1].trim() || HEAD.test(L[i]) || FENCE.test(L[i]) || HR.test(L[i]))) break; if (HR.test(L[i])) break; }
        else { let k = i + 1; while (k < L.length && !L[k].trim()) k++; const n = ITEM.exec(L[k] || "");
          if (k >= L.length || !(n || /^\s{2,}/.test(L[k])) || (n && n[1].length < 2 && /\d/.test(n[2]) !== /\d/.test(ITEM.exec(l)[2]))) break; }
      }
      from(a, "list"); continue;
    }
    for (i++; i < L.length && L[i].trim() && !FENCE.test(L[i]) && !HEAD.test(L[i]) && !HR.test(L[i]) && !/^ {0,3}>/.test(L[i]) && !/^\s*(\$\$|\\\[)/.test(L[i]) &&
      !(ITEM.test(L[i]) && !/^\s{4,}/.test(L[i])) && !(L[i].includes("|") && SEP.test(L[i + 1] || "")); i++);
    from(a, "p");
  }
  return out;
}

const PREVIEW = /^(html|svg|htm)$/i;
function list(raw) {
  const L = raw.split("\n"), first = ITEM.exec(L[0]), base = first[1].length, ordered = /\d/.test(first[2]), items = [];
  let loose = false;
  for (const l of L) {
    const m = ITEM.exec(l);
    if (m && m[1].length <= base + 1) items.push([m[3] || ""]);
    else if (items.length) items.at(-1).push(l);
  }
  const html = items.map((it) => {
    const pad = Math.min(...it.slice(1).filter((x) => x.trim()).map((x) => /^\s*/.exec(x)[0].length), 99);
    let body = [it[0], ...it.slice(1).map((x) => x.slice(Math.min(pad, /^\s*/.exec(x)[0].length)))].join("\n").replace(/\s+$/, "");
    const t = /^\[([ xX])\]\s+/.exec(body);
    if (t) body = body.slice(t[0].length);
    if (/\n\s*\n/.test(body)) loose = true;
    const inner = blocks(body).map((b, i) => b.type === "p" && !loose ? inline(b.raw) : block(b)).join("\n");
    return t ? `<li class="task"><input type="checkbox" disabled ${t[1] !== " " ? "checked" : ""}> ${inner}</li>` : `<li>${inner}</li>`;
  }).join("");
  const start = ordered ? parseInt(first[2], 10) : 1;
  return ordered ? `<ol${start !== 1 ? ` start="${start}"` : ""}>${html}</ol>` : `<ul>${html}</ul>`;
}
function table(raw) {
  const cells = (l) => { const c = []; let cur = "", code = false; for (let i = 0; i < l.length; i++) { const ch = l[i]; if (ch === "\\" && l[i + 1] === "|") { cur += "|"; i++; } else if (ch === "`") { code = !code; cur += ch; } else if (ch === "|" && !code) { c.push(cur); cur = ""; } else cur += ch; } c.push(cur);
    if (!c[0].trim()) c.shift(); if (c.length && !c.at(-1).trim()) c.pop(); return c.map((x) => x.trim()); };
  const L = raw.split("\n"), head = cells(L[0]), al = cells(L[1]).map((x) => /^:-+:$/.test(x) ? "center" : /-:$/.test(x) ? "right" : "");
  const td = (tag, x, i) => `<${tag}${al[i] ? ` style="text-align:${al[i]}"` : ""}>${inline(x ?? "")}</${tag}>`;
  return `<div class="tablewrap"><table><thead><tr>${head.map((x, i) => td("th", x, i)).join("")}</tr></thead><tbody>${L.slice(2).map((l) => { const c = cells(l); return `<tr>${head.map((_, i) => td("td", c[i], i)).join("")}</tr>`; }).join("")}</tbody></table></div>`;
}
export function block(b) {
  switch (b.type) {
    case "code": return `<div class="codebox"><header><span>${esc(b.lang || "texte")}</span><span class="grow"></span>${PREVIEW.test(b.lang) && b.closed ? `<button type="button" data-act="preview">${icon("eye")}Aperçu</button>` : ""}<button type="button" data-act="save" title="Enregistrer dans un fichier" aria-label="Enregistrer le code">${icon("down")}</button><button type="button" data-act="copy">${icon("copy")}Copier</button></header><pre tabindex="0"><code>${paint(b.text, b.lang)}</code></pre></div>`;
    case "math": return math(b.text, true) + (b.rest.trim() ? `<p>${inline(b.rest)}</p>` : "");
    case "h": { const n = Math.min(4, b.n); return `<h${n}>${inline(b.text)}</h${n}>`; }
    case "hr": return "<hr>";
    case "quote": return `<blockquote>${blocks(b.raw.replace(/^ {0,3}> ?/gm, "")).map(block).join("")}</blockquote>`;
    case "table": return table(b.raw);
    case "list": return list(b.raw);
    default: return `<p>${inline(b.raw.trim())}</p>`;
  }
}

// Met à jour `el` en ne redessinant que les blocs qui ont changé : la sélection et le défilement restent en place.
export function render(el, src) {
  const bs = blocks(src), old = el._raw || [];
  bs.forEach((b, i) => {
    const key = b.type + (b.closed ?? "") + b.raw;
    if (old[i] === key && el.children[i]) return;
    let box = el.children[i];
    if (!box) { box = document.createElement("div"); el.append(box); }
    box.innerHTML = block(b); box._code = b.type === "code" ? b : null; old[i] = key;
  });
  while (el.children.length > bs.length) el.lastChild.remove();
  old.length = bs.length; el._raw = old;
}
