// EloBot : la discussion. Les autres pages sont dans views.js, le Markdown dans md.js.
import { esc, icon, render, blocks } from "./md.js";
import { views, stopViews } from "./views.js";
import { openMenu, keys, context } from "./menu.js";

export const $ = (s, el = document) => el.querySelector(s);
export const $$ = (s, el = document) => [...el.querySelectorAll(s)];
export const el = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
export const nf = (n, d = 0) => Number(n).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const store = { get: (k, d) => { try { return JSON.parse(localStorage.getItem("elobot-" + k)) ?? d; } catch { return d; } }, set: (k, v) => { try { localStorage.setItem("elobot-" + k, JSON.stringify(v)); } catch {} } };

/* ------------------------------------------------------------------ serveur */
let key = store.get("key", "");
if (location.hash.startsWith("#cle=")) { key = decodeURIComponent(location.hash.slice(5)); store.set("key", key); history.replaceState(null, "", "/"); }   // le lien donné au téléphone
export async function api(path, body, opts = {}) {
  const headers = { ...(body !== undefined && { "Content-Type": "application/json" }), ...(key && { Authorization: "Bearer " + key }) };
  let r;
  try { r = await fetch(path, { method: body === undefined ? "GET" : "POST", headers, body: body === undefined ? undefined : JSON.stringify(body), ...opts }); }
  catch (e) { if (e.name === "AbortError") throw e; throw new Error("EloBot ne répond pas. Vérifie qu'il tourne (commande : elobot start)."); }
  if (r.status === 401) { await askKey(); return api(path, body, opts); }
  if (opts.raw && r.ok) return r;
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error?.message || `Le serveur a répondu ${r.status}.`);
  return d;
}
export const elo = (path, body) => api("/elobot/api/" + path, body);
let asking = null;
const askKey = () => (asking ||= ask({ title: "Clé d'accès", text: "Ce serveur est protégé par une clé.", field: { label: "Clé", type: "password" }, ok: "Continuer" }).then((v) => { asking = null; if (!v) throw new Error("Il faut une clé pour utiliser ce serveur."); key = v; store.set("key", v); }));

/* ------------------------------------------------------------------ messages et fenêtres */
export function toast(text, action, fn, ms = 4500) {
  const t = el(`<div class="toast"><span>${esc(text)}</span>${action ? `<button type="button">${esc(action)}</button>` : ""}</div>`);
  if (action) $("button", t).onclick = () => { t.remove(); fn(); };
  $("#toasts").append(t); setTimeout(() => t.remove(), action ? 9000 : ms);
}
export const fail = (e) => { if (e?.name !== "AbortError") toast(e.message || String(e), null, null, 8000); };
export function ask({ title, text = "", ok = "OK", bad = false, field, html = "", alone = false }) {
  const d = $("#dialog");
  d.innerHTML = `<form method="dialog"><h2>${esc(title)}</h2>${text ? `<p>${esc(text)}</p>` : ""}${html}${field ? `<div class="field"><label for="dlg-f">${esc(field.label)}</label><input id="dlg-f" type="${field.type || "text"}" value="${esc(field.value || "")}" autocomplete="off"></div>` : ""}
    <div class="end">${alone ? "" : `<button class="btn" value="">Annuler</button>`}<button class="btn ${bad ? "bad" : "main"}" value="ok">${esc(ok)}</button></div></form>`;
  $("form", d).onkeydown = (e) => { if (e.key === "Enter" && e.target.matches("input")) { e.preventDefault(); d.close("ok"); } };
  d.returnValue = ""; d.showModal(); $("#dlg-f")?.select();
  return new Promise((res) => { d.onclose = () => res(d.returnValue === "ok" ? (field ? $("#dlg-f").value.trim() : new FormData($("form", d))) : null); });
}
function menuAt(btn, items) {
  $(".menu.float")?.remove();
  const m = el(`<div class="menu float" role="menu"></div>`), r = btn.getBoundingClientRect();
  for (const [ic, label, fn, bad] of items) { const b = el(`<button type="button" role="menuitem" class="${bad ? "bad" : ""}">${icon(ic)}${esc(label)}</button>`); b.onclick = () => { m.remove(); fn(); }; m.append(b); }
  document.body.append(m);
  m.style.left = Math.min(r.left, innerWidth - m.offsetWidth - 10) + "px"; m.style.top = (r.bottom + m.offsetHeight + 8 > innerHeight ? r.top - m.offsetHeight - 4 : r.bottom + 4) + "px";
  $("button", m).focus();
  const off = (e) => { if (e.type === "keydown" ? e.key === "Escape" : !m.contains(e.target)) { m.remove(); removeEventListener("pointerdown", off, true); removeEventListener("keydown", off, true); if (e.type === "keydown") btn.focus(); } };
  addEventListener("pointerdown", off, true); addEventListener("keydown", off, true);
}
export async function copy(text, btn) {
  try { await navigator.clipboard.writeText(text); }
  catch { const a = document.createElement("textarea"); a.value = text; document.body.append(a); a.select(); document.execCommand("copy"); a.remove(); }
  if (btn) { const old = btn.innerHTML; btn.innerHTML = icon("check") + (btn.classList.contains("icon") ? "" : "Copié"); setTimeout(() => { btn.innerHTML = old; }, 1400); }
}
function saveFile(name, text) { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }

