// Le menu des fonctions (Ctrl+K) : tout ce qu'EloBot sait faire, au même endroit. La liste vient de features.json, comme dans le terminal.
import { esc, icon } from "./md.js";
import { openApp, openCode } from "./views.js";
import { toggleRobot } from "./robot.js";
import { $, $$, el, nf, api, elo, toast, fail, ask, copy, S, load, refreshState, setTheme, act, installBadge } from "./app.js";

let groups = null, shown = [], at = 0, wait = 0;
const plain = (s) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const box = () => $("#menu");

export async function openMenu(text = "") {
  const d = box(); if (d.open) { d.close(); return; }
  try { groups ||= await (await fetch("/elobot/features.json")).json(); } catch { toast("Le menu n'a pas pu être lu : EloBot est-il en marche ?"); return; }
  d.innerHTML = `<label class="msearch">${icon("search")}<input type="text" placeholder="Que veux-tu faire ?" aria-label="Chercher une fonction, une discussion ou un modèle" autocomplete="off" spellcheck="false"><kbd>Échap</kbd></label><div class="mscroll"><div class="mlist"></div></div>`;
  const i = $("input", d); i.value = text; d.showModal(); i.focus(); draw(text);
  i.oninput = () => draw(i.value);
  d.onkeydown = (e) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (step) { e.preventDefault(); mark(at + step); }
    else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && !i.value) { e.preventDefault(); beside(e.key === "ArrowRight" ? 1 : -1); }
    else if (e.key === "Enter") { e.preventDefault(); shown[at]?.click(); }
  };
  d.onclick = (e) => { if (e.target === d) d.close(); };
}
function mark(n) { if (!shown.length) return; shown[at]?.classList.remove("on"); at = (n + shown.length) % shown.length; shown[at].classList.add("on"); shown[at].scrollIntoView({ block: "nearest" }); }
function beside(dir) {
  const r = shown[at]?.getBoundingClientRect(); if (!r) return; let best = -1, far = 1e9;
  shown.forEach((b, n) => { const q = b.getBoundingClientRect(), dx = (q.left - r.left) * dir; if (dx > 20) { const f = dx * 3 + Math.abs(q.top - r.top); if (f < far) { far = f; best = n; } } });
  if (best >= 0) mark(best);
}
const row = (ic, title, text, key) => el(`<button type="button" class="mi"><i>${icon(ic)}</i><span><b>${esc(title)}</b><small>${esc(text)}</small></span>${key ? `<kbd>${esc(key)}</kbd>` : ""}</button>`);
function section(list, name, rows) { const g = el(`<section><h2>${esc(name)}</h2></section>`); rows.forEach((r) => g.append(r)); list.append(g); }
function draw(text) {
  const list = $(".mlist", box()), q = plain(text.trim()), words = q.split(/\s+/); list.innerHTML = ""; list.classList.toggle("found", !!q);
  for (const g of groups) {
    const rows = g.items.filter((f) => !f.termonly && (!q || words.every((w) => plain(`${f.title} ${f.text} ${g.group}`).includes(w)))).map((f) => { const b = row(f.icon, f.title, f.text, f.key); b.onclick = () => { box().close(); run(f.id); }; return b; });
    if (rows.length) section(list, g.group, rows);
  }
  shown = $$(".mi", list); at = 0; shown[0]?.classList.add("on"); clearTimeout(wait);
  if (q.length < 2) return;
  wait = setTimeout(async () => {
    try {
      const [m, c] = await Promise.all([elo("models"), elo("chats?q=" + encodeURIComponent(text.trim()))]); if (!box().open || $("input", box()).value !== text) return;
      const models = m.installed.filter((r) => r.ok && plain(r.title + r.short).includes(q)).map((r) => { const b = row("box", r.short, r.current ? "En marche" : "Le charger maintenant"); b.onclick = () => { box().close(); if (!r.current) load(r); }; return b; });
      const chats = c.chats.slice(0, 8).map((r) => { const b = row("chat", r.title, r.hit || new Date(r.updated * 1000).toLocaleDateString("fr-FR", { day: "numeric", month: "long" })); b.onclick = () => { box().close(); location.hash = "#chat/" + r.id; }; return b; });
      if (models.length) section(list, "Modèles installés", models); if (chats.length) section(list, "Discussions", chats);
      const keep = shown[at]; shown = $$(".mi", list); at = Math.max(0, shown.indexOf(keep)); if (!keep) mark(0);
      if (!shown.length) list.innerHTML = `<p class="muted">Rien ne correspond à « ${esc(text)} ».</p>`;
    } catch (e) { fail(e); }
  }, 160);
}

