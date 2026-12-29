// Les pages Modèles, Moniteur, Harness et Réglages.
import { esc, icon } from "./md.js";
import { $, $$, el, nf, api, elo, toast, fail, ask, copy, S, load, refreshState, setTheme, installBadge, restart } from "./app.js";
import { run, own, context, contextField, unload } from "./menu.js";

let timers = [];
export function stopViews() { timers.forEach(clearInterval); timers = []; }
const every = (ms, fn) => { timers.push(setInterval(() => { if (!document.hidden) fn(); }, ms)); };
const go = (n) => n >= 1e9 ? nf(n / 1e9, 1) + " Go" : nf(n / 1e6) + " Mo";
const mins = (s) => s < 90 ? "environ une minute" : s < 5400 ? `environ ${Math.round(s / 60)} min` : `environ ${nf(s / 3600, 1)} h`;
const page = (box, title, lead) => { box.innerHTML = `<div class="in"><header><h1>${title}</h1><p class="lead">${lead}</p></header></div>`; box.scrollTop = 0; return box.firstElementChild; };

/* ------------------------------------------------------------------ Modèles */
const FIT = { ok: ["ok", "check", "À l'aise sur ce PC"], tight: ["warn", "warn", "Tient juste"], slow: ["warn", "warn", "Lent : lu depuis le SSD"], linux: ["", "x", "Pas sous Windows"] };
async function modeles(box) {
  const p = page(box, "Modèles", "Choisis celui qui répond, ou installe-en un autre. Un seul modèle tourne à la fois sur la carte graphique.");
  const have = el(`<section class="card"><h2>Installés</h2><div class="muted">Lecture…</div></section>`), job = el(`<section class="card" hidden></section>`), cat = el(`<section><h2>À installer</h2><p class="muted">Lecture du catalogue…</p></section>`);
  p.append(job, have, cat);
  let was = null, current = "", ids = null;
  const drawJob = (j) => {
    installBadge(j); job.hidden = !j || (j.state !== "running" && (Date.now() / 1000 - (j.finished || 0) > 900 || job.dataset.off === String(j.started) || (j.state === "done" && ids && !ids.includes(j.installed)))); if (!j) return;
    if (was === "running" && j.state !== "running") { drawHave(); drawCat(); } was = j.state; if (job.hidden) return;
    const pct = j.total_bytes ? j.done_bytes / j.total_bytes * 100 : 0, left = j.speed > 0 ? (j.total_bytes - j.done_bytes) / j.speed : 0;
    job.innerHTML = j.state === "running" ? `<div class="flex"><h2>Installation de ${esc(j.title)}</h2><span class="grow"></span><button class="btn small" data-x>Arrêter</button></div><div class="bar-p" role="progressbar" aria-valuenow="${Math.round(pct)}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i></div><div class="muted small">${esc(j.step)}${j.total_bytes ? ` · ${go(j.done_bytes)} sur ${go(j.total_bytes)}${j.speed > 1e5 ? ` · ${nf(j.speed / 1e6)} Mo/s · encore ${mins(left)}` : ""}` : ""}<br>Tu peux fermer cette page : l'installation continue.</div>`
      : j.state === "done" ? `<div class="flex"><span class="tag ok">${icon("check")}Terminé</span><b>${esc(j.title)} est ${j.again ? "réglé" : "installé"}.</b><span class="grow"></span>${!j.installed ? "" : j.installed !== current ? `<button class="btn small main" data-use>L'utiliser</button>` : j.finished > (S.state?.started || 0) ? `<button class="btn small main" data-apply>Redémarrer pour appliquer</button>` : ""}<button class="btn small" data-off>Fermer</button></div>`
        : `<div class="flex"><span class="tag bad">${icon("warn")}${j.state === "cancelled" ? "Arrêtée" : "Échec"}</span><b>${esc(j.title)}</b><span class="grow"></span><button class="btn small main" data-again>Reprendre</button><button class="btn small" data-off>Fermer</button></div>${j.error ? `<p class="lead small" style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(j.error)}</p>` : ""}`;
    const on = (s, f) => { const b = $(s, job); if (b) b.onclick = f; };
    on("[data-x]", async () => { if (await ask({ title: "Arrêter l'installation ?", text: "Ce qui est déjà téléchargé est gardé : tu pourras reprendre.", ok: "Arrêter" })) try { toast((await elo("install/cancel", {})).message); poll(); } catch (e) { fail(e); } });
    on("[data-apply]", async () => { job.dataset.off = j.started; job.hidden = true; await restart(); drawHave(); }); on("[data-off]", () => { job.dataset.off = j.started; job.hidden = true; }); on("[data-use]", async () => { const r = (await elo("models")).installed.find((x) => x.id === j.installed); if (r) { await load(r); drawHave(); } });
    on("[data-again]", async () => { try { drawJob((await elo("install", { family: j.family, model: j.model, context: j.context, images: j.images })).install); } catch (e) { fail(e); } });
  };
  const poll = async () => { try { drawJob((await elo("install")).install); } catch {} };
  const drawHave = async () => {
    try {
      const { installed } = await elo("models"); current = installed.find((r) => r.current)?.id || ""; ids = installed.map((r) => r.id); have.innerHTML = "<h2>Installés</h2>" + (installed.length ? "" : `<p class="lead">Aucun modèle pour l'instant.</p>`);
      for (const r of installed) {
        const x = el(`<div class="inst"><div><b>${esc(r.title)}</b><div class="muted small">${esc(r.ok ? [r.context && nf(r.context / 1024) + "K de contexte", r.images && "lit les images", r.engine === "strata" && "moteur Strata"].filter(Boolean).join(" · ") : r.problem)}</div></div>${r.current ? `<span class="tag ok">${icon("check")}${r.status === "loaded" ? "En marche" : "Choisi"}</span>` : ""}<div class="flex">${!r.current && r.ok ? `<button class="btn small main" data-u>Utiliser</button>` : ""}${r.current ? `<button class="btn small" data-v>${r.status === "loaded" ? "Libérer la carte" : "Recharger"}</button>` : ""}<button class="btn small" data-c>Réglages</button>${!r.current ? `<button class="btn small bad" data-d>Supprimer</button>` : ""}</div></div>`);
        $("[data-c]", x).onclick = () => context(r.id); const v = $("[data-v]", x); if (v) v.onclick = async () => { v.disabled = true; await unload(); drawHave(); };
        const u = $("[data-u]", x), d = $("[data-d]", x);
        if (u) u.onclick = async () => { u.disabled = true; u.textContent = "Chargement…"; await load(r); drawHave(); };
        if (d) d.onclick = async () => { try { const { text } = await elo("removal", { model: r.id }); if (await ask({ title: `Supprimer ${r.short} ?`, text: `${r.title}\n${text}`, ok: "Supprimer", bad: true })) { d.disabled = true; toast((await elo("remove", { model: r.id })).message); drawHave(); drawCat(true); } } catch (e) { fail(e); d.disabled = false; } };
        have.append(x);
      }
    } catch (e) { have.innerHTML = `<h2>Installés</h2><p class="lead">${esc(e.message)}</p>`; }
  };
  const drawCat = async () => {
    try {
      const c = await elo("catalog"), n = c.families.reduce((a, f) => a + f.sizes.length, 0), pc = c.pc; drawJob(c.install);
      const q0 = $("[data-q]", cat)?.value || "", only0 = $("[data-only]", cat)?.checked ?? true;
      cat.innerHTML = `<h2>À installer</h2><p class="lead">${c.families.length} familles, ${n} versions. Ton PC : ${esc(pc.gpu || "sans carte graphique")} ${nf(pc.vram_gb)} Go, ${nf(pc.ram_gb)} Go de RAM, ${nf(pc.disk_free_gb)} Go libres sur le disque.</p>
        <div class="filters" style="margin:16px 0"><label class="search">${icon("search")}<input data-q type="search" placeholder="Chercher un modèle" aria-label="Chercher un modèle" value="${esc(q0)}"></label><label class="check"><input type="checkbox" data-only ${only0 ? "checked" : ""}>Seulement ce qui tient sur ce PC</label><button class="btn small" data-own>${icon("file")}Mon fichier GGUF</button></div><div class="fams"></div>`;
      const list = $(".fams", cat);
      const show = () => {
        const q = $("[data-q]", cat).value.trim().toLowerCase(), only = $("[data-only]", cat).checked, open = new Set($$(".fam[open]", list).map((x) => x.dataset.f)); list.innerHTML = "";
        for (const f of c.families) {
          const sizes = f.sizes.filter((z) => !only || z.fit === "ok" || z.fit === "tight" || z.installed); if (!sizes.length || (q && !(f.title + f.about + f.by + f.family).toLowerCase().includes(q))) continue;
          const lo = Math.min(...sizes.map((z) => z.download_gb)), hi = Math.max(...sizes.map((z) => z.download_gb));
          const d = el(`<details class="fam" data-f="${esc(f.family)}" ${open.has(f.family) ? "open" : ""}><summary><div><b>${esc(f.title)}</b> ${f.images ? `<span class="tag">${icon("img")}images</span>` : ""}<p>${esc(f.about)}</p></div><span class="muted small">${lo === hi ? nf(lo) : nf(lo) + " à " + nf(hi)} Go</span>${icon("chev")}</summary><div class="scrollx"><table class="sizes"><thead><tr><th>Version</th><th>Téléchargement</th><th class="hide">Mémoire</th><th>Sur ce PC</th><th></th></tr></thead><tbody></tbody></table></div></details>`);
          for (const z of sizes) {
            const [cls, ic, txt] = FIT[z.fit], r = el(`<table><tbody><tr><td><b>${esc(z.model)}</b>${f.rec.includes(z.model) ? ` <span class="tag">conseillé</span>` : ""}</td><td class="num">${nf(z.download_gb, 1)} Go</td><td class="num hide">${nf(z.need_gb, 1)} Go</td><td><span class="tag ${cls}">${icon(ic)}${txt}</span></td><td>${z.installed ? `<span class="tag ok">${icon("check")}Installé</span>` : `<button class="btn small" ${z.fit === "linux" ? "disabled" : ""}>Installer</button>`}</td></tr></tbody></table>`).querySelector("tr");
            const b = $("button", r); if (b) b.onclick = () => install(f, z, pc, drawJob); $("tbody", d).append(r);
          }
          list.append(d);
        }
        if (!list.children.length) list.innerHTML = `<p class="muted">Aucun modèle ne correspond.</p>`;
      };
      $("[data-own]", cat).onclick = own; $("[data-q]", cat).oninput = show; $("[data-only]", cat).onchange = show; show();
    } catch (e) { cat.innerHTML = `<h2>À installer</h2><p class="lead">${esc(e.message)}</p>`; }
  };
  drawHave(); drawCat(); every(1000, poll);
}
async function install(f, z, pc, done) {
  if (z.download_gb + 8 > pc.disk_free_gb) { toast(`Pas assez de place : il faut ${nf(z.download_gb + 8)} Go, il reste ${nf(pc.disk_free_gb)} Go.`); return; }
  const v = await ask({ title: `Installer ${f.title} ${z.model} ?`, text: `${nf(z.download_gb, 1)} Go à télécharger au plus.${z.fit === "slow" ? "\nCe modèle dépasse la mémoire de ton PC : il marchera, mais lentement." : z.fit === "tight" ? "\nIl tient juste en mémoire : attends-toi à moins de vitesse que Qwen4." : ""}${f.license ? "\nLicence : " + f.license : ""}${f.engine === "strata-app" ? "\nCe modèle passe par ton Strata : il y sera visible aussi." : ""}`, ok: "Installer",
    html: `${contextField("")}${f.images ? `<p style="margin:14px 0 0"><label class="check"><input type="checkbox" name="images" checked>Lire les images (environ 1 Go de plus)</label></p>` : ""}` });
  if (!v) return;
  try { const r = await elo("install", { family: f.family, model: z.model, context: Number(v.get("context")) || null, images: v.get("images") === "on" }); done(r.install); $("#view-modeles").scrollTo({ top: 0, behavior: "smooth" }); } catch (e) { fail(e); }
}