/* ------------------------------------------------------------------ état */
export const S = { state: null, chats: [], chat: null, atts: [], live: new Map(), queue: [], effort: "none", offline: false, picture: false };
const blank = () => ({ id: null, title: "", created: 0, updated: 0, pinned: false, messages: [] });
const newId = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}-${Math.random().toString(16).slice(2, 8).padEnd(6, "0")}`; };

export async function refreshState() {
  try {
    const s = S.state = await elo("state");
    $("#dot").className = "dot " + (s.loaded ? "ok" : "wait"); $("#pick-name").textContent = s.title; S.offline = false;
    $("#hello-sub").textContent = s.tools && s.settings?.tools ? `${s.title} tourne sur ton PC, avec ${s.tools} outil${s.tools > 1 ? "s" : ""}.` : `${s.title} tourne sur ton PC : rien ne part sur Internet.`;
  } catch { S.offline = true; $("#dot").className = "dot bad"; $("#pick-name").textContent = "Hors ligne"; }
  $("#pic-on").hidden = !S.state?.image_model; showContext(); syncSend();
}

/* ------------------------------------------------------------------ liste des discussions */
export async function loadChats() { try { S.chats = (await elo("chats")).chats; } catch (e) { if (!S.offline) fail(e); } drawChats(); }
let found = null, seek = 0;
function search() {
  const q = $("#search").value.trim(); clearTimeout(seek); if (q.length < 2) { found = null; drawChats(); return; }
  seek = setTimeout(async () => { try { const r = await elo("chats?q=" + encodeURIComponent(q)); if ($("#search").value.trim() === q) { found = r.chats; drawChats(); } } catch (e) { fail(e); } }, 180);
}
function drawChats() {
  const q = $("#search").value.trim().toLowerCase(), box = $("#chats"), now = new Date(), day = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() / 1000;
  const group = (c) => c.pinned ? "Épinglées" : c.updated >= day ? "Aujourd'hui" : c.updated >= day - 86400 ? "Hier" : c.updated >= day - 7 * 86400 ? "Cette semaine" : c.updated >= day - 30 * 86400 ? "Ce mois-ci" : "Plus ancien";
  const rows = (q && found) || S.chats.filter((c) => !q || c.title.toLowerCase().includes(q));
  box.innerHTML = rows.length ? "" : `<p>${q ? "Aucune discussion n'en parle." : "Tes discussions apparaîtront ici."}</p>`;
  let last = "";
  for (const c of rows) {
    const g = group(c); if (g !== last) { box.append(el(`<h2>${g}</h2>`)); last = g; }
    const on = S.chat?.id === c.id && $("#view-chat").hidden === false;
    const r = el(`<div class="row ${on ? "on" : ""}">${S.live.has(c.id) ? `<i class="run" title="Réponse en cours"></i>` : ""}<a href="#chat/${c.id}" title="${esc(c.title)}" ${on ? 'aria-current="page"' : ""}>${esc(c.title)}${c.hit ? `<small>${esc(c.hit)}</small>` : ""}</a><button class="icon" aria-label="Options de « ${esc(c.title)} »">${icon("dots")}</button></div>`);
    $("button", r).onclick = (e) => menuAt(e.currentTarget, [["pen", "Renommer", () => rename(c)], ["pin", c.pinned ? "Ne plus épingler" : "Épingler", () => patch(c.id, { pinned: !c.pinned })], ["down", "Enregistrer en Markdown", async () => exportChat(await getChat(c.id))], ["trash", "Supprimer", () => drop(c), true]]);
    box.append(r);
  }
}
const getChat = async (id) => S.live.get(id)?.chat || (S.chat?.id === id ? S.chat : await elo("chats/" + id));
async function patch(id, values) { try { const c = Object.assign(await getChat(id), values); await elo("chats/" + id, c); await loadChats(); } catch (e) { fail(e); } }
async function rename(c) { const v = await ask({ title: "Renommer la discussion", field: { label: "Nom", value: c.title }, ok: "Renommer" }); if (v) patch(c.id, { title: v }); }
async function drop(c) {
  try {
    const kept = await getChat(c.id), job = S.live.get(c.id); if (job) { job.chat._gone = true; job.abort.abort(); }
    await elo(`chats/${c.id}/delete`, {}); if (S.chat?.id === c.id) { S.chat = null; location.hash = "#chat"; }
    await loadChats(); toast("Discussion supprimée.", "Annuler", async () => { try { delete kept._gone; await elo("chats/" + c.id, clean(kept)); loadChats(); } catch (e) { fail(e); } });
  } catch (e) { fail(e); }
}
function exportChat(c) {
  const t = c.messages.map((m) => m.role === "user" ? `## Toi\n\n${m.content || ""}${(m.files || []).map((f) => `\n\n(fichier joint : ${f.name})`).join("")}${m.images?.length ? `\n\n(${m.images.length} image${m.images.length > 1 ? "s" : ""})` : ""}` : `## EloBot\n\n${m.content || ""}`).join("\n\n");
  saveFile((c.title || "discussion").replace(/[\\/:*?"<>|]+/g, " ").trim().slice(0, 60) + ".md", `# ${c.title}\n\n${t}\n`);
}

/* un fichier Markdown d'EloBot (## Toi / ## EloBot) ou de Strata (## You / ## nom du modèle) redevient une discussion */
async function importChats(files) {
  let last = null;
  for (const f of files) {
    try {
      const text = (await f.text()).replace(/\r\n/g, "\n").replace(/<details[\s\S]*?<\/details>\n*/g, ""), me = /^(Toi|You|Vous|Moi|User)$/i, heads = [...text.matchAll(/^## (.+)$/gm)], bot = heads.find((h) => !me.test(h[1].trim()))?.[1];
      const cuts = heads.filter((h) => me.test(h[1].trim()) || h[1] === bot), messages = cuts.map((h, i) => ({ role: h[1] === bot ? "assistant" : "user", content: text.slice(h.index + h[0].length, cuts[i + 1]?.index ?? text.length).trim() })).filter((m) => m.content);
      if (!messages.some((m) => m.role === "user")) throw new Error("aucune discussion reconnue dans ce fichier");
      const now = Date.now() / 1000; last = { ...blank(), id: newId(), title: text.match(/^# (.+)$/m)?.[1].slice(0, 110) || title(messages[0].content), created: now, updated: now, messages }; await elo("chats/" + last.id, last);
    } catch (e) { toast(`« ${f.name} » n'a pas été importé : ${e.message}.`); }
  }
  if (last) { await loadChats(); location.hash = "#chat/" + last.id; toast("Discussion importée."); }
}
$("#import").onchange = (e) => { importChats([...e.target.files]); e.target.value = ""; };

/* ------------------------------------------------------------------ affichage de la discussion */
const scroller = $("#scroll");
let stick = true;
const toEnd = (force) => { if (force) stick = true; if (stick) scroller.scrollTop = scroller.scrollHeight; };
scroller.addEventListener("scroll", () => { stick = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 60; $("#latest").hidden = stick; }, { passive: true });
$("#latest").onclick = () => toEnd(true);
new ResizeObserver(() => toEnd()).observe($("#msgs"));

function showContext() {
  const c = S.chat, u = c?.messages.findLast?.((m) => m.stats?.usage)?.stats.usage, max = S.state?.context;
  const n = u ? (u.prompt_tokens || 0) + (u.completion_tokens || 0) : 0;
  $("#ctx").hidden = !n || !max || $("#view-chat").hidden; $("#export").hidden = !c?.messages.length || $("#view-chat").hidden;
  if (n && max) { const k = (x) => x >= 1000 ? nf(x / 1024, x < 10240 ? 1 : 0) + " K" : String(x); $("#ctx-text").textContent = `${k(n)} / ${k(max)} tokens`; $("#ctx-bar").style.width = Math.max(2, Math.min(100, n / max * 100)) + "%"; $("#ctx").title = "Place prise par cette discussion dans la mémoire du modèle"; }
}
function draw() {
  const c = S.chat ||= blank(), box = $("#msgs"); box.innerHTML = "";
  $("#hello").hidden = c.messages.length > 0; if (c.from) { const p = S.chats.find((x) => x.id === c.from); if (p) box.append(el(`<p class="from">${icon("fork")}Suite de <a href="#chat/${p.id}">${esc(p.title)}</a></p>`)); }
  c.messages.forEach((m, i) => box.append(drawMsg(c, m, i))); drawQueue();
  document.title = c.title ? `${c.title} · EloBot` : "EloBot"; showContext(); syncSend(); drawChats(); toEnd(true);
}
function drawMsg(c, m, i) {
  const live = S.live.get(c.id), running = live?.msg === m;
  if (m.role === "user") {
    const d = el(`<article class="msg user" aria-label="Toi"></article>`);
    if (m.images?.length) { const p = el(`<div class="pics"></div>`); m.images.forEach((u) => { const im = new Image(); im.src = u; im.alt = "Image jointe"; p.append(im); }); d.append(p); }
    (m.files || []).forEach((f) => d.append(el(`<span class="file">${icon("clip")}<span>${esc(f.name)}</span></span>`)));
    if (m.content) { const b = el(`<div class="bubble"></div>`); b.textContent = m.content; d.append(b); }
    const a = el(`<div class="acts"><button class="icon" data-do="copy" title="Copier" aria-label="Copier">${icon("copy")}</button><button class="icon" data-do="edit" title="Modifier et renvoyer" aria-label="Modifier et renvoyer">${icon("pen")}</button><button class="icon" data-do="fork" title="Repartir d'ici dans une autre discussion" aria-label="Repartir d'ici dans une autre discussion">${icon("fork")}</button></div>`);
    a.onclick = (e) => { const b = e.target.closest("[data-do]"); if (b?.dataset.do === "copy") copy(m.content, b); if (b?.dataset.do === "edit") edit(c, m, d); if (b?.dataset.do === "fork") fork(c, m); };
    d.append(a); return d;
  }
  const d = el(`<article class="msg bot" aria-label="EloBot"><img src="/elobot/img/logo.svg" alt=""><div><details class="think" hidden><summary>${icon("chev")}<span></span></summary><div></div></details><div class="tools" hidden></div><div class="wait" hidden><i><b></b><b></b><b></b></i><span></span></div><div class="md"></div><div class="made" hidden></div><div class="err" role="alert" hidden>${icon("warn")}<span></span></div><div class="acts" hidden></div></div></article>`);
  d._m = m; m._el = d; paintBot(d, m, running);
  if (!running) botActs(c, m, i, d);
  return d;
}
function paintBot(d, m, running) {
  const th = $(".think", d);
  th.hidden = !m.reasoning;
  if (m.reasoning) { const thinking = running && !m.content; $("summary span", th).textContent = thinking ? "Réfléchit…" : m.think_s ? `A réfléchi ${m.think_s < 60 ? Math.max(1, Math.round(m.think_s)) + " s" : Math.floor(m.think_s / 60) + " min " + Math.round(m.think_s % 60) + " s"}` : "Réflexion";
    if (th.open) { const box = $("div", th), low = box.scrollHeight - box.scrollTop - box.clientHeight < 30; box.textContent = m.reasoning; if (thinking && low) box.scrollTop = box.scrollHeight; } }
  th.ontoggle = () => { if (th.open) $("div", th).textContent = m.reasoning || ""; };
  const T = $(".tools", d), sig = JSON.stringify((m.tools || []).map((t) => [t.id, t.state])); T.hidden = !m.tools?.length;
  if (T._sig !== sig) { T._sig = sig; T.replaceChildren(...(m.tools || []).map(drawTool)); }
  const P = $(".made", d); P.hidden = !m.images?.length; if (m.images?.length && P._n !== m.images[0].length) { P._n = m.images[0].length; P.replaceChildren(...m.images.map((u) => { const im = new Image(); im.src = u; im.alt = "Image créée par le modèle"; return im; })); }
  const w = $(".wait", d); w.hidden = !running || !!m.content; if (!w.hidden) $("span", w).textContent = m._wait || (m.reasoning ? "" : "Je prépare la réponse");
  render($(".md", d), m.content || "");
  $(".err", d).hidden = !m.error; if (m.error) $(".err span", d).textContent = m.error;
}
const TOOL = { write: ["", "prépare sa demande"], run: ["", "travaille…"], ok: ["ok", ""], err: ["bad", "a échoué"], skip: ["warn", "n'a pas été lancé"] };
function drawTool(t) {
  const [cls, txt] = TOOL[t.state] || TOOL.run, args = typeof t.args === "string" ? t.args : t.args ? JSON.stringify(t.args, null, 2) : "";
  return el(`<details class="tool ${cls}"><summary>${icon("wrench")}<b>${esc(t.tool || t.name)}</b><span>${esc([t.server, txt || (t.ms >= 100 && nf(t.ms / 1000, 1) + " s")].filter(Boolean).join(" · "))}</span>${icon("chev")}</summary><div>${args ? `<h4>Demande</h4><pre>${esc(args)}</pre>` : ""}${t.text ? `<h4>Résultat</h4><pre>${esc(t.text.slice(0, 6000))}${t.text.length > 6000 ? "\n…" : ""}</pre>` : ""}</div></details>`);
}
function onTool(m, x) {
  m.tools ||= []; let t = m.tools.findLast((y) => y.id === x.id && y.state !== "ok"); if (x.event === "limit") return; if (!t) m.tools.push(t = { id: x.id, name: x.name, state: "write" });
  if (x.event === "start" && m.content.trim() && !m.content.endsWith("\n\n")) m.content += "\n\n";   // avant et après l'outil : deux paragraphes
  if (x.event === "call") Object.assign(t, { name: x.name, server: x.server, tool: x.tool, args: x.arguments, state: "run" }); if (x.event === "result") Object.assign(t, { state: x.skipped ? "skip" : x.ok ? "ok" : "err", text: x.text || "", ms: x.ms });
}
function stat(s) { const t = s?.timings || {}, n = t.predicted_n || s?.usage?.completion_tokens; return [n && `${nf(n)} tokens`, n >= 8 && t.predicted_per_second && `${nf(t.predicted_per_second)} tokens/s`, s?.finish === "length" && "réponse coupée : limite atteinte"].filter(Boolean).join(" · "); }
function botActs(c, m, i, d) {
  const a = $(".acts", d), last = i === c.messages.length - 1, n = m.versions?.length || 0; a.hidden = false;
  a.innerHTML = `${n > 1 ? `<span class="vers"><button class="icon" data-do="prev" aria-label="Version précédente">${icon("chev")}</button><span>${m.version + 1}/${n}</span><button class="icon" data-do="next" aria-label="Version suivante">${icon("chev")}</button></span>` : ""}
    ${m.content ? `<button class="icon" data-do="copy" title="Copier la réponse" aria-label="Copier la réponse">${icon("copy")}</button>` : ""}${last ? `<button class="icon" data-do="redo" title="Refaire la réponse" aria-label="Refaire la réponse">${icon("redo")}</button>` : ""}${m.content && !m.images ? `<button class="icon" data-do="edit" title="Corriger la réponse" aria-label="Corriger la réponse">${icon("pen")}</button>` : ""}${m.images?.length ? `<button class="btn small" data-do="save">${icon("down")}Enregistrer</button><button class="btn small" data-do="look">${icon("chat")}En parler</button>` : `<button class="icon" data-do="fork" title="Repartir d'ici dans une autre discussion" aria-label="Repartir d'ici dans une autre discussion">${icon("fork")}</button>`}${m.reasoning && !m.content && last ? `<button class="btn small" data-do="now">${icon("bolt")}Répondre sans réfléchir</button>` : ""}<span class="stat">${esc(stat(m.stats))}</span>`;
  a.onclick = (e) => { const b = e.target.closest("[data-do]")?.dataset.do;
    if (b === "copy") copy(m.content, e.target.closest("button")); if (b === "redo") redo(c, m); if (b === "now") redo(c, m, "none"); if (b === "fork") fork(c, m); if (b === "edit") fix(c, m, i, d);
    if (b === "save") { const a = document.createElement("a"); a.href = m._png || m.images[0]; a.download = "image-elobot." + (m._png ? "png" : "jpg"); a.click(); } if (b === "look") { pictureMode(false); S.atts.push({ name: "image", image: m.images[0] }); drawAtts(); input.focus(); }
    if (b === "prev" || b === "next") { pick(m, (m.version + (b === "next" ? 1 : n - 1)) % n); keepChat(c); paintBot(d, m, false); botActs(c, m, i, d); } };
}
const FIELDS = ["content", "reasoning", "stats", "think_s", "error", "model", "tools", "images"];
const snap = (m) => Object.fromEntries(FIELDS.map((k) => [k, m[k]]));
function pick(m, v) { m.versions[m.version] = snap(m); m.version = v; Object.assign(m, m.versions[v]); }
$("#msgs").addEventListener("click", (e) => {
  const b = e.target.closest(".codebox [data-act]"); if (!b) return;
  const box = b.closest(".md > div"), boxes = $$(".codebox", box), code = box._code?.text ?? $("code", b.closest(".codebox")).textContent, lang = box._code?.lang || $("header span", boxes[0]).textContent;
  if (b.dataset.act === "copy") copy(code, b);
  if (b.dataset.act === "save") saveFile("extrait." + ({ python: "py", javascript: "js", typescript: "ts", bash: "sh", powershell: "ps1", markdown: "md", text: "txt", texte: "txt", csharp: "cs", rust: "rs", kotlin: "kt", ruby: "rb", "c++": "cpp" }[lang.toLowerCase()] || (lang || "txt").toLowerCase().replace(/[^a-z0-9]/g, "") || "txt"), code);
  if (b.dataset.act === "preview") preview(code);
});
function preview(html) {
  const d = $("#previewer"), f = document.createElement("iframe"); f.setAttribute("sandbox", "allow-scripts allow-modals"); f.title = "Aperçu de la page"; f.src = "/elobot/preview";
  const on = (e) => { if (e.source === f.contentWindow && e.data === "elobot-preview-ready") { removeEventListener("message", on); f.contentWindow.postMessage(html, "*"); } };
  addEventListener("message", on); $("div", d).replaceChildren(f); d.showModal(); d.onclose = () => { removeEventListener("message", on); $("div", d).replaceChildren(); };
}
$("#previewer button").onclick = () => $("#previewer").close();

/* ------------------------------------------------------------------ envoyer, refaire, modifier */
const clean = (c) => ({ ...c, messages: c.messages.map((m) => Object.fromEntries(Object.entries(m).filter(([k]) => !k.startsWith("_")))) });
async function keepChat(c) { if (!c.id) return; try { const r = await elo("chats/" + c.id, clean(c)); c.title = r.title; c.created = r.created; } catch (e) { fail(e); } }
function toApi(c, until) {
  const out = [], sys = c.system || S.state?.settings?.system; if (sys) out.push({ role: "system", content: sys });
  for (const m of c.messages.slice(0, until)) {
    if (m.role === "assistant") { if (m.images?.length) out.push({ role: "assistant", content: "[Image créée à partir de cette description.]" }); else if (m.content) out.push({ role: "assistant", content: m.content }); continue; }
    const text = ((m.content || "") + (m.files || []).map((f) => `\n\nFichier joint « ${f.name} » :\n\`\`\`\n${f.text}\n\`\`\``).join("")).trim();
    out.push({ role: "user", content: m.images?.length ? [...m.images.map((url) => ({ type: "image_url", image_url: { url } })), { type: "text", text: text || "Décris cette image." }] : text });
  }
  return out;
}
async function answer(c, m, effort) {
  if (c.messages[c.messages.indexOf(m) - 1]?.picture) return drawPicture(c, m);
  const i = c.messages.indexOf(m), abort = new AbortController(), job = { chat: c, msg: m, abort }; S.live.set(c.id, job);
  Object.assign(m, { content: "", reasoning: "", stats: null, error: "", think_s: 0, tools: null, model: S.state?.model, _wait: "" });
  if (S.chat === c) draw(); else drawChats();
  await keepChat(c); loadChats();
  let painted = 0, timer = 0, saved = Date.now(), t0 = 0, n = 0, first = 0;
  const paint = () => { timer = 0; painted = performance.now(); if (S.chat === c && m._el?.isConnected) paintBot(m._el, m, true); if (n > 4 && S.chat === c) $("#live").textContent = `${nf((n - 1) / Math.max(.05, (performance.now() - first) / 1000))} tokens/s`; };
  const soon = () => { if (!timer) timer = setTimeout(paint, Math.max(0, 45 - (performance.now() - painted))); if (Date.now() - saved > 6000) { saved = Date.now(); keepChat(c); } };
  try {
    const set = S.state?.settings || {}, own = Object.fromEntries(["temperature", "top_p", "top_k", "max_tokens", "seed"].filter((k) => set[k] != null).map((k) => [k, set[k]])), tools = set.tools && S.state?.tools > 0;
    const r = await api("/v1/chat/completions", { model: S.state?.model || "elobot", messages: toApi(c, i), stream: true, stream_options: { include_usage: true }, return_progress: true, reasoning_effort: effort || S.effort, ...own, ...(tools && { strata_mcp: true }) }, { signal: abort.signal, raw: true });
    const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = ""; const st = {};
    for (;;) {
      const { value, done } = await rd.read(); if (done) break;
      buf += value; const lines = buf.split("\n"); buf = lines.pop();
      for (const l of lines) {
        if (!l.startsWith("data:")) continue; const raw = l.slice(5).trim(); if (raw === "[DONE]") continue;
        const d = JSON.parse(raw); if (d.error) throw new Error(d.error.message || "Le modèle s'est arrêté.");
        if (d.prompt_progress?.total > 1500) m._wait = `Je lis la discussion : ${Math.round(d.prompt_progress.processed / d.prompt_progress.total * 100)} %`;
        if (d.strata_mcp) onTool(m, d.strata_mcp);
        if (d.usage) st.usage = d.usage; if (d.timings) st.timings = d.timings;
        for (const ch of d.choices || []) {
          const x = ch.delta || {};
          if (x.reasoning_content || x.content) { n++; first ||= performance.now(); }
          if (x.reasoning_content) { t0 ||= performance.now(); m.reasoning += x.reasoning_content; m._wait = ""; }
          if (x.content) { if (t0 && !m.think_s) m.think_s = (performance.now() - t0) / 1000; m.content += x.content; }
          if (ch.finish_reason) st.finish = ch.finish_reason;
        }
        soon();
      }
    }
    m.stats = st; if (m.tools?.length) m.content = m.content.split("<tool_call>")[0].trimEnd();   // une demande d'outil de trop, rendue en texte
    if (!m.content && !m.error) m.error = m.reasoning ? "Le modèle a réfléchi sans donner de réponse. Refais la réponse, ou choisis « Rapide »." : "Le modèle n'a rien répondu. Refais la réponse.";
  } catch (e) {
    if (e.name === "AbortError") { m.stats = { finish: "stop", timings: n > 8 ? { predicted_n: n, predicted_per_second: (n - 1) / ((performance.now() - first) / 1000) } : {} }; if (!m.content) m.error = "Réponse arrêtée."; }
    else m.error = e.message;
  }
  clearTimeout(timer); await settle(c, m);
}
async function settle(c, m) {
  S.live.delete(c.id); $("#live").textContent = "";
  if (m.versions) m.versions[m.version] = snap(m);
  c.updated = Date.now() / 1000;
  if (!c._gone) await keepChat(c);
  if (S.chat === c && m._el?.isConnected) { paintBot(m._el, m, false); botActs(c, m, c.messages.indexOf(m), m._el); showContext(); }
  syncSend(); loadChats(); if (m.error && !S.live.size) refreshState(); pump();
}
async function drawPicture(c, m) {
  const ask0 = c.messages[c.messages.indexOf(m) - 1], abort = new AbortController(), t0 = Date.now(); S.live.set(c.id, { chat: c, msg: m, abort });
  Object.assign(m, { content: "", reasoning: "", stats: null, error: "", images: null, _wait: "Je dessine…" }); if (S.chat === c) draw(); await keepChat(c); loadChats();
  const tick = setInterval(() => { m._wait = `Je dessine… ${Math.round((Date.now() - t0) / 1000)} s`; if (S.chat === c && m._el?.isConnected) paintBot(m._el, m, true); }, 1000);
  try {
    const r = await api("/v1/images/generations", { prompt: ask0.content, size: ask0.picture, response_format: "b64_json" }, { signal: abort.signal });
    m._png = "data:image/png;base64," + r.data[0].b64_json; m.images = [await shrink(await (await fetch(m._png)).blob(), 2048)]; m.stats = { finish: "stop" }; m.think_s = 0;
  } catch (e) { m.error = e.name === "AbortError" ? "Dessin arrêté." : e.message; }
  clearInterval(tick); m._wait = ""; await settle(c, m);
}
/* un message envoyé pendant une réponse attend son tour ; il se reprend ou passe tout de suite */
function pump() { if (S.live.size) return; const q = S.queue.shift(); drawQueue(); if (q) { q.c.messages.push(q.m, { role: "assistant", content: "" }); q.c.updated = Date.now() / 1000; answer(q.c, q.c.messages.at(-1)); } }
function drawQueue() {
  const box = $("#queue"), mine = S.queue.filter((q) => q.c === S.chat); box.hidden = !mine.length; box.innerHTML = "";
  for (const q of mine) {
    const r = el(`<div>${icon("chat")}<span><b>Ensuite :</b> ${esc(q.m.content || q.m.files?.[0]?.name || "image")}</span><button type="button" class="btn small" data-now>Envoyer maintenant</button><button type="button" class="icon" aria-label="Reprendre ce message">${icon("pen")}</button></div>`);
    $("[data-now]", r).onclick = () => { S.queue = [q, ...S.queue.filter((x) => x !== q)]; if (S.live.size) S.live.values().next().value.abort.abort(); else pump(); };
    $(".icon", r).onclick = () => { S.queue = S.queue.filter((x) => x !== q); input.value = [q.m.content, input.value].filter(Boolean).join("\n"); (q.m.images || []).forEach((image) => S.atts.push({ name: "image", image })); (q.m.files || []).forEach((f) => S.atts.push(f)); drawAtts(); grow(); drawQueue(); input.focus(); };
    box.append(r);
  }
}
async function fork(c, m) {
  const i = c.messages.indexOf(m), now = Date.now() / 1000, n = { ...blank(), id: newId(), title: c.title.replace(/ \(suite\)$/, "") + " (suite)", created: now, updated: now, from: c.id, messages: clean({ messages: c.messages.slice(0, m.role === "user" ? i : i + 1) }).messages };
  try { await elo("chats/" + n.id, n); await loadChats(); location.hash = "#chat/" + n.id; if (m.role === "user") setTimeout(() => { input.value = m.content; grow(); input.focus(); }, 250); toast("Nouvelle discussion à partir d'ici. L'ancienne n'a pas bougé."); } catch (e) { fail(e); }
}
function fix(c, m, i, d) {
  const box = $(".md", d), f = el(`<form class="edit"><textarea aria-label="Corriger la réponse"></textarea><div><button type="button" class="btn small">Annuler</button><button class="btn small main">Garder</button></div></form>`), t = $("textarea", f), was = m.content;
  t.value = was; box.hidden = true; box.after(f); t.style.height = Math.min(520, t.scrollHeight + 4) + "px"; t.focus(); const back = () => { f.remove(); box.hidden = false; }; $("button", f).onclick = back;
  t.onkeydown = (e) => { if (e.key === "Escape") { e.stopPropagation(); back(); } };
  f.onsubmit = (e) => { e.preventDefault(); m.content = t.value; back(); paintBot(d, m, false); keepChat(c); toast("Réponse corrigée : le modèle s'appuiera dessus.", "Annuler", () => { m.content = was; paintBot(d, m, false); keepChat(c); }); };
}
function pictureMode(on) { S.picture = on; $("#picbar").hidden = !on; $("#attach").hidden = on; $("#effort").hidden = on; input.placeholder = on ? "Décris l'image à créer…" : "Écris ton message…"; if ($("#view-chat").hidden) location.hash = "#chat"; input.focus(); syncSend(); }
$("#pic-on").onclick = () => pictureMode(true); $("#pic-off").onclick = () => pictureMode(false);
function send() {
  const input = $("#input"), text = input.value.trim(), c = S.chat ||= blank();
  if (S.live.has(c.id) && !text && !S.atts.length) { S.live.get(c.id).abort.abort(); return; }
  if ((!text && !S.atts.length) || S.offline) return;
  const m = { role: "user", content: text, ...(S.picture && { picture: $("#pic-size").value }) }, im = S.atts.filter((a) => a.image).map((a) => a.image), fi = S.atts.filter((a) => a.text != null).map((a) => ({ name: a.name, text: a.text }));
  if (im.length && !S.state?.images) { toast("Ce modèle ne lit pas les images. Choisis-en un autre dans la page Modèles."); return; }
  if (im.length) m.images = im; if (fi.length) m.files = fi;
  if (!c.id) { c.id = newId(); c.created = Date.now() / 1000; c.title = title(text || fi[0]?.name || "Image"); history.replaceState(null, "", "#chat/" + c.id); }
  c.updated = Date.now() / 1000; c.model = S.state?.model; input.value = ""; draft(""); S.atts = []; drawAtts(); grow();
  if (S.live.size) { S.queue.push({ c, m }); drawQueue(); syncSend(); return; }
  c.messages.push(m, { role: "assistant", content: "" }); answer(c, c.messages.at(-1));
}
const title = (t) => { const l = t.split(/\s+/).join(" ").trim(); return l.length > 58 ? l.slice(0, 57).replace(/\s\S*$/, "") + "…" : l; };
function redo(c, m, effort) {
  if (S.live.size) { toast("Une réponse est déjà en cours."); return; }
  if (m.content) { m.versions ||= [snap(m)]; m.versions[m.version || 0] = snap(m); m.version = m.versions.push({}) - 1; }
  answer(c, m, effort);
}
function edit(c, m, d) {
  if (S.live.has(c.id)) { toast("Attends la fin de la réponse, ou arrête-la."); return; }
  const f = el(`<form class="edit"><textarea aria-label="Modifier le message"></textarea><div><button type="button" class="btn small">Annuler</button><button class="btn small main">Renvoyer</button></div></form>`), t = $("textarea", f), kids = [...d.childNodes];
  t.value = m.content; d.replaceChildren(f); t.focus(); t.style.height = Math.min(420, t.scrollHeight + 4) + "px";
  const back = () => d.replaceChildren(...kids); $("button", f).onclick = back;
  t.onkeydown = (e) => { if (e.key === "Escape") back(); if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); f.requestSubmit(); } };
  f.onsubmit = (e) => { e.preventDefault(); const v = t.value.trim(); if (!v && !m.images?.length && !m.files?.length) return; if (S.live.size) { toast("Une autre réponse est en cours."); return; }
    const old = c.messages.slice(), was = m.content, i = c.messages.indexOf(m); m.content = v; c.messages = [...old.slice(0, i + 1), { role: "assistant", content: "" }];
    if (old.length > i + 2) toast("La suite de la discussion a été remplacée.", "Annuler", () => { S.live.get(c.id)?.abort.abort(); setTimeout(() => { m.content = was; c.messages = old; keepChat(c); if (S.chat === c) draw(); }, 300); });
    answer(c, c.messages.at(-1)); };
}
function syncSend() {
  const some = $("#input").value.trim() || S.atts.length, run = S.chat && S.live.has(S.chat.id) && !some, b = $("#send"); b.innerHTML = icon(run ? "stop" : "send"); b.setAttribute("aria-label", run ? "Arrêter la réponse" : "Envoyer"); b.title = run ? "Arrêter (Échap)" : S.live.size ? "Envoyer après la réponse en cours" : "Envoyer (Entrée)";
  b.disabled = !run && (!some || S.offline);
}

/* ------------------------------------------------------------------ zone de saisie, fichiers */
const input = $("#input");
const grow = () => { input.style.height = "auto"; input.style.height = Math.min(innerHeight * .4, input.scrollHeight) + "px"; syncSend(); };
/* un brouillon par discussion : on peut changer de discussion au milieu d'une phrase */
const drafts = store.get("drafts", {}), held = new Map(), where = () => S.chat?.id || "new";
function draft(text) { const k = where(); delete drafts[k]; if (text) drafts[k] = text.slice(0, 20000); const all = Object.keys(drafts); if (all.length > 30) delete drafts[all[0]]; store.set("drafts", drafts); }
const stash = () => { held.set(where(), S.atts); }, unstash = () => { input.value = drafts[where()] || ""; S.atts = held.get(where()) || []; drawAtts(); grow(); };
input.addEventListener("input", () => { grow(); draft(input.value); });
input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); if (input.value.trim() || S.atts.length) send(); } });
$("#composer").onsubmit = (e) => { e.preventDefault(); send(); };
$("#attach").onclick = () => $("#file").click();
$("#file").onchange = (e) => { addFiles(e.target.files); e.target.value = ""; };
input.addEventListener("paste", (e) => { const f = [...(e.clipboardData?.files || [])]; if (f.length) { e.preventDefault(); addFiles(f); } });
let drags = 0; const hasFiles = (e) => e.dataTransfer?.types?.includes("Files");
addEventListener("dragenter", (e) => { if (hasFiles(e)) { drags++; $("#drop").hidden = false; } }); addEventListener("dragleave", (e) => { if (hasFiles(e) && --drags <= 0) { drags = 0; $("#drop").hidden = true; } });
addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); }); addEventListener("drop", (e) => { if (!hasFiles(e)) return; e.preventDefault(); drags = 0; $("#drop").hidden = true; if ($("#view-chat").hidden) location.hash = "#chat"; addFiles(e.dataTransfer.files); });
async function addFiles(list) {
  for (const f of list) {
    try {
      if (S.atts.length >= 12) { toast("12 fichiers au maximum par message."); break; }
      if (f.type.startsWith("image/") && f.type !== "image/svg+xml") S.atts.push({ name: f.name, image: await shrink(f) });
      else { if (f.size > 1500000) throw new Error("trop gros (1,5 Mo au maximum)"); const text = await f.text(); if (text.includes("\0") || (text.match(/\uFFFD/g) || []).length > 20) throw new Error("ce n'est ni une image ni un fichier texte"); S.atts.push({ name: f.name, text }); }
    } catch (e) { toast(`« ${f.name} » n'a pas été ajouté : ${e.message || "fichier illisible"}.`); }
  }
  drawAtts(); input.focus();
}
async function shrink(f, max = 1568) {   // les photos sont réduites : le modèle ne voit pas plus de détails au-delà
  const b = await createImageBitmap(f).catch(() => { throw new Error("image illisible"); }), k = Math.min(1, max / Math.max(b.width, b.height)), c = document.createElement("canvas");
  c.width = Math.round(b.width * k); c.height = Math.round(b.height * k); const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(b, 0, 0, c.width, c.height); return c.toDataURL("image/jpeg", .9);
}
function drawAtts() {
  const box = $("#atts"); box.hidden = !S.atts.length; box.innerHTML = "";
  S.atts.forEach((a, i) => { const d = el(`<div class="att">${a.image ? `<img alt="${esc(a.name)}">` : `<span class="file">${icon("clip")}<span>${esc(a.name)}</span></span>`}<button type="button" aria-label="Retirer ${esc(a.name)}">${icon("x")}</button></div>`); if (a.image) $("img", d).src = a.image; $("button", d).onclick = () => { S.atts.splice(i, 1); drawAtts(); }; box.append(d); });
  syncSend();
}
function setEffort(v, keep) { S.effort = v; $$("#effort button").forEach((b) => { const on = b.dataset.v === v; b.setAttribute("aria-checked", on); b.tabIndex = on ? 0 : -1; }); if (keep) elo("settings", { effort: v }).catch(() => {}); }
$("#effort").onclick = (e) => { const b = e.target.closest("button"); if (b) setEffort(b.dataset.v, true); };
$("#effort").onkeydown = (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const l = $$("#effort button"), n = l[(l.findIndex((b) => b.dataset.v === S.effort) + d + l.length) % l.length]; setEffort(n.dataset.v, true); n.focus(); } };
const IDEAS = [["Explique-moi", "un sujet compliqué avec des mots simples", "Explique-moi avec des mots simples et un exemple concret : "], ["Écris du code", "et explique ce qu'il fait", "Écris un script Python qui "], ["Corrige un texte", "orthographe, style et clarté", "Corrige ce texte et dis-moi ce que tu as changé :\n\n"], ["Crée une page web", "et regarde l'aperçu ici même", "Crée une page web complète, dans un seul fichier HTML, pour "]];
IDEAS.forEach(([a, b, t]) => { const x = el(`<button type="button"><b>${a}</b><span>${b}</span></button>`); x.onclick = () => { input.value = t; grow(); input.focus(); input.setSelectionRange(t.length, t.length); }; $("#ideas").append(x); });