/* ------------------------------------------------------------------ ce que fait chaque ligne */
const goto = (hash, sel) => { location.hash = hash; if (sel) setTimeout(() => { const x = $(sel); x?.scrollIntoView({ behavior: "smooth", block: "start" }); x?.querySelector("input,textarea,button,select")?.focus({ preventScroll: true }); }, 350); };
const RUN = {
  new: () => $("#new").click(), chats: () => { act.side(true); $("#search").focus(); }, attach: () => $("#file").click(), think: () => { goto("#chat"); setTimeout(() => $('#effort [aria-checked="true"]')?.focus(), 200); },
  redo: () => act.redoLast(), picture: () => act.picture(), tools: () => goto("#reglages", "#s-tools"), export: () => act.exportNow(), import: () => $("#import").click(),
  switch: () => $("#pick").click(), install: () => goto("#modeles"), own, context, unload, monitor: () => goto("#moniteur"), bench, tune: () => terminal("tune", "Chercher les réglages les plus rapides ?", "Une fenêtre s'ouvre et mesure pendant environ 20 minutes. EloBot s'arrête pendant ce temps, puis revient tout seul."),
  check, code: () => openApp({ id: "elobot", title: "EloBot Code" }), codeweb: () => openCode(), animate: () => toast(toggleRobot() ? "Le robot suit la souris." : "Le logo ne bouge plus."), deep: () => open("/moteur", "_blank", "noopener"), harness: () => goto("#harness"), api: address, lan: () => goto("#reglages", "#s-access"), system: () => goto("#reglages", "#s-answers"), engine: () => goto("#reglages", "#s-engine"),
  theme: () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true), update: () => terminal("update", "Mettre le moteur à jour ?", "Une fenêtre s'ouvre. Le moteur te dit ce qu'il y a de nouveau et te demande avant de remplacer quoi que ce soit."), keys,
};
export const run = (id) => { try { RUN[id]?.(); } catch (e) { fail(e); } };