/* ------------------------------------------------------------------ Moniteur */
function spark(box, data, unit, max) {
  const v = data.filter((x) => x != null).slice(-60); if (v.length < 2) { box.innerHTML = ""; return; }
  const W = 200, H = 42, top = max || Math.max(...v, 1) * 1.1, x = (i) => i / (v.length - 1) * W, y = (n) => H - 2 - Math.min(1, n / top) * (H - 6), line = v.map((n, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(n).toFixed(1)}`).join("");
  if (!$("svg", box)) {
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><path class="area"/><path class="ln"/><path class="cur"/></svg><span class="tip" hidden></span>`;
    box.onpointermove = (e) => { box._x = (e.clientX - box.getBoundingClientRect().left) / box.clientWidth; box._draw(); }; box.onpointerleave = () => { box._x = null; box._draw(); };
  }
  $(".ln", box).setAttribute("d", line); $(".area", box).setAttribute("d", `${line}L${W} ${H}L0 ${H}Z`);
  box._draw = () => { const t = $(".tip", box), c = $(".cur", box); t.hidden = box._x == null; if (box._x == null) { c.setAttribute("d", ""); return; } const i = Math.max(0, Math.min(v.length - 1, Math.round(box._x * (v.length - 1)))); c.setAttribute("d", `M${x(i)} 0V${H}`); t.style.left = Math.max(12, Math.min(88, i / (v.length - 1) * 100)) + "%"; t.textContent = `${nf(v[i], v[i] < 10 ? 1 : 0)} ${unit}, il y a ${v.length - 1 - i} s`; };
  box._draw();
}
const STATES = { idle: "Au repos", reading: "Lit ta demande", generating: "Écrit", thinking: "Réfléchit", queued: "En attente", loading: "Charge le modèle", unloaded: "Modèle déchargé" };
async function moniteur(box) {
  const p = page(box, "Moniteur", "Ce que fait ton PC pendant que le modèle travaille. Survole une courbe pour lire la dernière minute.");
  const head = el(`<div class="flex"><span class="tag" data-s>…</span><span class="muted" data-t></span></div>`), tiles = el(`<div class="tiles"></div>`), reqs = el(`<section class="card"><h2>Dernières réponses</h2><div class="scrollx"></div></section>`), T = {};
  for (const [id, name, plot] of [["speed", "Vitesse d'écriture", 1], ["gpu", "Carte graphique", 1], ["vram", "Mémoire de la carte", 0], ["temp", "Température de la carte", 1], ["power", "Consommation de la carte", 1], ["ram", "Mémoire vive", 0], ["cpu", "Processeur", 1], ["disk", "Lecture du SSD", 1], ["pcie", "Échanges avec la carte", 1], ["ctx", "Mémoire de la discussion", 0]]) { T[id] = el(`<div class="card tile"><h3>${name}</h3><div class="v">–</div><div class="s"></div>${plot ? `<div class="spark"></div>` : `<div class="meter"><i style="width:0"></i></div>`}</div>`); tiles.append(T[id]); }
  const tools = el(`<div class="flex"><button class="btn small" data-r="bench">${icon("gauge")}Tester la vitesse</button><button class="btn small" data-r="check">${icon("check")}Vérifier le PC</button><button class="btn small" data-r="unload">${icon("power")}Libérer la carte</button><button class="btn small" data-r="deep">${icon("eye")}Vues techniques</button></div>`); tools.onclick = (e) => { const b = e.target.closest("[data-r]"); if (b) run(b.dataset.r); };
  p.append(head, tiles, tools, reqs);
  const put = (id, v, unit, sub, warn) => { $(".v", T[id]).innerHTML = v == null ? "–" : `${v} <small>${unit}</small>`; const s = $(".s", T[id]); s.className = "s" + (warn ? " warn" : ""); s.innerHTML = (warn ? icon("warn") : "") + esc(sub || ""); };
  const tick = async () => {
    let m; try { m = await api("/metrics"); } catch (e) { $("[data-s]", head).textContent = "Hors ligne"; $("[data-t]", head).textContent = e.message; return; }
    const h = m.hardware || {}, H = m.history || {}, l = m.live || {}, r0 = m.requests?.[0], g = 1073741824;
    $("[data-s]", head).textContent = STATES[l.state] || l.state || "Au repos"; $("[data-s]", head).className = "tag" + (l.state && l.state !== "idle" ? " ok" : "");
    $("[data-t]", head).textContent = l.state === "reading" && l.prompt_total ? `${nf(l.prompt_read)} sur ${nf(l.prompt_total)} tokens` : l.state === "generating" ? `${nf(l.generated)} tokens écrits` : `${nf(m.totals?.requests || 0)} réponses depuis le démarrage`;
    // une carte endormie renvoie parfois des valeurs impossibles (des milliers de watts) : on ne les montre pas
    const maxW = h.gpu_power_limit ? h.gpu_power_limit * 1.6 : 1000, sane = (x, top) => x != null && x <= top ? x : null, watts = sane(h.gpu_power, maxW), clock = sane(h.gpu_sm_clock_mhz, 4000);
    const now = l.tok_s || 0; put("speed", now || r0?.decode_tok_s ? nf(now || r0.decode_tok_s) : null, "tokens/s", now ? "en ce moment" : r0 ? "dernière réponse" : "aucune réponse pour l'instant"); spark($(".spark", T.speed), H.tok_s || [], "tokens/s");
    put("gpu", h.gpu_util ?? null, "%", clock ? nf(clock) + " MHz" : ""); spark($(".spark", T.gpu), H.gpu_util || [], "%", 100);
    if (h.gpu_mem_total) { put("vram", nf(h.gpu_mem_used / g, 1), `/ ${nf(h.gpu_mem_total / g, 1)} Go`, m.engine?.expert_slots ? `${nf(m.engine.expert_slots / m.engine.experts * 100)} % des experts sont sur la carte` : ""); $(".meter i", T.vram).style.width = h.gpu_mem_used / h.gpu_mem_total * 100 + "%"; }
    put("temp", h.gpu_temp ?? null, "°C", h.gpu_temp >= 87 ? "Très chaud : la carte va ralentir" : "", h.gpu_temp >= 87); spark($(".spark", T.temp), H.gpu_temp || [], "°C", 100);
    put("power", watts != null ? nf(watts) : null, "W", h.gpu_power_limit ? `limite ${nf(h.gpu_power_limit)} W` + (h.gpu_power_limit < 55 ? " (sur batterie ?)" : "") : "", h.gpu_power_limit && h.gpu_power_limit < 55); spark($(".spark", T.power), (H.gpu_power || []).map((x) => sane(x, maxW)), "W", h.gpu_power_limit);
    if (h.ram_total) { const f = (h.ram_total - h.ram_used) / g; put("ram", nf(h.ram_used / g, 1), `/ ${nf(h.ram_total / g, 1)} Go`, f < 1.5 ? "Presque pleine : ferme d'autres programmes" : `${nf(f, 1)} Go libres`, f < 1.5); $(".meter i", T.ram).style.width = h.ram_used / h.ram_total * 100 + "%"; }
    put("cpu", h.cpu != null ? nf(h.cpu) : null, "%", m.hardware_static?.cores ? m.hardware_static.cores + " cœurs" : ""); spark($(".spark", T.cpu), H.cpu || [], "%", 100);
    const bus = h.gpu_pcie_rx_mb != null ? h.gpu_pcie_rx_mb + (h.gpu_pcie_tx_mb || 0) : null; put("pcie", bus != null ? nf(bus) : null, "Mo/s", h.gpu_pcie_width ? `PCIe ${h.gpu_pcie_gen_max || h.gpu_pcie_gen} x${h.gpu_pcie_width}` : ""); spark($(".spark", T.pcie), (H.gpu_pcie_rx_mb || []).map((x, i) => x == null ? null : x + (H.gpu_pcie_tx_mb?.[i] || 0)), "Mo/s");
    const top = m.engine?.context || m.engine?.max_context, held = l.state && l.state !== "idle" ? (l.prompt_tokens || 0) + (l.generated || 0) : r0 ? (r0.prompt_tokens || 0) + (r0.output_tokens || 0) : 0; if (top) { put("ctx", nf(held), `/ ${nf(top / 1024)}K tokens`, r0?.reused ? `${nf(r0.reused)} déjà lus la dernière fois` : ""); $(".meter i", T.ctx).style.width = held / top * 100 + "%"; }
    put("disk", h.disk_read_mb != null ? nf(h.disk_read_mb) : null, "Mo/s", ""); spark($(".spark", T.disk), H.disk_read_mb || [], "Mo/s");
    $(".scrollx", reqs).innerHTML = m.requests?.length ? `<table class="reqs"><thead><tr><th>Heure</th><th>Lus</th><th>Déjà en mémoire</th><th>Écrits</th><th>Vitesse</th><th>Durée</th></tr></thead><tbody>${m.requests.slice(0, 10).map((r) => `<tr><td>${new Date(r.time * 1000).toLocaleTimeString("fr-FR")}</td><td>${nf(r.prompt_tokens || 0)}</td><td>${nf(r.reused || 0)}</td><td>${nf(r.output_tokens || 0)}</td><td>${r.decode_tok_s ? nf(r.decode_tok_s) + " t/s" : "–"}</td><td>${nf(r.duration_s || 0, 1)} s</td></tr>`).join("")}</tbody></table>` : `<p class="lead">Rien pour l'instant : pose une question dans la discussion.</p>`;
  };
  tick(); every(1000, tick);
}