/* ------------------------------------------------------------------ choix du modèle */
$("#pick").onclick = async () => {
  const m = $("#pick-menu"), open = m.hidden; m.hidden = !open; $("#pick").setAttribute("aria-expanded", open); if (!open) return;
  m.innerHTML = `<button disabled>Lecture des modèles…</button>`;
  try {
    const { installed } = await elo("models"); m.innerHTML = "";
    for (const r of installed) { const b = el(`<button type="button" role="menuitem" ${r.ok ? "" : "disabled"}><span class="grow">${esc(r.short)}<small>${esc(r.ok ? [r.quant, r.context && nf(r.context / 1024) + "K de contexte", r.images && "lit les images"].filter(Boolean).join(" · ") : r.problem)}</small></span>${r.current ? icon("check") : ""}</button>`); b.onclick = () => { closePick(); if (!r.current || r.status !== "loaded") load(r); }; m.append(b); }
    m.append(el("<hr>"), el(`<a href="#modeles" role="menuitem">${icon("plus")}Installer un autre modèle</a>`));
  } catch (e) { m.innerHTML = `<button disabled>${esc(e.message)}</button>`; }
};
const closePick = () => { $("#pick-menu").hidden = true; $("#pick").setAttribute("aria-expanded", false); };
addEventListener("pointerdown", (e) => { if (!$("#picker").contains(e.target)) closePick(); });
export async function load(r) {
  $("#dot").className = "dot wait"; $("#pick-name").textContent = `Chargement de ${r.short}…`;
  try {
    if (r.engine === "strata" || S.state?.engine === "strata") { await elo("use", { model: r.id }); await comeback(r.id); } else await api("/api/models/load", { model: r.id });
    toast(`${r.short} est prêt.`);
  } catch (e) { fail(e); }
  await refreshState();
}
/* le serveur redémarre (autre moteur, réglage à appliquer) : on attend qu'il réponde avec le bon modèle chargé */
async function comeback(id) {
  await new Promise((ok) => setTimeout(ok, 2500));
  for (let i = 0; i < 200; i++) { try { const s = await elo("state"); if (s.loaded && (!id || s.id === id)) return; } catch {} await new Promise((ok) => setTimeout(ok, 1500)); }
  throw new Error("Le modèle n'est pas revenu. Regarde pourquoi avec : elobot logs");
}
export async function restart() {
  if (S.live.size) { toast("Une réponse est en cours : attends sa fin."); return; }
  $("#dot").className = "dot wait"; $("#pick-name").textContent = "Redémarrage…"; toast("Le modèle redémarre, compte une vingtaine de secondes.");
  try { const id = S.state?.id; await elo("restart", {}); await comeback(id); toast("C'est appliqué."); } catch (e) { fail(e); } await refreshState();
}