export async function terminal(command, title, text) { if (await ask({ title, text, ok: "Ouvrir" })) try { toast((await elo("terminal", { command })).message); } catch (e) { fail(e); } }
export const CONTEXTS = [["", "Conseillé pour ce modèle"], ["32768", "32K : le plus léger"], ["65536", "64K"], ["131072", "128K : bien pour un assistant de code"], ["262144", "256K : le plus long"]];
export const contextField = (value) => `<div class="field"><label for="ctx-s">Contexte (ce qu'il garde en tête)</label><select id="ctx-s" name="context">${CONTEXTS.map(([v, t]) => `<option value="${v}" ${String(value || "") === v ? "selected" : ""}>${t}</option>`).join("")}</select></div>`;
const started = (r) => { installBadge(r.install); location.hash = "#modeles"; toast("C'est parti : tu peux suivre l'avancement dans la page Modèles."); };
export async function own() {
  const v = await ask({ title: "Utiliser mon fichier GGUF", text: "EloBot reconnaît le modèle, prépare ses réglages et se sert du fichier là où il est.", ok: "Installer",
    html: `<div class="field"><label for="own-p">Chemin du fichier .gguf ou de son dossier</label><input type="text" id="own-p" name="path" placeholder="C:\\Modeles\\mon-modele.gguf" autocomplete="off"></div>${contextField("")}<p style="margin:14px 0 0"><label class="check"><input type="checkbox" name="images">Lire les images, si ce modèle le peut</label></p>` });
  if (v?.get("path")) try { started(await elo("install/own", { path: v.get("path"), context: Number(v.get("context")) || null, images: v.get("images") === "on" })); } catch (e) { fail(e); }
}
export async function context(id, pictures = false) {
  try {
    const { installed } = await elo("models"), r = installed.find((x) => x.id === id) || installed.find((x) => x.current); if (!r) { toast("Aucun modèle n'est installé."); return; }
    const v = await ask({ title: `Réglages de ${r.short}`, text: "Rien n'est retéléchargé : EloBot refait seulement la préparation, en une minute ou deux.", ok: "Appliquer",
      html: `${contextField(r.context)}<p style="margin:14px 0 0"><label class="check"><input type="checkbox" name="images" ${r.images ? "checked" : ""}>Lire les images</label></p>${r.engine === "strata" ? "" : `<p style="margin:10px 0 0"><label class="check"><input type="checkbox" name="pictures" ${pictures ? "checked" : ""}>Créer des images avec Qwen-Image (environ 10 Go de plus)</label></p>`}` });
    if (v) started(await elo("configure", { model: r.id, context: Number(v.get("context")) || null, images: v.get("images") === "on", pictures: v.get("pictures") === "on" }));
  } catch (e) { fail(e); }
}
export async function unload() {
  try {
    if (S.state?.loaded === false) { toast("Je recharge le modèle…"); await api("/load", {}); toast("Le modèle est de retour."); }
    else { await api("/unload", {}); toast("La carte graphique est libre. Le modèle revient à ta prochaine question.", "Recharger", unload); }
  } catch (e) { fail(e); } refreshState();
}
async function address() { try { const { generic: g } = await elo("connect"); await copy(g.openai); toast(`Adresse copiée : ${g.openai}\nModèle : ${g.model}`, "Tout voir", () => goto("#harness")); } catch (e) { fail(e); } }
export const checkRows = (rows) => `<ul class="checks">${rows.map((r) => `<li class="${r.state}">${icon({ ok: "check", warn: "warn", bad: "x" }[r.state])}<b>${esc(r.name)}</b><span>${esc(r.text)}</span></li>`).join("")}</ul>`;
export async function check() { try { const { rows } = await elo("check"), n = rows.filter((r) => r.state !== "ok").length; ask({ title: n ? `${n} point${n > 1 ? "s" : ""} à regarder` : "Tout va bien", html: checkRows(rows), ok: "Fermer", alone: true }); } catch (e) { fail(e); } }
export async function bench() {
  if (S.live.size) { toast("Attends la fin de la réponse en cours : elle fausserait la mesure."); return; }
  const done = ask({ title: "Test de vitesse", html: `<div class="bench"><p class="muted">Première question…</p></div>`, ok: "Fermer", alone: true }), out = [];
  const list = [["Code", "Écris une fonction Python complète et commentée qui analyse un fichier de log, compte les erreurs par heure et affiche un histogramme en texte. Explique ensuite le code."], ["Texte", "Raconte en détail l'histoire d'un pêcheur qui trouve une vieille carte marine. Environ 400 mots."]];
  try {
    for (const [name, q] of list) {
      const r = await api("/v1/chat/completions", { model: S.state?.model || "elobot", messages: [{ role: "user", content: q }], reasoning_effort: "none", temperature: 0, max_tokens: 400 });
      out.push([name, r.timings?.predicted_per_second || 0]); const b = $(".bench"); if (!b) return;
      b.innerHTML = out.map(([n, v]) => `<div><span>${n}</span><b>${nf(v)}</b><small>tokens/s</small></div>`).join("") + (out.length < list.length ? `<p class="muted">Deuxième question…</p>` : `<p class="muted">Un token fait environ trois quarts de mot.</p>`);
    }
  } catch (e) { fail(e); } await done;
}
export function keys() {
  const K = [["Menu des fonctions", "Ctrl+K"], ["Nouvelle discussion", "Ctrl+Maj+O"], ["Replier la colonne de gauche", "Ctrl+B"], ["Envoyer", "Entrée"], ["Aller à la ligne", "Maj+Entrée"], ["Arrêter la réponse", "Échap"], ["Cette aide", "?"]];
  ask({ title: "Raccourcis clavier", html: `<dl class="keys">${K.map(([a, b]) => `<dt>${a}</dt><dd><kbd>${b}</kbd></dd>`).join("")}</dl>`, ok: "Fermer", alone: true });
}