/* ------------------------------------------------------------------ Harness */
export async function openApp(a) {
  let last = ""; try { last = localStorage.getItem("elobot-folder") || ""; } catch {}
  const f = await ask({ title: `Ouvrir ${a.title}`, text: "Il travaillera dans ce dossier. Laisse vide pour ton dossier personnel.", field: { label: "Dossier du projet", value: last }, ok: "Ouvrir" }); if (f === null) return;
  try { localStorage.setItem("elobot-folder", f); } catch {}
  try { toast((await elo("connect/open", { app: a.id, folder: f.replace(/^"|"$/g, "") })).message); } catch (e) { fail(e); }
}
export async function openCode() {
  if (!["127.0.0.1", "localhost"].includes(location.hostname)) { toast("Cette page s'ouvre seulement sur le PC où tourne EloBot."); return; }
  const w = open("", "_blank"); try { const { url } = await elo("connect/page", {}); w ? w.location = url : location.href = url; } catch (e) { w?.close(); fail(e); }   // l'onglet s'ouvre pendant le clic, sinon le navigateur le bloque
}
const cmd = (t) => `<div class="cmd"><code>${esc(t)}</code><button class="icon" data-copy="${esc(t)}" title="Copier" aria-label="Copier">${icon("copy")}</button></div>`;
async function harness(box) {
  const p = page(box, "Harness", "EloBot Code est le harness d'EloBot : il lit tes fichiers, écrit le code et lance les commandes. Les autres marchent aussi avec ton modèle, sur ton PC.");
  box.onclick = (e) => { const b = e.target.closest("[data-copy]"); if (b) copy(b.dataset.copy, b); };
  let d; try { d = await elo("connect"); } catch (e) { p.append(el(`<p class="lead">${esc(e.message)}</p>`)); return; }
  const cards = el(`<div class="apps"></div>`);
  for (const a of d.apps) {
    const c = el(`<section class="card appc ${a.own ? "own" : ""}"><div class="flex"><h2>${esc(a.title)}</h2><span class="grow"></span><span class="tag ${a.installed ? "ok" : ""}">${a.installed ? icon("check") + "Installé" : "Pas installé"}</span></div><p>${esc(a.about)}</p>${a.installed ? (a.terminal ? cmd(a.command) + `<button class="btn main" data-open>${icon("term")}Ouvrir dans un dossier</button>${a.own ? `<button class="btn" data-page>${icon("globe")}Ouvrir dans le navigateur</button>` : ""}` : a.outside ? `<button class="btn main" data-out>${icon("plug")}Brancher</button>` : `<button class="btn main" data-vs>${icon("plug")}Ajouter à VS Code</button>`) : a.install.startsWith("http") ? `<a class="btn" href="${esc(a.install)}" target="_blank" rel="noopener">Télécharger</a>` : `<span class="small muted">Pour l'installer, dans un terminal :</span>${cmd(a.install)}`}</section>`);
    const o = $("[data-open]", c), v = $("[data-vs]", c);
    if (o) o.onclick = () => openApp(a); const g = $("[data-page]", c); if (g) g.onclick = openCode;
    if (v) v.onclick = async () => { if (await ask({ title: "Ajouter EloBot à VS Code ?", text: "EloBot ajoute une entrée à la liste des modèles du chat de VS Code. Tes autres modèles restent, et l'ancien fichier est gardé à côté.", ok: "Ajouter" })) try { toast((await elo("connect/vscode", {})).message, null, null, 9000); } catch (e) { fail(e); } };
    const w = $("[data-out]", c); if (w) w.onclick = async () => { try { const { text } = await elo("connect/settings", { app: a.id }); if (await ask({ title: `Brancher ${a.title} ?`, text: "Ces réglages s'ajoutent à son fichier, et EloBot devient son modèle par défaut. L'ancien fichier est gardé à côté.", html: `<pre class="plain">${esc(text)}</pre>`, ok: "Brancher" })) { await elo("connect/settings", { app: a.id, write: true }); toast(`${a.title} est branché sur EloBot.`); } } catch (e) { fail(e); } };
    cards.append(c);
  }
  const g = d.generic;
  p.append(cards, el(`<section class="card"><h2>Un autre outil</h2><p class="lead">Tout ce qui accepte une adresse compatible OpenAI ou Anthropic marche avec ces réglages.</p><dl class="kv"><dt>Adresse OpenAI</dt><dd>${cmd(g.openai)}</dd><dt>Adresse Anthropic</dt><dd>${cmd(g.anthropic)}</dd><dt>Clé (n'importe laquelle)</dt><dd>${cmd(g.key)}</dd><dt>Modèle</dt><dd>${cmd(g.model)}</dd><dt>Contexte</dt><dd>${cmd(String(g.context))}</dd></dl></section>`));
}

/* ------------------------------------------------------------------ Réglages */
// les réglages du moteur utiles à tout le monde, en français (engine.json, comme dans le terminal) ; les autres sont dans les vues techniques
let ENGINE = null;
const restartBar = (box, on) => { let b = $(".restart", box); if (!on) { b?.remove(); return; } if (b) return; b = el(`<div class="restart">${icon("refresh")}<span>Enregistré. Le modèle doit redémarrer pour en tenir compte.</span><button type="button" class="btn small main">Redémarrer</button></div>`); $("button", b).onclick = async () => { b.remove(); await restart(); }; box.append(b); };
async function reglages(box) {
  const p = page(box, "Réglages", "Ils valent pour la page web et pour le terminal."); await refreshState(); const s = S.state?.settings || {};
  const num = (id, label, help, attrs) => `<div class="field"><label for="r-${id}">${label}</label><input id="r-${id}" name="${id}" type="number" ${attrs} value="${s[id] ?? ""}"><span class="muted small">${help}</span></div>`;
  const f = el(`<form class="card set" id="s-answers"><h2>Réponses</h2><div class="field"><label for="r-sys">Consignes permanentes</label><textarea id="r-sys" name="system" placeholder="Par exemple : réponds toujours en français, sans détour. Je suis développeur.">${esc(s.system || "")}</textarea><span class="muted small">Le modèle les lit au début de chaque discussion.</span></div>
    ${num("temperature", "Créativité (température)", "0 : toujours la même réponse. 1 et plus : plus varié.", 'min="0" max="2" step="0.1" placeholder="Réglage du modèle"')}
    <details class="more"><summary>${icon("chev")}Réglages fins</summary><div class="two">${num("top_p", "Top-p", "Ne garde que les mots les plus probables, jusqu'à cette part.", 'min="0.01" max="1" step="0.01" placeholder="Réglage du modèle"')}${num("top_k", "Top-k", "Nombre de mots candidats, de 1 à 64.", 'min="1" max="64" step="1" placeholder="Réglage du modèle"')}${num("max_tokens", "Longueur maximale", "En tokens, réflexion comprise.", 'min="16" max="262144" step="1" placeholder="Sans limite"')}${num("seed", "Graine", "Le même nombre redonne la même réponse.", 'min="0" step="1" placeholder="Au hasard"')}</div></details>
    <div class="flex"><button class="btn main">Enregistrer</button></div></form>`);
  f.onsubmit = async (e) => { e.preventDefault(); try { await elo("settings", Object.fromEntries(new FormData(f))); await refreshState(); toast("Réglages enregistrés."); } catch (x) { fail(x); } };

  const eng = el(`<section class="card set" id="s-engine"><h2>Moteur</h2><p class="muted">Lecture…</p></section>`);
  const drawEngine = async () => {
    try {
      ENGINE ||= await (await fetch("/elobot/engine.json")).json(); const c = await api("/config"), now = Object.fromEntries(c.keys.map((k) => [k.key, k.value]));
      eng.innerHTML = `<h2>Moteur</h2><p class="lead">Pour ${esc(S.state?.title || "le modèle en marche")}, à partir de son prochain démarrage.</p>`;
      for (const [k, name, help, choices] of ENGINE) {
        if (!(k in now)) continue; const v = now[k] == null || (k === "mtp" && now[k] === true) || now[k] === 0 ? "" : String(now[k]), all = choices.some(([x]) => x === v) ? choices : [...choices, [v, v]];
        const r = el(`<label class="line"><span><b>${name}</b><small>${help}</small></span><select>${all.map(([x, t]) => `<option value="${esc(x)}" ${x === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`);
        $("select", r).onchange = async (e) => { const x = e.target.value; try { await api("/config", { set: { [k]: x === "" ? null : x === "true" ? true : x === "false" ? false : Number(x) } }); restartBar(eng, true); } catch (err) { fail(err); drawEngine(); } }; eng.append(r);
      }
      const r = el(`<div class="line"><span><b>Contexte et images</b><small>Ce que le modèle garde en tête, et ce qu'il sait lire.</small></span><button type="button" class="btn small">Changer</button></div>`); $("button", r).onclick = () => context(); eng.append(r);
    } catch (e) { eng.innerHTML = `<h2>Moteur</h2><p class="lead">${esc(e.message)}</p>`; }
  };

  const tl = el(`<section class="card set" id="s-tools"><h2>Outils du modèle</h2></section>`);
  const drawTools = async (changed) => {
    try {
      const { tools } = await elo("tools"), on = S.state?.settings?.tools !== false;
      tl.innerHTML = `<h2>Outils du modèle</h2><p class="lead">Un serveur MCP donne au modèle de nouvelles capacités : chercher sur Internet, lire un dossier, utiliser un service. Le modèle s'en sert sans demander : n'ajoute que des outils en qui tu as confiance.</p>
        ${tools.map((t) => { const live = t.live, n = live?.tools?.length ?? live?.tools; return `<div class="line"><span><b>${esc(t.name)}</b><small>${esc(t.what)}</small></span>${live ? `<span class="tag ${live.error ? "bad" : "ok"}">${live.error ? icon("warn") + "En panne" : icon("check") + (n ? n + (n > 1 ? " outils" : " outil") : "Actif")}</span>` : `<span class="tag">Au prochain démarrage</span>`}<button type="button" class="icon" data-del="${esc(t.name)}" aria-label="Retirer ${esc(t.name)}">${icon("trash")}</button></div>`; }).join("")}
        <form class="flex addtool"><input type="text" name="name" placeholder="Nom" aria-label="Nom de l'outil" autocomplete="off"><input type="text" name="line" placeholder="Adresse https://… ou commande" aria-label="Adresse ou commande" autocomplete="off"><button class="btn">Ajouter</button></form>
        ${tools.length ? `<label class="check"><input type="checkbox" data-on ${on ? "checked" : ""}>Les proposer au modèle dans mes discussions</label>` : ""}`;
      $("form", tl).onsubmit = async (e) => { e.preventDefault(); try { await elo("tools", Object.fromEntries(new FormData(e.target))); drawTools(true); } catch (x) { fail(x); } };
      $$("[data-del]", tl).forEach((b) => { b.onclick = async () => { try { await elo("tools/delete", { name: b.dataset.del }); drawTools(true); } catch (x) { fail(x); } }; });
      const c = $("[data-on]", tl); if (c) c.onchange = async () => { try { await elo("settings", { tools: c.checked }); await refreshState(); } catch (x) { fail(x); } }; if (changed) restartBar(tl, true);
    } catch (e) { tl.innerHTML = `<h2>Outils du modèle</h2><p class="lead">${esc(e.message)}</p>`; }
  };

  const ac = el(`<section class="card set" id="s-access"><h2>Sur mon téléphone</h2></section>`);
  const drawAccess = async (a) => {
    try {
      a ||= await elo("access"); const wait = a.lan !== a.active;
      ac.innerHTML = `<h2>Sur mon téléphone</h2><p class="lead">${a.lan ? "EloBot répond aux appareils de ton Wi-Fi qui ont la clé. Ouvre ce lien une fois sur ton téléphone :" : "Pour l'instant, EloBot ne répond qu'à ce PC. Tu peux l'ouvrir aux appareils de ton Wi-Fi, avec une clé."}</p>${a.lan ? (a.link ? cmd(a.link) : `<p class="muted">Ce PC n'est sur aucun réseau.</p>`) + `<p class="muted small">Ne partage pas ce lien : la clé est dedans. Si Windows demande d'autoriser Python, accepte pour les réseaux privés.</p>` : ""}<div class="flex"><button type="button" class="btn ${a.lan ? "" : "main"}" data-lan>${a.lan ? "Refermer l'accès" : "Ouvrir à mon Wi-Fi"}</button></div>`;
      $("[data-lan]", ac).onclick = async () => { try { drawAccess(await elo("access", { lan: !a.lan })); } catch (e) { fail(e); } };
      $$("[data-copy]", ac).forEach((b) => { b.onclick = () => copy(b.dataset.copy, b); }); restartBar(ac, wait);
    } catch (e) { ac.innerHTML = `<h2>Sur mon téléphone</h2><p class="lead">${esc(e.message)}</p>`; }
  };

  const th = el(`<section class="card flex"><div class="grow"><h2>Thème</h2></div><button class="btn small" data-t="">Celui du système</button><button class="btn small" data-t="light">Clair</button><button class="btn small" data-t="dark">Sombre</button></section>`); th.onclick = (e) => { const b = e.target.closest("[data-t]"); if (b) { setTheme(b.dataset.t); mark(); } };
  const mark = () => { let t = ""; try { t = localStorage.getItem("elobot-theme") || ""; } catch {} th.querySelectorAll("[data-t]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.t === t)); }; mark();
  const care = el(`<section class="card set"><h2>Entretien</h2></section>`);
  for (const [id, name, help, label] of [["check", "Vérifier le PC", "Pilote, puissance, mémoire, disque et moteurs.", "Vérifier"], ["bench", "Tester la vitesse", "Deux questions, une minute.", "Tester"], ["tune", "Chercher les réglages les plus rapides", "Environ 20 minutes. Ne change rien si le réglage actuel est déjà le meilleur.", "Chercher"], ["update", "Mettre le moteur à jour", "Il te montre ce qu'il y a de nouveau et demande avant de remplacer.", "Mettre à jour"], ["import", "Importer une discussion", "Un fichier Markdown d'EloBot ou de Strata.", "Choisir"], ["keys", "Raccourcis clavier", "Tout faire sans la souris.", "Voir"]]) { const r = el(`<div class="line"><span><b>${name}</b><small>${help}</small></span><button type="button" class="btn small">${label}</button></div>`); $("button", r).onclick = () => run(id); care.append(r); }
  p.append(f, eng, tl, ac, th, care, el(`<section class="card"><h2>À propos</h2><p class="lead">EloBot ${esc(S.state?.version || "")}. Tes discussions sont gardées sur ce PC, dans le dossier <code>EloBot/data/chats</code>, et partagées avec le terminal.</p><p class="lead small">Les moteurs sont PolyStrata (licence MIT), © 2026 Niko1221 et les contributeurs de Strata, © 2026 VecSzn et les contributeurs de PolyStrata, et le Strata installé sur ce PC. Les formules utilisent KaTeX (MIT), la police est Outfit (OFL).</p></section>`));
  drawEngine(); drawTools(); drawAccess();
}

export const views = { modeles, moniteur, harness, reglages };