/* ------------------------------------------------------------------ pages, menu, raccourcis */
async function route() {
  const [name, id] = (location.hash.slice(1) || "chat").split("/"), isChat = !views[name]; stash();
  stopViews(); $$(".view").forEach((v) => { v.hidden = v.id !== "view-" + (isChat ? "chat" : name); });
  $$(".nav a").forEach((a) => { const on = a.dataset.view === name; a.classList.toggle("on", on); on ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"); });
  closePick(); if (innerWidth <= 860) side(false);
  if (!isChat) { document.title = $(`.nav a[data-view="${name}"]`).textContent.trim() + " · EloBot"; showContext(); drawChats(); views[name]($("#view-" + name)); return; }
  if (id && S.chat?.id !== id) { try { S.chat = await getChat(id); } catch (e) { fail(e); S.chat = null; history.replaceState(null, "", "#chat"); } } else if (!id && S.chat?.id) S.chat = null;
  draw(); unstash(); if (matchMedia("(hover: hover)").matches) input.focus();
}
addEventListener("hashchange", route);
const side = (open) => { $("#app").classList.toggle("closed", !open); $("#shade").hidden = !open; if (innerWidth > 860) store.set("side", open); };
$("#side-close").onclick = $("#shade").onclick = () => side(false); $("#side-open").onclick = () => side(true);
$("#new").onclick = () => { S.chat = null; if (location.hash === "#chat") route(); else location.hash = "#chat"; };
$("#search").oninput = search; $("#open-menu").onclick = $("#menu-top").onclick = () => openMenu();
export const act = {
  side, exportNow: () => S.chat?.messages.length ? exportChat(S.chat) : toast("Ouvre d'abord une discussion."),
  redoLast: () => { const m = S.chat?.messages.at(-1); if (m?.role === "assistant") redo(S.chat, m); else toast("Il n'y a pas encore de réponse à refaire."); },
  picture: async () => { if (S.state?.image_model) { pictureMode(true); return; } if (S.state?.engine === "strata") { toast("Charge d'abord un modèle du moteur PolyStrata : la création d'images s'y ajoute."); return; } context(S.state?.id, true); },
}; $("#export").onclick = () => exportChat(S.chat);
export function setTheme(t) { try { t ? localStorage.setItem("elobot-theme", t) : localStorage.removeItem("elobot-theme"); } catch {} t ||= matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"; document.documentElement.dataset.theme = t; $('meta[name="theme-color"]').content = t === "dark" ? "#0A1020" : "#FFFFFF"; }
$("#theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
addEventListener("keydown", (e) => {
  const mod = e.ctrlKey || e.metaKey;
  if (mod && !e.shiftKey && e.key.toLowerCase() === "k") { e.preventDefault(); if (!$("#dialog").open) openMenu(); }
  else if (e.key === "?" && !mod && !e.target.closest("input,textarea,select") && !$("dialog[open]")) keys();
  else if (mod && !e.shiftKey && e.key.toLowerCase() === "b") { e.preventDefault(); side($("#app").classList.contains("closed")); }
  else if (mod && e.shiftKey && e.key.toLowerCase() === "o") { e.preventDefault(); $("#new").click(); }
  else if (e.key === "Escape" && !$("#dialog").open && !$("#previewer").open && !$("#menu").open && !$(".menu.float")) { if (!$("#pick-menu").hidden) closePick(); else if (S.live.has(S.chat?.id)) S.live.get(S.chat.id).abort.abort(); }
});
export function installBadge(j) { const b = $("#nav-install"), on = j?.state === "running"; b.hidden = !on; if (on) b.textContent = j.total_bytes ? Math.floor(j.done_bytes / j.total_bytes * 100) + " %" : "…"; }

(async () => {
  side(innerWidth > 860 && store.get("side", true)); if (/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) try { key = (await (await fetch("/elobot/api/key")).json()).key || ""; } catch {}
  await refreshState(); setEffort(S.state?.settings?.effort || "none");
  await loadChats(); await route();
  setInterval(async () => { if (document.hidden) return; const was = S.offline; if (!S.live.size) await refreshState(); if (was && !S.offline) loadChats(); try { installBadge((await elo("install")).install); } catch {} }, 5000);
  addEventListener("focus", () => { if (!S.live.size) loadChats(); });
})();
